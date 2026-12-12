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

For pricing, we can use the same methodology as EIP-8038. We generate blocks of several sizes to isolate the marginal cost of each opcode or variant, then fit the runtime measurements with `evm-gasfit` to isolate the cost of a single opcode.

The [execution-specs PR #4056](https://github.com/ethereum/execution-specs/pull/4056) already provides the block-filling and opcode-loop infrastructure. It should be updated for the latest proof-frame design (i.e., replace the signature-list model with proof frames) and extended to cover all the new opcodes and their variants.

Here is a summary of what is missing:

| Opcode | Missing benchmarks |
| --- | --- |
| `TXPARAM` | Update the existing `SIG_HASH` case to use a large ordinary frame-data payload instead of the removed signature-list payload. No additional selector benchmarks are needed. |
| `FRAMEPARAM` | No additional runtime variants are needed. The existing selector and frame-index sweep only needs to be updated to the proof-frame transaction format. |
| `FRAMEDATALOAD` | Use frame-data sizes `0`, `31`, and `32` bytes, matching the partial-word `CALLDATALOAD` benchmark. The PR already covers the complete and fully out-of-bounds runtime paths, so the meaningful addition is the 31-byte partially available, zero-padded read. |
| `FRAMEDATACOPY` | Extend the existing copy-size matrix from `0` and `32` bytes to `0`, `32`, `256`, and `1024` bytes, matching the other copy-opcode benchmarks. |
| `HASCLAIM` | Add a new benchmark using a maximum-size claim set and three variants: a hit on the first claim, a hit on the last claim, and a miss for a nonexistent claim. |
| `APPROVE` | Cover five variants: `EXECUTION_AND_PAYMENT` with an existing and a nonexistent sender; `EXECUTION` with an existing sender; and `PAYMENT` with an existing and a nonexistent sender. The PR already contains existing-sender combined and split approval shapes, which should be adapted into comparable benchmarks. The two nonexistent-sender payment variants are missing. |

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
| Data floor | **64 per frame-data byte** | Inherited EIP-7976 rate; base, per-frame, and applicable value-transfer overheads are added to construct the floor. |

Sources: [gas accounting](https://eips.ethereum.org/EIPS/eip-8141#gas-accounting), [per-frame cost](https://eips.ethereum.org/EIPS/eip-8141#per-frame-cost), [EIP-8038 parameters](https://eips.ethereum.org/EIPS/eip-8038#parameters), [EIP-7976](https://eips.ethereum.org/EIPS/eip-7976).

### Benchmarking

The main goal is to isolate three costs: the fixed cost of a frame transaction, the cost of one additional frame, and the additional cost of one value-bearing frame. We can follow the [EIP-2780 methodology](https://misilva73.github.io/eip-2780-repricing/methodology.html): measure several block sizes, estimate the marginal runtime of each transaction shape, and use non-negative least squares (NNLS) to separate the work represented by each count.

The model is:

```text
block runtime = intercept
              + base cost × transaction count
              + frame cost × total frame count
              + value cost × value-bearing frame count
```

Transaction count, frame count, and value-bearing-frame count must vary independently. Otherwise, NNLS cannot tell which cost caused the additional runtime.

All benchmarks use the same basic transaction shape. The sender is an existing contract, and the transaction begins with one minimal `VERIFY` frame that executes `APPROVE(EXECUTION_AND_PAYMENT)`. This is followed by a variable number of minimal `SENDER` frames. The transaction carries no frame data. Each `SENDER` frame performs no work beyond entering its target and optionally transferring `value = 1`.

Then, we vary the following parameters:

| Parameter | Variants | Purpose |
| --- | --- | --- |
| Block size | 5 transaction counts for every transaction shape | Estimates the marginal runtime of that shape while separating fixed block overhead. |
| Frame count | `1`, `2`, `32`, and `64` total frames | Separates fixed per-transaction work from work repeated for every frame. These correspond to one `VERIFY` frame and `0`, `1`, `31`, or `63` `SENDER` frames. |
| Sender reuse flag | One existing contract sender reused across the block vs. a distinct existing contract sender for every transaction | Captures client caching and repeated versus distinct sender-account updates. Contract senders keep proof verification and proof data out of these measurements. |
| Value-bearing flag | All `SENDER` frames use `value = 0` vs. `value = 1` | Measure added cost of value transfer. |
| Recipient type | Cases from `test_ether_transfers_onchain_receivers`: `diff_to_self`, `diff_to_existent` (EOAs), `diff_to_nonexistent`, `diff_to_contract_diff_max`, `diff_to_contract_minimal`, and `diff_to_delegated_contract_diff` | Uses the EIP-2780 receiver cases that cover self-transfer, account creation, codeless entry, minimal code execution, delegation resolution, and worst-case code loading. |
| Recipient reuse flag | One existing recipient reused across the block vs. a distinct existing recipient for every transaction | Covers repeated balance updates and warm accesses versus updates to many accounts and cold accesses. |

Running every combination of these parameters would require about 144 transaction shapes before varying block size. To speed up benchmarking, we fit the model separately for each recipient condition and use the following subset:

| Group | Value flag | Frame counts | Sender reuse flag | Recipient type + reuse flag | Shapes |
| --- | --- | --- | --- | --- | ---: |
| Shared anchor | `0` | `1` | Reused vs. distinct | None (no `SENDER` frames) | 2 |
| Base and frame cost | `0` | `2`, `32`, `64` | Distinct | Each of the 10 conditions | 30 |
| Value cost | `1` | `64` | Distinct | Each of the 10 conditions | 10 |
| **Total** | | | | | **42** |

The 10 recipient conditions cross recipient type with the recipient reuse flag are:

- `diff_to_existent`, `diff_to_contract_diff_max`, `diff_to_contract_minimal`, and `diff_to_delegated_contract_diff` run with a reused and a distinct recipient, giving 8 conditions.
- `diff_to_nonexistent` runs with distinct recipients only, because the first value transfer creates the account and a reused recipient would no longer be nonexistent.
- `diff_to_self` targets the sender, so its reuse follows the sender reuse flag.

With 5 block sizes per shape, this is 210 blocks per client.

A one-frame transaction contains only the `VERIFY` frame and never touches a recipient, so its runtime is the same for every recipient condition. It is measured once and included in every per-recipient fit. Each fit therefore uses five transaction shapes to estimate three per-transaction costs, which leaves two degrees of freedom to check that frame cost is linear in frame count. The two-frame shape contains a single `SENDER` frame, so it isolates the first, cold access to the recipient; in the 32- and 64-frame shapes, every frame after the first reaches an already warm recipient. The value-bearing shape uses 64 frames to match a `value = 0` shape and to maximize the signal, with 63 value-bearing frames per transaction.

The fitted results should be read as follows:

- The base cost should be approximately the same across all recipient fits, because the recipient only affects `SENDER` frames. A base cost that varies by recipient indicates that recipient-dependent work is being attributed to the base cost.
- The two anchor shapes measure the effect of sender reuse on the base cost. The per-recipient shapes use distinct senders on the assumption that this is the worse case. If the anchors show that reuse is more expensive, the per-recipient shapes should use a reused sender instead.
- `diff_to_self` is excluded from the 6,000 value charge, so its fitted value cost should be close to zero.

If the residuals suggest nonlinearity, two optional additions can be made: a `value = 1` shape with 32 frames for each recipient (10 more shapes) to test linearity of the value cost, and a reused-sender shape with 64 frames for one recipient (1 to 2 more shapes) to test whether sender reuse also affects the frame cost.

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
