# Frames: pricing changes and gas accounting overview

**Specification:** EIP-8141 — Frame Transaction
**Overview date:** 7 December 2026
**Scope:** Pricing introduced by Frames, including the `PROOF` frame changes from PR #12714, separated from costs inherited from other EIPs. All values are draft specification values, not a statement of mainnet activation.

[PR #12714](https://github.com/ethereum/EIPs/pull/12714) merged on 5 December 2026. The current [EIP-8141 draft](https://eips.ethereum.org/EIPS/eip-8141) includes proof frames and replaces the earlier separate signature list.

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

Use blocks of several sizes to isolate the marginal cost of each opcode or variant, then fit the client measurements with `evm-gasfit`, following the EIP-8038 methodology.

[execution-specs PR #4056](https://github.com/ethereum/execution-specs/pull/4056) already provides the block-filling and opcode-loop infrastructure. It should be updated for the current proof-frame design and extended as follows:

| Opcode | Benchmarks needed | Coverage in PR #4056 |
| --- | --- | --- |
| `TXPARAM` | Benchmark every current selector separately. Test `SIG_HASH` with both a small transaction and one containing 128 KiB of ordinary frame data. Test `STATE_GAS_LEFT` before and after state gas is consumed. | **Mostly covered.** The PR benchmarks the selectors and repeated signing-hash reads. Remove the obsolete signature-count case and replace its old large-signature payload with ordinary frame data. |
| `FRAMEPARAM` | Benchmark every selector against both early and late completed frames. Receipt-result selectors should cover successful, reverted, and skipped frames. Include reads of proof-frame metadata. | **Mostly covered.** The PR benchmarks all earlier selectors and sweeps across completed frames. It needs updating for proof frames and the additional result variants. |
| `FRAMEDATALOAD` | Benchmark in-bounds, partially out-of-bounds, fully out-of-bounds, and empty-data reads. Repeat the cases with both small and large frame data. | **Partially covered.** The PR has in-bounds and fully out-of-bounds cases. Add partial, empty, and large-data variants. |
| `FRAMEDATACOPY` | Benchmark lengths `0`, `1`, `31`, `32`, `33`, and larger copies. For each length, test in-bounds, partially out-of-bounds, and fully out-of-bounds sources. Run paired cases with and without memory expansion. | **Partially covered.** The PR has only lengths 0 and 32. Extend the existing parameterized benchmark rather than creating a new one. |
| `HASCLAIM` | Benchmark hits and misses with 0, 1, 32, and the maximum number of claims. For hits, query claims inserted early and late; also include duplicate claims. | **Missing.** The PR predates `HASCLAIM`. Reuse its existing introspection-opcode loop and the claim setups from the current [`HASCLAIM` tests](https://github.com/ethereum/execution-specs/blob/forks/bogota/tests/bogota/eip8141_frame_transactions/test_hasclaim.py). |
| `APPROVE` | Benchmark combined execution-and-payment approval, split approvals, sponsored payment, different return-data sizes, and existing versus nonexistent senders. Keep the 183,600 account-creation state charge separate from the execution-cost fit. | **Partially covered.** The PR contains minimal and sponsored frame-transaction shapes, but does not isolate the approval variants. Extend those transaction benchmarks using the current [`APPROVE` test cases](https://github.com/ethereum/execution-specs/blob/forks/bogota/tests/bogota/eip8141_frame_transactions/test_approval_edges.py). |

The PR still uses the removed signature-list model, so it must first be updated to use proof frames. Its existing block-filling, opcode-loop, and repeated-frame-transaction helpers can then be retained.

## 2. Transaction and frame charges

| Item | Cost | Where charged / origin |
| --- | --- | --- |
| Frame transaction base | **12,000** | Intrinsic execution gas; replaces the ordinary 21,000 base for this transaction type. |
| Each frame | **475** | Intrinsic execution gas: 100 context overhead + 375 receipt overhead. |
| Frame target access | **warm/cold account-access cost** | Inside the frame's execution budget, separately from the 475. |
| Top-level value transfer to another address | **6,000 per applicable frame** | Intrinsic execution gas, using EIP-2780's `TX_VALUE_COST`. Applies when value is nonzero and the explicit target differs from the sender. Null targets resolve to the sender and are excluded. |
| Ordinary frame-data zero byte | **4 per byte** | Intrinsic execution gas; inherited standard calldata pricing. |
| Ordinary frame-data nonzero byte | **16 per byte** | Intrinsic execution gas; inherited standard calldata pricing. |
| Proof witness byte | **16 per byte, regardless of contents** | Frames-specific uniform treatment of the witness. The 64-byte key/message header uses ordinary 4/16 pricing. |
| Data floor | **64 per frame-data byte** | Inherited EIP-7976 rate; base, per-frame, and applicable value-transfer overheads are added to construct the floor. |

The data floor is compared against execution charges, rather than added on top. Net state gas is added afterward.

Target access costs **100 warm**, or **3,000 cold under EIP-8038**.

Sources: [gas accounting](https://eips.ethereum.org/EIPS/eip-8141#gas-accounting), [per-frame cost](https://eips.ethereum.org/EIPS/eip-8141#per-frame-cost), [EIP-8038 parameters](https://eips.ethereum.org/EIPS/eip-8038#parameters), [EIP-7976](https://eips.ethereum.org/EIPS/eip-7976).

### Benchmarking

Build families of otherwise equivalent blocks and vary one accounting dimension at a time: transaction count, frames per transaction, warm or cold targets, applicable value transfers, ordinary zero and nonzero frame-data bytes, proof-witness bytes, and total bytes subject to the data floor. Measure several block sizes on every client and fit the marginal processing cost of each dimension with `evm-gasfit`.

The comparisons must isolate the **12,000** transaction base, the **475** per-frame charge, warm and cold target access, and the **6,000** value-transfer charge. Data benchmarks should separately cover ordinary frame data, the 64-byte proof header, and proof witnesses, including transactions just below and just above the point where the data floor overtakes execution charges. This shows whether the intrinsic charges and floor scale with the client work they are intended to cover.

## 3. Protocol-verifier prices

These are native verification costs inside a `PROOF` frame. They exclude entry access, the 475 per-frame overhead, and input-data pricing.

| Verifier | Native verification gas | Proof size | Minimum execution limit including warm entry access |
| --- | --- | --- | --- |
| secp256k1 | **3,000** | 65 bytes | **3,100** |
| P-256 | **6,900** | 128 bytes | **7,000** |
| leanSPHINCS | **13,200** | 7,740 bytes | **13,300** |

Protocol verifiers begin warm in proof frames. A contract verifier begins cold and otherwise incurs the normal costs of its permitted EVM execution.

**Every proof frame is charged its full declared execution limit, even if verification consumes less.** This applies to contract verifiers as well. The verification costs above are therefore minimum work requirements, not a promise to refund an oversized proof budget.

Sources: [protocol verifiers](https://eips.ethereum.org/EIPS/eip-8141#protocol-verifiers), [settlement](https://eips.ethereum.org/EIPS/eip-8141#transaction-settlement), [earlier signature-list draft](https://github.com/ethereum/EIPs/blob/d27448e08f60513856bbe228ea7ce04f156209dc/EIPS/eip-8141.md).

### Minimal leanSPHINCS transaction

Assume an existing PQ smart account sends a minimal self-paid transaction with three frames:

1. `PROOF`: verifies one leanSPHINCS signature.
2. `VERIFY`: checks the claim and approves execution and payment.
3. `SENDER`: performs one user operation with no calldata or value transfer.

The proof frame contains a 32-byte public key, a 32-byte zero message selecting the canonical transaction hash, and the 7,740-byte signature. It therefore contributes **7,804 bytes** to the calldata floor.

| Floor component | Gas |
| --- | ---: |
| Frame-transaction base | 12,000 |
| Three frame charges | 3 × 475 = 1,425 |
| Proof-frame data | 7,804 × 64 = 499,456 |
| **Final floor** | **512,881** |

The proof's minimum execution limit is **13,300 gas**: 13,200 for leanSPHINCS verification plus 100 for warm verifier access. This is not added to 512,881. The transaction pays the greater of its calldata floor and its intrinsic-plus-execution charge.

Even with every public-key byte priced as nonzero, the standard intrinsic charge is at most **137,905 gas**, leaving **374,976 gas** of execution below the floor. A minimal `VERIFY` and `SENDER` therefore do not raise the total.

Under these assumptions, with no storage creation or blobs, the final charge is:

```text
512,881 gas
fee = 512,881 × effective gas price
```

### Benchmarking

For each protocol verifier, create EEST blocks containing one verifier path and measure them at several block sizes on every client. Fit the marginal verification time with `evm-gasfit` after controlling for the 475 per-frame charge, verifier-entry access, transaction decoding, and proof-data pricing.

Each verifier needs valid proofs, malformed inputs rejected during parsing, and invalid proofs that fail as late as possible. Run secp256k1 and P-256 with changing keys and messages to defeat accidental result caching. For leanSPHINCS, vary keys, messages, and signatures while keeping the required proof size fixed. Compare the fitted costs with **3,000**, **6,900**, and **13,200**, rather than inferring verifier prices from the calldata floor, which dominates large proofs. Contract-verifier execution should be benchmarked separately because it uses ordinary EVM gas rather than a native-verifier price.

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
