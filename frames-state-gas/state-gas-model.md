---
title: "Frames and EIP-8037 state gas: what to ship in Hegota, and how to reach strict limits later"
date: 2026-12-21
description: "What PR #12981 must change for frames to follow the EIP-8037 state gas model in Hegota, and the path to strict limits in a later fork."
categories: [EIP-8141, EIP-8037, State gas]
---

**Specifications:** EIP-8141 (Frame Transaction), EIP-8037 (State Creation Gas Cost Increase) \
**Date:** 21 December 2026 \
**Status:** Draft for review

| Document | Version |
| --- | --- |
| [PR #12981](https://github.com/ethereum/EIPs/pull/12981) | Head [`7600571`](https://github.com/jochem-brouwer/EIPs/blob/7600571bdcb30aa450a25e9a81a3b6c43ba68aba/EIPS/eip-8141.md), base `d2bd6d4` |
| EIP-8141 | ethereum/EIPs master at [`9d3f950`](https://github.com/ethereum/EIPs/blob/9d3f9505124460a9c2bfe1b5e3a78b052c1b16c1/EIPS/eip-8141.md) |
| EIP-8037 | [`9d3f950`](https://github.com/ethereum/EIPs/blob/9d3f9505124460a9c2bfe1b5e3a78b052c1b16c1/EIPS/eip-8037.md) |
| Gist | [EIP-8141 EVM impact analysis](https://gist.github.com/jochem-brouwer/5fd49c3acc2303dd6d6fd02a10e48320) |

## The problem

Frames and other transactions charge state gas differently today.

- **EIP-8037 (all other transactions).** One limit, `tx.gas`. State gas comes from a reservoir first, then "spills" into regular gas (`gas_left`). Below 16.7M gas the reservoir is empty, so state gas is in practice paid from `gas_left`.
- **EIP-8141 on master (frames).** Each frame declares `limits = [execution, state]` as two strict pools. State gas can only come from the state pool.

So the same contract code behaves differently depending on the transaction type (gist finding A1).

## Goals and plan

Changing EIP-8037 to strict limits in Hegota is not a good option:

- Legacy transactions carry one limit. Splitting it into two strict pools wastes gas: a 50/50 split can need up to twice today's gas limit.
- With strict limits, `gasleft()` no longer covers state. We do not yet know which deployed contracts break.

We therefore propose three goals:

1. **One EVM gas model.** EVM gas accounting must not depend on the transaction type. Frames charge state gas the way legacy transactions do (the EIP-8037 reservoir model).
2. **Strict limits are the long-term target.** Separate execution and state limits are the better design. Frames must be built so we can switch to them later.
3. **Switch once frames dominate.** After frames ship and users move their keys to PQ-safe signatures, frames become the main transaction type. A later fork then adds strict limits to frames and legacy transactions together. Legacy transactions must post larger gas limits, but few users will still send them.

This report covers:

- **Hegota:** what [PR #12981](https://github.com/ethereum/EIPs/pull/12981) must change to be correct and to keep the door open (section 2).
- **Later fork:** what frames and legacy transactions must change afterwards to move to strict limits (section 3).

## Summary

**Hegota: ship [PR #12981](https://github.com/ethereum/EIPs/pull/12981), with a few changes.** The PR moves frames to the EIP-8037 model. It matches EIP-8037 rule by rule. It also keeps the two-field frame format, which is what a later strict fork needs.

To make it correct:

- Rebase on master: send the newer set-key and set-delegate state charges through the reservoir, and keep the PR's `max_gas` formula under master's new cap check.
- Decide what happens when one frame clears a slot created by another: credit the clearing frame, credit the paying frame, or no refill (open question).

To keep the door open:

- Tell wallets to estimate and declare both limits as if they were strict.
- Tell paymasters to check each dimension separately.
- Reserve `TXPARAM 0x0B` for a future live state-gas read.

**Later fork: small for frames, larger for legacy.**

- **Frames:** remove the spill. Nothing else in the format has to change.
- **Legacy transactions:** derive two limits from `tx.gas`, replace the reservoir with a strict pool, and make tooling per dimension. Users post larger gas limits.
- **Main risk:** `gasleft()` stops covering state for every transaction. This affects contracts, not transaction types, so it needs its own analysis before that fork.

## 1. How the PR changes frames

[PR #12981](https://github.com/ethereum/EIPs/pull/12981) keeps both frame fields and gives them EIP-8037 meanings:

- `limits.execution` is the frame's starting `gas_left`.
- `limits.state` is the frame's starting `state_gas_reservoir`.

From there, the frame charges, refills and rolls back gas exactly as any other transaction. Other changes:

- Unused gas in a frame returns to the payer. It never passes to a later frame.
- `TXPARAM 0x0B` (live state-gas read) is removed. Like `GAS`, nothing exposes the reservoir.
- The calldata floor applies to the transaction total, as in EIP-8037 (fixes gist A6).
- The block reserves execution limits in both dimensions, as EIP-8037 does with `tx.gas`.

## 2. Hegota: what PR #12981 should change

### 2.1 Correctness

The PR matches EIP-8037 on every rule we checked: the pool split, spill, child calls, reverts, `GAS`, the refund cap, the calldata floor and block accounting. Gist findings A1, A2, A3 and A6 are resolved. Two items remain.

**1. Rebase on master.** The PR was written against an older version of EIP-8141. Master has changed two things the PR touches. This is rebase work, not a design change.

- **New state charges.** Master added a set-key state charge and a new step in set-delegate. Both charge state gas "from `state_gas_left`". The rebase must send them through the reservoir and then `gas_left`, as the PR already does for `APPROVE` and the older set-delegate text. Otherwise frames run two gas models.
- **`max_gas`.** Master added a `TX_MAX_TOTAL_GAS_LIMIT` check on `max_gas`, using its own strict-pool formula `max(intrinsic + Σexec, floor) + Σstate`. Keep the PR's formula, `max(intrinsic + Σexec + Σstate, floor)`, which matches EIP-8037's transaction-total floor, and apply master's check to it.

**2. Open question: cross-frame refills.** Frame A creates a slot. A later frame B clears it. Who gets the refill? There are three options:

- **Credit frame B (PR):** the refill goes to the frame that clears the slot.
- **Credit frame A (master):** the refill reduces the state usage of the frame that paid for the slot.
- **No cross-frame refill:** refills only apply within a frame. A slot created in one frame and cleared in another is treated like a slot created by one transaction and cleared by the next: A pays, and no one is refunded.

| | Credit B (PR) | Credit A (master) | No cross-frame refill |
| --- | --- | --- | --- |
| B's budget | ⚠️ Can grow from A's work | ✅ Bounded by B's own limits | ✅ Bounded by B's own limits |
| Receipts | ✅ Final when the frame exits | ⚠️ A's receipt can change after A exits | ✅ Final when the frame exits |
| Bookkeeping | ✅ Simple; `SSTORE` is not frame-aware | ⚠️ Needs a journal of which frame paid for each slot | ✅ Simple; `SSTORE` only needs to know which slots the current frame created |
| Receipt totals | ⚠️ Frame receipts no longer sum to the transaction's state usage | ✅ Frame receipts still sum correctly | ✅ Frame receipts still sum correctly |
| Create-then-clear across frames | ✅ Refilled, as in one legacy transaction | ✅ Refilled, as in one legacy transaction | ⚠️ The payer is charged for a slot that never reaches state. |

EIP-8037 has no independently budgeted frames, so it does not settle this. The no-refill option is the simplest and treats each frame as its own budget. Its cost is overcharging create-then-clear patterns that span frames. Before choosing, we should check:

- whether B's extra credit lets it do more than its paymaster approved (credit B only);
- whether anything depends on final receipts, or on receipts that sum;
- how each rule behaves when B reverts or an atomic batch unrolls;
- how common create-then-clear across frames would be in practice (no refill only);
- which rule a later strict fork prefers.

### 2.2 Keeping the door open

**The key property.** If a frame never spills state gas into `gas_left`, it behaves the same under the reservoir and strict models. This assumes both models use the same cross-frame refill rule. So a wallet that declares enough state gas today is already strict-compatible.

The PR already gets the big things right:

- **Two fields, not one.** A later fork keeps the encoding, signature hash, receipts and `FRAMEPARAM` fields. A single-limit frame would need a new encoding later.
- **`execution` means `gas_left`.** The same number is capped, reserved and introspected before and after the switch. Only the spill goes away.
- **No live state-gas read.** Removing `TXPARAM 0x0B` avoids freezing the reservoir model into contracts.
- **Scalar `max_fee`.** This fits EIP-7999's multidimensional pricing.

What the PR should add:

- **Wallet guidance (SHOULD).** Set `limits.state` to the frame's peak state gas, not the net figure in the receipt. Set `limits.execution` to its peak execution gas. Say that spill is a safety margin a later fork may remove. `eth_estimateGas` should return both limits per frame.
- **Paymaster guidance.** The sum of both limits bounds net state usage. To check that a frame can finish, check each dimension on its own.
- **Reserve `TXPARAM 0x0B`.** A strict fork will likely want a live state read back.
- **Block reservation.** Write it in terms of EIP-8037's per-dimension available gas, so later limit changes apply automatically.
- **Optional: transaction-level receipt split** of `[execution, state]` gas used.
- **Name the extension points.** The reserved flag bits and the length of `limits` can carry a strict opt-in or extra dimensions later.

## 3. Later fork: moving to strict limits

### 3.1 Frames

**Required:** remove the spill. State gas then comes only from `limits.state`, through one pool shared by all call depths.

**Optional:**

- Block reservation can drop to `Σ limits.state` in the state dimension.
- The mempool cap on validation state gas can be relaxed.

**Effect on existing transactions.** The signed fee ceiling is unchanged. But a frame that relied on spill now halts instead of finishing. It may pay more and take a different code path. Wallets that followed the guidance in 2.2 are not affected.

### 3.2 Legacy transactions (types 0–4)

**Two limits from one.** Legacy transactions carry only `tx.gas`, so the fork must derive an execution limit `E` and a state limit `S`. One option is `E = min(tx.gas / 2, TX_MAX_GAS_LIMIT)` and `S = tx.gas - E`.

- A transaction heavy in one dimension can need up to twice today's gas limit.
- Example: a 133k transaction gets about 66.5k of state gas. That is less than one new storage slot (97,920).
- Users must post larger limits and hold a larger up-front balance. Signed but unsent transactions may need re-signing.

Under the plan, this cost is acceptable because most users will have moved to frames.

**New charging rule.** EIP-8037's reservoir is replaced by the strict pool. Spill, LIFO refills and the merge step go away. The EVM gets simpler.

**Per-dimension tooling.** Validity checks, block reservation, receipts, `eth_estimateGas`, `eth_call`, mempool rules and system calls all handle two limits.

### 3.3 Risk for deployed contracts

This is the main open risk, and moving users to frames does not remove it. It depends on contract code, not on transaction type.

- **`gasleft()` no longer covers state.** Today, a `gasleft()` check before a call also covers the state the callee creates. Under strict limits it covers execution only. The transaction builder can set `S` so that a guarded call fails on its first new slot. Examples: ERC-2771 forwarders, Safe `safeTxGas`, ERC-4337 `callGasLimit`, OP `callWithMinGas`.
- **`gasleft()` loops.** Loops that write state while `gasleft()` stays above a reserve can run out of `S` and revert all progress. Examples: batch payouts, queue processors, keeper jobs.
- **Something improves.** Hard-coded `call{gas: X}` into a state-creating callee, which EIP-8037 breaks, works again.

Before the later fork, we need data on which deployed contracts rely on these patterns.

## Method and caveats

- Sources: the gist, the PR diff, EIP-8141 at the PR base, head and master, EIP-8037, and execution-specs `forks/bogota` (`vm/gas.py`).
- The no-spill equivalence (2.2) and the contract risks (3.3) are our inferences, not spec text. The contracts named in 3.3 come from the gist and Ethereum Magicians, and were not re-read.
- Nothing was run against an implementation.
