---
title: "EIP-8565: proposed gas changes and benchmarks"
date: 2026-12-22
categories: [EIP-8565, Repricing, Benchmarks]
eip-name: "VOUCH Instruction for ecRecover"
status: plan
art: vouch
---

## 1. What EIP-8565 changes

EIP-8565 lets an account with code approve single signatures for `ecRecover`. Under [EIP-8151](../eip-8151/index.md), `ecRecover` returns empty output when the recovered account holds code other than an EIP-7702 delegation. EIP-8565 adds a way around that rejection, which used to be part of EIP-8151 as a transient-storage vouch.

- **`VOUCH` instruction (`0xa5`).** It pops a key and a value and writes the value to the executing account's vouch storage. A zero value clears the vouch, with no refund. It halts in a static context. It touches no access list and creates no block access list record.
- **Vouch storage.** A per-transaction map keyed by account and 32-byte key, outside the state root. It starts empty for each transaction, survives between EIP-8141 frames, and is rolled back when a call, frame or batch fails.
- **Lookup in `ecRecover`.** When recovery succeeds and the EIP-8151 code check rejects the address, the precompile looks up a vouch keyed by `keccak256` of its 128-byte input. The lookup costs no extra gas.

| Item | Gas | Notes |
| ------ | ----: | ------------------------------ |
| `VOUCH` | **100** | Same as `TSTORE`. The EIP reuses the `TSTORE` rules for stack layout, gas, static calls and reverts. |

This plan covers the `VOUCH` instruction only. The lookup is paid for by the EIP-8151 `ecRecover` prices, so its benchmarks are part of the `ecRecover` estimation. See [Improvements needed to the ecRecover benchmarks](../eip-8151/index.md#improvements-needed-to-the-ecrecover-benchmarks).

## 2. Benchmarks needed

`VOUCH` should be benchmarked like `TSTORE`. The `TSTORE` benchmarks in [`test_storage.py`](https://github.com/ethereum/execution-specs/blob/forks/amsterdam/tests/benchmark/compute/instruction/test_storage.py) can be copied with the opcode swapped: `test_vouch` from `test_tstore`, and `test_vouch_key_distribution` from `test_tstore_key_distribution`.

| EEST case | Loop body | Measures |
| --- | --- | --- |
| `test_vouch[insert]` | `VOUCH(GAS, COINBASE)` | Insert into a growing map |
| `test_vouch[overwrite]` | `VOUCH(PUSH0, COINBASE)` | Overwrite one entry |
| `test_vouch[clear_absent]` | `VOUCH(GAS, 0)` | Clear a key never set |
| `test_vouch[clear_existing]` | `VOUCH(key, COINBASE)` + `VOUCH(key, 0)` | Delete an entry |
| `test_vouch_key_distribution` | `spread` or `besu_collision` keys | Colliding keys |
| `test_nested_frame_state_access[VOUCH]` | Add `Op.VOUCH` to its opcodes | Journaling and rollback |

All cases are new except the last, which extends an existing test with its `revert` and `depth` variants. `GAS` gives a distinct key on every iteration and `COINBASE` a nonzero value, as in `test_tstore`. `insert` should be the worst case. `clear_existing` uses a distinct key per iteration and runs two `VOUCH`s, so its fit is the average of an insert and a delete; the delete cost follows from `insert`.

Variants that only change which account writes, such as `VOUCH` under `DELEGATECALL` or `CALLCODE`, run the same write and need no benchmark. Neither does a `VOUCH` in a static context, which halts.

Clients have to implement `0xa5` before these can run. `benchmarkoor-fetch` and `evm-gasfit` also need to count the new opcode in the opcode counts.

## 3. How the results are analysed

1. Fit every variant with `evm-gasfit`, with `VOUCH` as the target opcode, at 75 Mgas/s.
2. Take the worst variant per client and the worst client, and compare with 100 gas and with `TSTORE` from the same run.
3. If `test_vouch_key_distribution` shows that a client slows down under colliding keys, the `ecRecover` lookup should also be benchmarked against a vouch storage filled with colliding keys.
