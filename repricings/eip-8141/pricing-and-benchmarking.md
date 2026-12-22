---
title: "EIP-8141: proposed gas changes and benchmarks"
date: 2026-12-15
description: "Pricing introduced by Frames, separated from costs inherited from other EIPs, and the benchmarks needed to validate it."
categories: [EIP-8141, Repricing, Benchmarks]
---

**Specification:** EIP-8141 — Frame Transaction \
**Overview date:** 15 December 2026 \
**Scope:** Pricing introduced by Frames, including the `PROOF` frame changes from PR #12714, separated from costs inherited from other EIPs. All values are draft specification values, not a statement of mainnet activation.

[PR #12714](https://github.com/ethereum/EIPs/pull/12714) merged on 5 December 2026. This overview uses the [11 December EIP-8141 revision](https://github.com/ethereum/EIPs/blob/2a8d5a4662/EIPS/eip-8141.md) and compares its pricing with [execution-specs PR #4056](https://github.com/ethereum/execution-specs/pull/4056) at commit `af8f23f`.

## 1. New opcode prices

All opcode prices below are execution gas, except the conditional account-creation charge in `APPROVE`.

| Opcode | Byte | Gas cost | Notes |
| --- | --- | --- | --- |
| `APPROVE` | `0xaa` | **0 base + memory expansion** | Uses `RETURN`-style memory expansion. No extra execution charge for approval, nonce increment, or fee collection. |
| `TXPARAM` | `0xb0` | **2** | Includes retrieving the signing hash or remaining frame state gas; no additional hashing charge. |
| `FRAMEDATALOAD` | `0xb1` | **3** | Loads one 32-byte word; matches `CALLDATALOAD`. |
| `FRAMEDATACOPY` | `0xb2` | **3 + 3 × ceil(length / 32) + memory expansion** | Matches `CALLDATACOPY`. |
| `FRAMEPARAM` | `0xb3` | **2** | Reads frame metadata or completed-frame results. |
| `HASCLAIM` | `0xb4` | **3** | Tests an already verified `(verifier, key, message)` claim; does not repeat verification. |

If payment approval increments the nonce of a nonexistent sender, `APPROVE` additionally charges **183,600 state gas** for account creation. The price comes from EIP-8037; applying it at this approval point is part of the Frames execution rules.

Sources: [introspection opcodes](https://eips.ethereum.org/EIPS/eip-8141#introspection), [APPROVE](https://eips.ethereum.org/EIPS/eip-8141#approve-instruction-0xaa).

### Benchmarking

For pricing, we can use the same methodology as EIP-8038. We generate blocks of several sizes to isolate the marginal cost of each opcode or variant, then fit the runtime measurements with `evm-gasfit` to isolate the cost of a single opcode.

The PR now uses proof frames and already provides the block filler, opcode loops, and selector sweeps. The remaining work concerns input sizes, claim position, and approval paths. [Opcode fixtures](https://github.com/LouisTsai-Csie/execution-specs/blob/af8f23faa72e2ffc52e7649cbb256dc9419e21ae/tests/benchmark/compute/instruction/test_frame_introspection.py) · [Signing-hash fixture](https://github.com/LouisTsai-Csie/execution-specs/blob/af8f23faa72e2ffc52e7649cbb256dc9419e21ae/tests/benchmark/compute/scenario/test_frame_worst_cases.py)

| Opcode | PR coverage and remaining benchmarks |
| --- | --- |
| `TXPARAM` | The selector sweep includes `SIG_HASH`. The separate `test_signature_hash_reads` already compares empty and 128 KiB ordinary frame data. Both cases can run as written. |
| `FRAMEPARAM` | Reuse the existing selector and frame-index sweep. |
| `FRAMEDATALOAD` | Use frame-data sizes `0`, `31`, and `32` bytes, matching the partial-word `CALLDATALOAD` benchmark. The PR already covers the complete and fully out-of-bounds runtime paths, so the meaningful addition is the 31-byte partially available, zero-padded read. |
| `FRAMEDATACOPY` | Extend the existing copy-size matrix from `0` and `32` bytes to `0`, `32`, `256`, and `1024` bytes, matching the other copy-opcode benchmarks. |
| `HASCLAIM` | Keep the existing miss in a 64-frame transaction. Give the contract proof frames distinct claims and add first-hit and last-hit variants on the same fixture. The existing repeated claim would make those positions indistinguishable. |
| `APPROVE` | Measure the cost of creating the sender's account as nonexistent minus existing sender, for both a combined approval (`EXECUTION_AND_PAYMENT` by the sender) and a split approval (`EXECUTION` by the sender, `PAYMENT` by a separate payer). Run all four variants at zero fees, since a nonexistent sender can only pay a zero cost. The PR already has the existing-sender combined and split shapes. The approval itself is part of the per-transaction base in section 2, because every transaction approves each scope exactly once. |

Variants that only change returned values or test specification boundaries are unlikely to affect runtime and do not need separate repricing benchmarks. This includes different `TXPARAM` values, different `FRAMEPARAM` statuses, empty versus fully out-of-bounds loads, copy lengths around every word boundary, and multiple `APPROVE` return-data sizes.

## 2. Transaction and frame charges

| Item | Cost | Where charged / origin |
| --- | --- | --- |
| Frame transaction base | **12,000** | Intrinsic execution gas; replaces the ordinary 21,000 base for this transaction type. |
| Each frame | **475** | Intrinsic execution gas: 100 context overhead + 375 receipt overhead. |
| Frame target access | **100 warm or 3,000 cold** | Inside the frame's execution budget, separately from the 475. |
| Top-level value transfer to another address | **6,000 per applicable frame** | Intrinsic execution gas, using EIP-2780's `TX_VALUE_COST`. Applies when value is nonzero and the explicit target differs from the sender. Null targets resolve to the sender and are excluded. |
| Ordinary frame-data zero byte | **4 per byte** | Intrinsic execution gas; inherited standard calldata pricing. |
| Ordinary frame-data nonzero byte | **16 per byte** | Intrinsic execution gas; inherited standard calldata pricing. |
| Proof witness byte | **16 per byte, regardless of contents** | Frames-specific uniform treatment of the witness. The 64-byte key/message header uses ordinary 4/16 pricing. |
| Data floor | **12,000 + 64 × sum of RLP-encoded frame lengths** | Includes frame fields and their encoding overhead. The 475 per-frame and 6,000 value-transfer charges apply only to standard intrinsic gas. |

Sources: [gas accounting](https://eips.ethereum.org/EIPS/eip-8141#gas-accounting), [per-frame cost](https://eips.ethereum.org/EIPS/eip-8141#per-frame-cost), [EIP-8038 parameters](https://eips.ethereum.org/EIPS/eip-8038#parameters), [EIP-7976](https://eips.ethereum.org/EIPS/eip-7976).

### Benchmarking

The main goal is to isolate three costs: the fixed cost of a frame transaction, the cost of one additional frame, and the additional cost of one value-bearing frame. We can follow the [EIP-2780 methodology](https://misilva73.github.io/eip-2780-repricing/methodology.html): measure several block sizes, estimate the marginal runtime of each transaction shape, and use non-negative least squares (NNLS) to separate the work represented by each count.

The PR already implements the reused-sender, one-frame anchor in `test_gas_cost_transaction_intrinsic`. Its `test_frame_count` sweeps 2, 8, 32, and 64 frames. Its value-transfer fixtures cover existing and new recipients, and it has separate warm, cold, and delegated entry cases. To build the matrix below, add the distinct-sender anchor and pair zero-value and value-bearing shapes with the same recipient sequence. In the PR, distinct targets can change on every frame. Here an existing recipient stays fixed within a transaction and can change between transactions. [Transaction fixtures](https://github.com/LouisTsai-Csie/execution-specs/blob/af8f23faa72e2ffc52e7649cbb256dc9419e21ae/tests/benchmark/compute/scenario/test_frame_transaction.py)

The model is:

```text
block runtime = intercept
              + base cost × transaction count
              + frame cost × total frame count
              + value cost × value-bearing frame count
```

Transaction count, frame count, and value-bearing-frame count must vary independently. Otherwise, NNLS cannot tell which cost caused the additional runtime.

Except for the sponsored shapes, all benchmarks use the same basic transaction shape. The sender is an existing contract, and the transaction begins with one minimal `VERIFY` frame that executes `APPROVE(EXECUTION_AND_PAYMENT)`. This is followed by a variable number of minimal `SENDER` frames. The transaction carries no frame data. Each `SENDER` frame performs no work beyond entering its target and optionally transferring `value = 1`.

Then, we vary the following parameters:

| Parameter | Variants | Purpose |
| --- | --- | --- |
| Block size | 5 transaction counts for every transaction shape | Estimates the marginal runtime of that shape while separating fixed block overhead. |
| Frame count | `1`, `2`, `32`, and `64` total frames | Separates fixed per-transaction work from work repeated for every frame. These correspond to one `VERIFY` frame and `0`, `1`, `31`, or `63` `SENDER` frames. |
| Sender reuse flag | One existing contract sender reused across the block vs. a distinct existing contract sender for every transaction | Captures client caching and repeated versus distinct sender-account updates. Contract senders keep proof verification and proof data out of these measurements. |
| Value-bearing flag | All `SENDER` frames use `value = 0` vs. `value = 1` | Measure added cost of value transfer. |
| Recipient type | Cases from `test_ether_transfers_onchain_receivers`: `diff_to_self`, `diff_to_existent` (EOAs), `diff_to_nonexistent`, `diff_to_contract_diff_max`, `diff_to_contract_minimal`, and `diff_to_delegated_contract_diff` | Uses the EIP-2780 receiver cases that cover self-transfer, account creation, codeless entry, minimal code execution, delegation resolution, and worst-case code loading. |
| Recipient reuse flag | One existing recipient reused across the block vs. a distinct existing recipient for every transaction | Measures cross-transaction account reuse. Protocol warmth resets for each transaction. |

Running every combination of these parameters would require about 144 transaction shapes before varying block size. To speed up benchmarking, we fit the model separately for each recipient condition and use the following subset:

| Group | Value flag | Frame counts | Sender reuse flag | Recipient type + reuse flag | Shapes |
| --- | --- | --- | --- | --- | ---: |
| Shared anchor | `0` | `1` | Reused vs. distinct | None (no `SENDER` frames) | 2 |
| Base and frame cost | `0` | `2`, `32`, `64` | Distinct | Each of the 10 conditions | 30 |
| Value cost | `1` | `64` | Distinct | Each of the 10 conditions | 10 |
| Sponsored payment | `0` | `2` | Distinct | None; payer reused vs. distinct | 2 |
| **Total** | | | | | **44** |

Recipient type and reuse give 10 conditions:

- `diff_to_existent`, `diff_to_contract_diff_max`, `diff_to_contract_minimal`, and `diff_to_delegated_contract_diff` run with a reused and a distinct recipient, giving 8 conditions.
- `diff_to_nonexistent` runs with distinct recipients only, because the first value transfer creates the account and a reused recipient would no longer be nonexistent.
- `diff_to_self` targets the sender, so its reuse follows the sender reuse flag.

With 5 block sizes per shape, this is 220 blocks per client.

A one-frame transaction contains only the `VERIFY` frame and never touches a recipient, so its runtime is the same for every recipient condition. It is measured once and included in every per-recipient fit. Each fit therefore uses five transaction shapes to estimate three per-transaction costs, which leaves two degrees of freedom to check that frame cost is linear in frame count. For a distinct existing recipient that starts cold, the two-frame shape measures its first entry. Later entries to that recipient are warm. The sender is already warm in the self-transfer case. For the account-creation condition, use a fresh address on every transfer and match that sequence in the zero-value control. The value-bearing shape uses 64 frames to match a `value = 0` shape and to maximize the signal, with 63 value-bearing frames per transaction.

The sponsored shapes split the approval across two `VERIFY` frames: the sender approves `EXECUTION`, and an existing contract payer approves `PAYMENT`. The payer is either reused across the block or distinct for every transaction. Both shapes run at normal fees, so the payer's balance is debited at approval and refunded at settlement. Their control is the two-frame `diff_to_existent` shape with distinct recipients, which also enters a cold second account.

The fitted results should be read as follows:

- The base cost should be approximately the same across all recipient fits, because the recipient only affects `SENDER` frames. A base cost that varies by recipient indicates that recipient-dependent work is being attributed to the base cost.
- The two anchor shapes measure the effect of sender reuse on the base cost. The per-recipient shapes use distinct senders on the assumption that this is the worse case. If the anchors show that reuse is more expensive, the per-recipient shapes should use a reused sender instead.
- `diff_to_self` is excluded from the 6,000 value charge, so its fitted value cost should be close to zero.
- The sponsored shapes should match their two-frame control. A higher runtime means the payer's balance updates are not covered by the base and frame costs.

If the residuals suggest nonlinearity, two optional additions can be made: a `value = 1` shape with 32 frames for each recipient (10 more shapes) to test linearity of the value cost, and a reused-sender shape with 64 frames for one recipient (1 to 2 more shapes) to test whether sender reuse also affects the frame cost.

## 3. Protocol-verifier prices

A protocol verifier runs natively when a `PROOF` frame targets its reserved address. The current EIP defines secp256k1 and leanSPHINCS.

| Verifier | Native verification gas | Proof bytes after the 64-byte claim | Minimum frame execution limit |
| --- | ---: | --- | ---: |
| secp256k1 | **3,000** | 65 (recovery ID, `r`, `s`) | **3,100** |
| leanSPHINCS | **21,200** | 5,682 (36-byte public key and 5,646-byte signature) | **21,300** |

The minimum adds 100 gas for warm verifier entry. Each proof frame pays its full declared execution limit. The transaction also pays standard intrinsic costs for the frame and its data and is subject to the calldata floor. [Protocol verifiers](https://github.com/ethereum/EIPs/blob/2a8d5a4662/EIPS/eip-8141.md#protocol-verifiers) · [Transaction settlement](https://github.com/ethereum/EIPs/blob/2a8d5a4662/EIPS/eip-8141.md#transaction-settlement)

### Benchmarking

The goal is one number per client and verifier: the runtime of one native verification, to compare with 3,000 gas for secp256k1 and 21,200 gas for leanSPHINCS. Each measurement compares two blocks that differ only in who checks the proofs. In the **native** block, every `PROOF` frame targets the protocol verifier, so the client runs the cryptography. In the **control** block, the same frames target a contract whose code is `STOP`, which accepts without checking. The extra runtime of the native block, divided by the number of proofs it contains, is the verification cost.

Both arms use the transaction shape already in PR #4056:

```text
sender  = pre.deploy_contract(code=APPROVE_ALL)        # existing contract sender, no sender signature
frames  = N × PROOF                                     # proof frames first
        + Frame.verify(code=APPROVE_ALL)                # approves execution and payment
        + Frame.sender(target=<STOP contract>)          # minimal execution
```

`N` takes the values 1, 16 and the largest count that fits the 16,777,216 transaction cap. The PR's `fits_the_cap` loop already finds that count. It gives 62 for secp256k1 and about 45 for leanSPHINCS, whose cap is set by the calldata floor. Block size comes from the usual benchmark gas values. Run five of them, so each shape yields five transaction counts.

#### What to change in PR #4056

| # | Where | Current state at `af8f23f` | Required change |
| --- | --- | --- | --- |
| 1 | leanSPHINCS spec verifier (`src/ethereum/forks/bogota/vm/protocol_verifiers/leansphincs.py`), `ethereum.crypto.lean_sphincs`, `LeanSphincsKey` in `execution_testing`, and test vectors | Older 13,200-gas design: input is `key(32) ‖ msg(32) ‖ signature(7,740)`, with the raw public key in the claim. | Move to the current EIP layout: the claim key is the public-key hash, and the proof is `public key(36) ‖ signature(5,646)` = 5,682 bytes. The verifier checks the key against the hash, then verifies. Set the proof frame's execution limit to 21,300. Update all four places together, or the native arm fails validation. |
| 2 | `test_signature_batch_size` in `test_frame_worst_cases.py` (native arm) | `@with_all_protocol_verifiers` also runs P-256, which the current EIP no longer defines. The `proofs` list is built once and signs the fixed `DIGEST`, so every transaction in the block carries identical proofs. | Parametrize over secp256k1 and leanSPHINCS only. Add `inputs ∈ {fresh, repeated}`. `repeated` keeps today's behaviour as a cache check. `fresh` gives every proof in the block its own key and message, for example `msg = keccak256(tx_index ‖ proof_index)`. That means generating the block's transactions explicitly instead of letting the filler copy one transaction. Pre-generate all signatures outside the timed block. |
| 3 | `test_signature_entries` in `test_frame_transaction.py` (control arm) | One shape: 62 proof frames with P-256-sized `0xff` proofs. | Parametrize it by `verifier` and `batch_size` like test 2, using the same `N` for each pair. Build each control frame from its native counterpart: copy `key`, `msg` and the **valid proof bytes**, and change only `target` to the `STOP` contract. Set each control frame's execution limit equal to the native one (3,100 or 21,300). Cold entry to the contract (3,000) fits within both. The control needs only the `fresh` inputs, since it does no cryptography. |
| 4 | New test, low priority | None. | Rejection paths for each verifier: (a) proof of the wrong length, which is rejected before any cryptography; (b) a well-formed signature over a different message, which runs full verification and then fails. A failed proof invalidates the transaction, so these cannot go in a valid block. Write them as invalid-transaction fixtures and time them separately. |

Before handing the fixtures over, check that each native–control pair has the same transaction count per block, the same total gas per transaction and the same encoded transaction length, apart from the target address. In the `fresh` variant, check that no `(key, msg)` pair repeats within a block. If any of these differ, the runtime difference no longer isolates verification.

This gives 2 verifiers × 3 batch sizes × 3 arms (native fresh, native repeated, control) = **18 shapes**, or **90 blocks per client** at five block sizes.

Sources: [native batch fixture](https://github.com/LouisTsai-Csie/execution-specs/blob/af8f23faa72e2ffc52e7649cbb256dc9419e21ae/tests/benchmark/compute/scenario/test_frame_worst_cases.py), [accepting-contract control](https://github.com/LouisTsai-Csie/execution-specs/blob/af8f23faa72e2ffc52e7649cbb256dc9419e21ae/tests/benchmark/compute/scenario/test_frame_transaction.py), [PR leanSPHINCS verifier](https://github.com/LouisTsai-Csie/execution-specs/blob/af8f23faa72e2ffc52e7649cbb256dc9419e21ae/src/ethereum/forks/bogota/vm/protocol_verifiers/leansphincs.py), [proof frames](https://github.com/ethereum/EIPs/blob/2a8d5a4662/EIPS/eip-8141.md#proof-frames).

#### How the results are analysed

This step happens after the fixtures are run on clients and needs no further EEST work.

1. For each verifier, batch size and arm, fit block runtime against transaction count with an intercept. The per-proof cost is `(native slope − control slope) / N`, in microseconds per proof, with uncertainty across repeated runs.
2. The estimate should not depend on `N`. If it drifts across 1, 16 and the maximum, per-transaction work is leaking into the difference.
3. The control enters a cold contract and loads its code, while the protocol verifier enters warm. To size that bias, also time the client's verifier routine directly and compare the two estimates. The 3,000 and 100 gas entry tariffs are accounting values and cannot be subtracted from a runtime.
4. `repeated` versus `fresh` shows whether a client caches verification results. Only `fresh` is used for pricing.
5. Convert microseconds to gas with the same target gas per second as the other repricing benchmarks, and report the ratio of fitted to draft price for each client.

### Minimal leanSPHINCS transaction

For a worked example, take an existing self-paying smart account with three zero-value frames and zero state limits. The `PROOF` targets the protocol verifier and declares 21,300 execution gas. The `VERIFY` targets the sender implicitly, checks the claim and approves both scopes with a 10,000 limit. The `SENDER` targets an explicit existing address with a 5,000 limit. Both trailing frames have empty data.

| Floor component | Calculation |
| --- | ---: |
| Proof-frame data | 32-byte key hash + 32-byte zero message + 5,682-byte proof = 5,746 bytes |
| Encoded frame lengths, including fields and RLP prefixes | 5,781 + 11 + 31 = 5,823 bytes |
| **Execution gas floor** | **12,000 + 64 × 5,823 = 384,672 gas** |

Even if every key-hash byte is nonzero, standard intrinsic gas is at most 104,977. Adding all three execution limits gives at most 141,277 gas, so the floor determines the charge. With zero state gas and no blobs, the fee is **384,672 × effective gas price**. This illustrates why the receipt alone cannot establish the native verification price. [Gas accounting](https://github.com/ethereum/EIPs/blob/2a8d5a4662/EIPS/eip-8141.md#gas-accounting)

## 4. Resource limits, distinct from prices

| Limit | Current draft value | Scope |
| --- | --- | --- |
| Transaction execution cap | **16,777,216** | Applies to `max(I + sum(frame_execution_limits), F)`; inherited from EIP-7825. |
| Maximum frames | **64** | Transaction structure. |
| Public-mempool validation execution budget | **100,000** | Sum of declared execution limits across the validation prefix, including proof frames. |
| Public-mempool validation state budget | **500,000** | Sum of declared state limits across the validation prefix. |

Public-mempool limits govern propagation, rather than defining a per-operation charge or a universal consensus execution limit.

Sources: [constraints](https://eips.ethereum.org/EIPS/eip-8141#constraints), [mempool constants](https://eips.ethereum.org/EIPS/eip-8141#constants-1), [structural rules](https://eips.ethereum.org/EIPS/eip-8141#structural-rules).

### Benchmarking

These values are limits rather than gas prices, so the repricing work should test whether they bound the same resources measured above. Benchmark transactions at several execution limits up to **16,777,216**, and vary frame count from one through **64** while holding total execution gas constant. Separately measure public-mempool validation prefixes across a range of declared execution and state budgets up to **100,000** and **500,000**. Record validation time, peak memory, state accesses, and transaction size so that any proposed change to a limit is supported by an observed resource boundary.
