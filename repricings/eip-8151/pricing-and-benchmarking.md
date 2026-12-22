---
title: "EIP-8151: proposed gas changes and benchmarks"
date: 2026-12-09
description: "The new account-code check on successful ecRecover calls, its cost, and how to benchmark it."
categories: [EIP-8151, Repricing, Benchmarks]
---

**Status:** Draft \
**Reviewed:** 9 December 2026

[EIP-8151](https://eips.ethereum.org/EIPS/eip-8151) changes the gas cost of the `ecRecover` precompile when ECDSA recovery succeeds. The existing **3,000 gas** recovery charge remains, but a new account-code check is added.

| Result | Current cost | Proposed cost |
| --- | ---: | ---: |
| Recovery fails | 3,000 | **3,000** |
| Recovery succeeds; recovered address is warm | 3,000 | **3,200** |
| Recovery succeeds; recovered address is cold | 3,000 | **6,100** |

The added cost is:

- **Warm address:** 100 gas for account access + 100 gas for reading code = **200 gas**.
- **Cold address:** 3,000 gas for account access + 100 gas for reading code = **3,100 gas**.

These access prices come from EIP-8038. The charge applies even if the code check rejects the recovered account. Reading the optional transient-storage vouch adds **no gas**.

## Main impact

Calls that forward a fixed 3,000 gas to `ecRecover` will run out of gas whenever recovery succeeds. They must forward at least **6,100 gas** to cover a cold recovered address. Solidity's built-in `ecrecover` normally forwards the remaining gas, so it pays the higher cost without this fixed-limit issue.

There are some proposals to change the costs so that less contracts would be broken. But, for this, we need to benchmark the current proposal and see if we can lower the base costs of ecRecovery.

## Benchmarking with `evm-gasfit`

PR [execution-specs #4056](https://github.com/ethereum/execution-specs/pull/4056) does not cover EIP-8151. The following work is needed:

- EEST benchmarks that fill blocks with one `ecRecover` path.
- Runtime measurements at several block gas limits for each client using benchmarkoor.
- NNLS fits of runtime against the number of calls using [`evm-gasfit`](https://github.com/misilva73/evm-gasfit).

Three total costs need to be fitted:

| Gas parameter | Benchmark variants |
| --- | --- |
| `PRECOMPILE_ECRECOVER_FAILED` | Malformed `v` and invalid signatures |
| `PRECOMPILE_ECRECOVER_SUCCESS_WARM` | Same address repeatedly, or pre-warmed |
| `PRECOMPILE_ECRECOVER_SUCCESS_COLD` | A different recovered address for every call |

### EEST benchmark coverage needed

The existing [`test_ecrecover`](https://github.com/ethereum/execution-specs/blob/forks/amsterdam/tests/benchmark/compute/precompile/test_ecrecover.py) starts with a valid signature and changes the hash after every call. It therefore produces distinct, absent recovered addresses and already covers the `success_cold_absent` case.

The following cases need to exist in that benchmark file. Here, “recovery succeeds” refers to ECDSA recovery, but the code check may still return empty output.

#### 1. Failed recovery → `PRECOMPILE_ECRECOVER_FAILED`

| EEST case | Setup and implementation | Expected output |
| --- | --- | --- |
| `failure` — new | Parameterize malformed `v`, invalid `r/s`, and a late mathematical recovery failure. Vary the invalid input on every iteration and perform no account setup. | Empty |

#### 2. Successful recovery, warm address → `PRECOMPILE_ECRECOVER_SUCCESS_WARM`

| EEST case | Account state and implementation | Expected output |
| --- | --- | --- |
| `success_warm_empty_code` — new | Two variants: an unfunded throwaway key for the absent account, and the first pre-funded `SENDER_BASE_KEY` account for the existing EOA. Include the recovered address in the transaction access list. | Recovered address |
| `success_warm_eip7702` — new | Reuse the first `DELEGATE_BASE_KEY` authority from the state-actor snapshot and include it in the access list. Its raw code is an exact EIP-7702 indicator; the delegation target is not accessed. | Recovered address |
| `success_warm_rejected_code` — new | Use the first account from a new known-key state-actor family for each `code_kind`: small regular, maximum-size regular, malformed EIP-7702, and EIP-7851 `0xef0101`. Include it in the access list. | Empty |
| `success_warm_valid_vouch` — new | Run the loop as a non-empty-code account. Before each recovery, write the signature-specific transient slot. Compare nonzero and zero-vouch runs with otherwise identical setup. | Recovered address for nonzero; empty for zero |

Warm cases need unique inputs without changing the recovered address. This can use one key and one fixed ECDSA nonce: increment the hash by one and increment `s` by the nonce inverse modulo the secp256k1 order on every iteration.

#### 3. Successful recovery, cold address → `PRECOMPILE_ECRECOVER_SUCCESS_COLD`

| EEST case | Account state and implementation | Expected output |
| --- | --- | --- |
| `success_cold_absent` — existing | Keep the current loop: increment the hash while holding `(v, r, s)` fixed. Each call recovers a different absent address. | Recovered address |
| `success_cold_empty_code` — new | Reuse the pre-funded `SENDER_BASE_KEY + i` accounts returned by `yield_distinct_sender()`. Generate one signature per key and use a separate transaction sender so the recovered accounts remain cold. | Recovered address |
| `success_cold_eip7702` — new | Reuse the `DELEGATE_BASE_KEY + i` authorities returned by `yield_distinct_delegate_receiver()`. Generate one signature per key and do not access the delegation targets. | Recovered address |
| `success_cold_rejected_code` — new | Add a known-key state-actor family for each rejected `code_kind`, then generate one signature per key. Maximum-size accounts can share one identical code blob. | Empty |

The empty-code and EIP-7702 cases can reuse existing state-actor accounts and the existing `verified_accounts` helpers. Only rejected ordinary-code cases require new known-key snapshot accounts. A cold valid-vouch case is impossible because the recovered account must execute to write its vouch, which makes it warm.
