# PQ frame transactions under today's demand: analysis plan

**Status:** draft plan, 16 December 2026. Nothing below is a result, except the rough sizing in Section 2, which is labelled as such.

## 1. Question and scope

**Question.** If demand stays as it is today, what happens to block utilisation and the base fee when every account moves to post-quantum (PQ) authentication and sends frame transactions (EIP-8141) signed with leanSPHINCS?

**Counterfactual.** The same transactions (the same "work") are sent, but each one is wrapped in a frame transaction with a leanSPHINCS `PROOF` frame. Users react to the higher cost per transaction through the same price-elastic demand used in the EIP-8483 spam analysis. Two runs share everything except the transaction format:

- **Baseline:** Glamsterdam rules, today's transactions as ECDSA transactions.
- **PQ:** the same rules and demand, with every transaction repriced as a leanSPHINCS frame transaction.

**In scope:** the outer transaction signature, the steady state after the switch, and the transition path from today's equilibrium to the new one.

**Out of scope for the first pass:** signatures checked inside contracts (permits, ERC-4337 UserOperations, multisigs, ERC-1271), one-off migration costs (key registration, delegation), batching several actions under one proof, and network effects of larger blocks beyond a byte count. Section 10 lists these again.

## 2. Why the answer is not obvious: rough sizing

The following is a rough pass on one cached replay slice: 3,999 blocks (25,300,000–25,303,999, June 2026) from the Glamsterdam replay, under the `amsterdam` schedule. It swaps an assumed 21,000-gas legacy base for the EIP-8141 frame base of 12,000 gas, adds a 3,000-gas `VERIFY` frame, and recovers calldata crudely from the floor. The 21,000 is exact for plain transfers, which still pay 21,000 in this replay, but too high for contract calls, whose intrinsic gas under `amsterdam` is about 15,000–15,600 (see Section 4.2). Treat the numbers as orders of magnitude only.

| Quantity | Today (Glamsterdam schedule) | Rough PQ frame repricing |
| --- | ---: | ---: |
| Transactions per source block | 320 | 320 |
| Execution gas per source block, $E_0$ | 35.3M | ≈142M (×4.0) |
| State gas per source block, $S_0$ | 26.0M | 26.0M (unchanged) |
| Share of transactions where the calldata floor binds | 2.8% | 95.6% |
| Execution plus state gas per source block, $E_0 + S_0$ | 61.3M | ≈168M (×2.7) |
| Execution gas per transaction, p10 / median / p75 | 21k / 40k / 57k | 393k / 395k / 395k |
| Each transaction's PQ-over-today execution-gas ratio, p10 / median / p75 | ×1 (reference) | ×2.0 / ×9.8 / ×18.8 |

The driver is the calldata floor, not the verifier. A frame transaction's floor is $12{,}000 + 64 \times$ (encoded frame bytes). The 5,746-byte proof frame alone puts the floor at about 385k gas, so a plain transfer goes from about 21k gas to about 385k (×18). The 21,300-gas verifier limit barely matters next to it.

The consequence: at today's demand level ($L = 1$) and today's prices, execution demand alone (≈142M per source-block equivalent) exceeds the 100M target. The base fee must rise until elastic demand gives up enough work. Where it settles depends on three inputs this plan treats as primary: the elasticity, how tips scale when transactions get bigger, and the composition of transactions, because floor-bound small transactions face a far larger price shock than heavy ones.

## 3. Approach

The plan has five steps, mirroring the EIP-8483 spam analysis (`eip-8483-spam-analysis` at `e18da5a`):

1. **Reprice every transaction** in the Glamsterdam replay trace as a leanSPHINCS frame transaction (execution and state gas, floor, bytes).
2. **Static check:** reprice today's blocks as they were mined, with no behavioural assumption. This shows how much of today's work would no longer fit.
3. **Aggregate** the repriced trace into a few demand classes, each with a baseline and a PQ bundle of execution and state gas per unit of work.
4. **Run the aggregate block model** (Section 5 of the spam analysis's `MODEL.md`), with the attacker removed and demand counted in units of work rather than gas. Add a closed-form steady-state solver as a check, and a fixed-demand bound in which no one changes behaviour.
5. **Report** utilisation, base fee, throughput and cost per transaction for the baseline and PQ runs, across scenarios.

Steps 1, 2 and the fixed-demand bound depend only on the protocol and the trace. The elastic runs add behavioural assumptions on top. The report keeps the two apart.

## 4. Step 1: reprice each transaction

### 4.1 Data

- **Replay rows:** all 44,013,261 per-transaction rows of the Glamsterdam simulator's run `20260907T122124Z` (simulator commit `5f520ed`), read from `gas_analysis.gas_analysis_tx_gas_result FINAL` on ClickHouse with `chain_id = 1`, `analysis_config_hash = 0xaf08989b…f347` and `schedule_name = 'amsterdam'`. That dataset covers exactly blocks 25,168,786–25,319,985 (151,144 blocks, one `schedule_config_hash`). The rows hold per-transaction intrinsic, total, state and floor gas. Use all rows, as the demand anchors $E_0$ and $S_0$ did.
- **Enrichment**, from Xatu on ClickHouse over the same block range, joined by `tx_hash`. From `canonical_execution_transaction`, read with `FINAL` (without it the range has 99,057,774 rows for 44,013,261 transactions): calldata length and zero-byte count, `value > 0`, `from` and `to` (null `to` means contract creation; `from = to` is a self-transfer, which skips the recipient and value charges), transaction type, and access-list (addresses and storage keys), authorization-list and blob counts. From `execution_transaction`: `size`, the transaction's encoded size in bytes. That table covers the range exactly (151,144 blocks, 44,013,261 unique hashes, checked 18 December 2026).

**ClickHouse access.** Both sources are read directly with `clickhouse-connect`, so the analysis can be rerun from this repository alone. The connection follows the Glamsterdam simulator's conventions (`data/load_tx_gas_results.py` there):

- **Credentials** live in `block-sim/secrets.json`, which is gitignored and never committed. It uses the simulator's keys, `xatu_username` and `xatu_password`, so the same file works in both repositories. `block-sim/secrets.example.json` shows the shape with placeholder values.
- **Host:** `clickhouse.xatu.ethpandaops.io`, port 443, over TLS. The replay table is in the `gas_analysis` database of the same cluster, read with the same credentials.
- **Queries** are fetched in 5,000-block chunks, as the simulator does. Replay queries must filter on the table's primary-key prefix (`chain_id`, `analysis_config_hash`, `schedule_name`), because the cluster rejects queries that do not use the primary key. Xatu queries filter on `meta_network_name = 'mainnet'` and the block range. Each chunk is cached under `block-sim/data/` (gitignored) as parquet, with a provenance file next to it recording the query, the hashes, the block range, the row count and the fetch time. The table can change over time, so the cache and its provenance are kept.
- **Check against the published run.** The fetched replay rows must reproduce the run's `replay_outcome_summary.csv` (release `run-20260907T122124Z` of `misilva73/glamsterdam-gas-limit-sim`): 44,013,261 transactions, 151,144 blocks, 5,440,027,227,711 execution gas ($\max(\text{total} - \text{state}, \text{floor})$) and 3,830,377,616,460 state gas. These totals were confirmed against the table on 17 December 2026 and are pinned in the code.
- **Check on the join:** every replay row must find exactly one enrichment row by `tx_hash`, and the transaction type must agree between the two sources.

### 4.2 Gas model of the frame version

For each transaction $i$, the baseline gives state gas $s_i$, raw execution gas $x_i$ (schedule total minus state), intrinsic gas $I_i$, floor $f_i$, and capacity execution gas $e_i = \max(x_i, f_i)$. The body's execution, $b_i = x_i - I_i$, is assumed unchanged. The frame version is one `PROOF` frame, one `VERIFY` frame on the sender, and one `SENDER` frame that carries the original call:

$$e'_i = \max\bigl(I'_i + \ell_{\mathrm{proof}} + v + b_i,\ F'_i\bigr), \qquad s'_i = s_i,$$

$$I'_i = 12{,}000 + 3 \times 475 + c(\text{proof header}) + 16 \times 5{,}682 + c(\text{calldata}_i) + 6{,}000 \cdot \mathbb{1}[\text{value}_i > 0], \qquad F'_i = 12{,}000 + 64 \sum_{\text{frames}} \mathrm{len}_{\mathrm{RLP}},$$

where $c(\cdot)$ is ordinary 4/16 data pricing, $\ell_{\mathrm{proof}} = 21{,}300$ is the proof frame's declared limit (charged in full), and $v$ is the `VERIFY` frame's gas. Parameter values come from [`reports/frames-pricing-overview.md`](../reports/frames-pricing-overview.md) (EIP-8141 revision `2a8d5a4662`).

Points to resolve in this step:

- **Which baseline intrinsic gas is replaced.** The rules are `calculate_intrinsic_cost` in `src/ethereum/forks/amsterdam/transactions.py` of execution-specs, branch `forks/amsterdam` at `168980009`. Execution intrinsic gas is `TX_BASE` (12,000), plus the recipient (3,000 `COLD_ACCOUNT_ACCESS`, or `CREATE_ACCESS` and init-code cost for a creation), plus 6,000 if `value > 0`, plus calldata at 4 gas per token, plus access-list and authorization charges. Self-transfers skip the recipient and value charges. The floor is 12,000 plus the recipient and value charges, plus 64 gas per calldata byte and the access-list data surcharge. A plain transfer pays 21,000, and a call with a 4-byte selector and no value pays 15,064, the replay's minimum. Subtract exactly what the legacy transaction paid for its base, recipient, value and calldata. The identity check (Section 4.3) confirms that the replay used these rules.
- **$v$, the `VERIFY` frame.** EIP-8141's default code accepts only secp256k1 claims, so a PQ account needs a small verify contract: load the stored key hash, `HASCLAIM` on the proof's claim, then `APPROVE(EXECUTION_AND_PAYMENT)`. That costs roughly 100–5,000 gas depending on where the key hash is stored. It is not measured: at about 1% of a floor-bound transaction's ~385k gas, it barely moves the results. Default: 5,000 gas; sensitivity: 2,000 and 10,000 gas.
- **Target access.** A legacy transaction's `to` access is part of its base. In a frame transaction, the 100 (warm) or 3,000 (cold) gas is charged inside the frame. Account for it once.
- **Contract creation.** A frame transaction cannot deploy directly, so a legacy creation becomes a `SENDER` frame to a deterministic `CREATE2` factory (the EIP-7997 predeploy), with frame data `salt (32 bytes) ‖ init code`. Its body $b_i$ (init-code execution and code deposit) is unchanged. `CREATE_ACCESS` (12,000) and the init-code cost (2 gas per word) move from intrinsic gas to the `CREATE2` opcode, so they cancel. What is added, for $w$ words of init code:
  - 3,000 for cold access to the factory, charged in the frame;
  - the salt's data cost: 4/16 gas per byte in intrinsic gas, and 64 gas per byte in the floor, through the frame's encoded length;
  - copying the init code into memory: 3 + 3 per word (`CALLDATACOPY`), plus memory expansion of $3w + \lfloor w^2/512 \rfloor$;
  - hashing for `CREATE2`: 6 per word;
  - about 100 gas of factory execution (an assumption: pushes, `CREATE2` setup, return).

  In total about $3{,}100 + 12w + \lfloor w^2/512 \rfloor$ plus the salt's data cost. Report the number and share of creations, and their gas before and after.
- **Special types.** EIP-7702 transactions (1%) keep their authorizations. Blob transactions (0.4%) keep their blobs. Access lists (0.1%) are dropped. A transaction is valid only if $\max(I' + \sum \text{limits}, F') \le 16{,}777{,}216$: count those that would exceed the cap.
- **Bytes.** Build the RLP size of the frame version from its frames, for a block-size check against EIP-7934. The baseline size is Xatu's `size` (Section 4.1).

### 4.3 Checks

- **Identity.** With the proof frame removed and legacy intrinsic rules restored, the code must reproduce $e_i$ for every row.
- **Fixture.** The minimal leanSPHINCS transaction in the frames overview must give 384,672 gas. Hand-check five representative shapes (a transfer, an ERC-20 transfer, a swap, a creation and a large-calldata transaction) against the formulas above, term by term. Optional: run the same shapes as frame transactions on execution-specs `forks/bogota` (at `10b6ce9c6`, which includes PR #4056 and the 5,682-byte leanSPHINCS layout).
- **Floor branch.** Test that the share of transactions switching from the body branch to the floor branch is consistent with the calldata distribution.

## 5. Step 2: static check on today's blocks

Before any demand model, reprice each historical block exactly as it was mined: same transactions, same order, every transaction in its frame version. No elasticity, tips or fee caps are involved, so this is the most defensible number in the analysis.

For each source block $b$, compute $E_b = \sum_{i \in b} e_i$, $S_b = \sum_{i \in b} s_i$, their PQ counterparts $E'_b$ and $S'_b$, and the bytes per block. Report, baseline against PQ:

- the distribution of $E_b$, $S_b$ and $\max(E_b, S_b)$ (median, p90, p99);
- the share of blocks above the 100M target and above the 200M limit;
- the binding dimension, execution or state;
- the bytes per block, compared with the EIP-7934 cap;
- the work that fits: for blocks over the limit, the share of their work that would have to wait for the next block.

The source blocks were mined under a 60M limit, so their gas under the Glamsterdam schedule is small next to 200M. The static check therefore answers a narrow question: does today's mined load still fit once repriced? The fee-market effect comes from Step 4, where demand responds to the lower Glamsterdam prices.

The static check also validates the aggregation. Summed over all blocks, $E'_b$ and $S'_b$ must match the class totals of Step 3.

## 6. Step 3: demand classes

The price shock differs widely by transaction: about ×18 for a floor-bound transfer and under ×2 for heavy DeFi calls. A single aggregate bundle would mix these into a single averaged multiplier and misstate how much demand drops. The plan keeps the aggregate model but splits demand into $K$ classes by the per-transaction cost ratio

$$k_i = \frac{e'_i + s'_i}{e_i + s_i}.$$

$K$ is chosen from the data (Section 6.1). The prior is $K = 3$: floor-bound small transactions, mid-sized transactions and heavy transactions. Cut points are work-weighted quantiles of the $k_i$ distribution. $K = 1$ is the comparison run. For each class $c$, record per source block the baseline bundle $(E_{0,c}, S_{0,c})$, the PQ bundle $(E'_{0,c}, S'_{0,c})$, the class's work-weighted $k_c$, its transaction count and its bytes. The sum over classes must equal the $E_0$ and $S_0$ anchors of the spam analysis (`inputs/demand_anchors.json`).

### 6.1 Choosing $K$

$K$ is chosen by checking how much the results move as it grows, before any block-model run.

**Why $K$ matters.** Classes change results only through the shape of demand inside each class. With the headline tip rule ($\lambda = 1$) and the clamp not binding, class demand is proportional to $k_c^{-\epsilon}$, so merging transactions into a class replaces the average of $k_i^{-\epsilon}$ with $k_c^{-\epsilon}$. That error is small when $\epsilon$ is small or the class is narrow. It grows with $\epsilon$, under the tip-per-transaction rule ($\lambda = 0$), where $\tilde P_c = k_c \bar B + \bar\pi$ is not a power of $k_c$, and wherever the clamp at $r_{\min}$ binds for some transactions but not others.

**Reference.** The closed-form solver can be run with every transaction as its own class ($K = N$), using its own $k_i$, $e'_i$ and $s'_i$. Each evaluation is a vectorised sum over the 44M rows, so a bisection on $B^*$ takes seconds. This per-transaction solution is the exact answer the classes approximate, so each $K$ is measured against it rather than against another $K$.

**Sweep.** For $K \in \{1, 2, 3, 4, 5, 8, 12\}$, with cut points at work-weighted quantiles of $k_i$, solve the closed form in every cell of the elastic scenario grid (Section 8: $L$, $\epsilon$, $\lambda$ and proof-byte pricing). Record, against the reference:

- the settled base fee $B^*$, as a relative error;
- work included, overall and in three fixed reporting groups (floor-bound small, mid-sized, heavy), as an error in percentage points;
- execution utilisation at the settled state.

**Rule.** Use the smallest $K$ with $B^*$ within 2% of the reference and included work within 1 percentage point, in every grid cell. If no $K$ up to 12 meets the rule, report the worst cells and use $K = 12$. As a check on the cut-point rule, repeat the chosen $K$ with cut points equally spaced in $\log k_i$.

**Block-model check.** The closed form covers only the settled state. The transition path can also depend on $K$, through the packing order between classes and the queue. Run the block model at the chosen $K$ and at $2K$ for the headline scenario and for $\lambda = 0$, and compare the settled values, the blocks to reach 90% of the new base fee, and the peak backlog. If they differ by more than the rule's tolerances, raise $K$.

**What does not depend on $K$.** The fixed-demand bound (Section 7.6) uses each transaction's own fee cap, so it is solved per transaction and needs no classes. Results by group are always reported in the three fixed reporting groups, whatever $K$ the model uses, so they stay readable.

Output: `inputs/k_selection.csv`, with one row per $K$, cut-point rule and grid cell, and the errors above.

## 7. Step 4: block model

**What the model is.** The block model simulates the fee market one block at a time. It does not track individual transactions. In each block it keeps a few totals per demand class: how much new work arrives, how much is waiting, and how much is included. It then updates the base fee from the gas included. It is the spam analysis's model (`eip8483/block_model.py` at `e18da5a`, Section 5 of its `MODEL.md`) with the attacker removed and demand split into the classes of Section 6. The model is calibrated so that its settled state matches the Glamsterdam simulator, which does track individual transactions, but it runs a scenario in seconds instead of hours. That is what makes the scenario grid of Section 8 affordable.

**Unit of work.** Demand is counted in units of work, not in gas. One unit of work is what the transactions of an average source block do. Under today's rules it costs $E_0 + S_0$ gas. Sent as frame transactions, the same work costs $E'_0 + S'_0$ gas. Counting this way keeps "the same work" fixed between the baseline and PQ runs: when frame transactions make the same work use more gas, users see a higher price for that work, not more transactions.

### 7.1 Notation

| Symbol | Meaning | Value or source |
| --- | --- | --- |
| $t$ | Block number within a run | — |
| $c$ | Demand class, $c = 1, \dots, K$ | Section 6 |
| $k_c$ | Class $c$'s cost ratio: gas per unit of work as frame transactions, over gas per unit of work today | Section 6; $k_c = 1$ in the baseline |
| $E_{0,c}$, $S_{0,c}$ | Class $c$'s execution and state gas per unit of work today | Section 6 |
| $E'_{0,c}$, $S'_{0,c}$ | The same, as frame transactions | Section 6 |
| $B_t$ | Base fee in block $t$, in wei per gas | Model state |
| $\pi(B)$ | Mean tip per gas that today's users pay when the base fee is $B$ | Tip curve from the trace (spam analysis, `inputs/references/glamsterdam_tip_curve.csv`) |
| $\bar B_t$, $\bar\pi_t$ | Smoothed recent base fee and tip: exponential moving averages with weight $2/(H+1)$ on the latest block | Model state |
| $H$ | Memory of the price signal | 200 blocks (40 minutes) |
| $P_0$ | Price per gas (base fee plus tip) at which today's demand was observed | 1.01 gwei: gas-weighted trace mean |
| $\tilde P_{c,t}$ | Price that class $c$ users see for one gas of today's work | Step 1 below |
| $\lambda$ | Tip rule: how wallets set tips when transactions get bigger | 1 (headline), 0 (sensitivity) |
| $L$ | Demand level: multiple of today's demand at price $P_0$ | 1 (headline), 1.5, 2.5 |
| $\epsilon$ | Price elasticity of demand | 0.2 (headline); 0 to 1 |
| $r_{\min}$, $r_{\max}$ | Bounds on how far price can move demand, relative to $L$ | 0.05 and 20 (simulator settings) |
| $m_{c,t}$ | Demand multiplier: units of class-$c$ work arriving in block $t$ | Step 2 below |
| $h_j$, $w_j$ | Fee-cap groups: a share $w_j$ of new work will pay up to $h_j$ times the base fee it arrived at | 5 groups of 20% each, $h_j$ = 1.16, 1.59, 2.38, 4.06, 16.0 (trace quintiles of `max_fee_per_gas` over the base fee) |
| $E_t$, $S_t$ | Execution and state gas included in block $t$ | Step 4 below |
| $G$, $T_G$ | Gas limit and target, each applied to execution and to state gas | 200M, 100M |
| $U_t$ | Gas usage the base fee responds to | Step 5 below |
| $\kappa$, $\kappa'$ | Usage calibration factor, baseline and PQ | $\kappa = 1.06$; $\kappa'$ recomputed from the repriced trace |

The class bundles are rescaled by the spam analysis's calibration of arrivals per unit multiplier (37.3M execution and 25.2M state gas, against the trace's 36.0M and 25.3M), so that the baseline run matches the simulator.

### 7.2 One block, step by step

1. **Users look at recent prices.** Users react to a smoothed price, not to the latest block. A class-$c$ user needs $k_c$ times as much gas for the same work, so the base-fee part of their cost scales by $k_c$. The tip part depends on how wallets set tips, through $\lambda$:

   $$\tilde P_{c,t} = k_c\, \bar B_t + k_c^{\lambda}\, \bar\pi_t.$$

   With $\lambda = 1$, wallets keep the tip per gas, so the tip per transaction also scales by $k_c$. With $\lambda = 0$, they keep the tip per transaction, so the tip per gas falls to $\bar\pi_t / k_c$. Tips matter here because they dominate the price near the base-fee floor: in the trace, the mean tip is 0.73 gwei against a 0.29 gwei base fee. In the baseline, $k_c = 1$ and $\tilde P = \bar B + \bar\pi$, which is the spam analysis's price signal.

2. **New work arrives.** Each class adds new work in proportion to its demand multiplier:

   $$m_{c,t} = L \cdot \mathrm{clamp}\Bigl[\bigl(\tilde P_{c,t}/P_0\bigr)^{-\epsilon},\ r_{\min},\ r_{\max}\Bigr].$$

   At $L = 1$ and $\tilde P = P_0$, $m = 1$: today's demand. A higher price means less work, with elasticity $\epsilon$. The clamp limits the response to between 0.05 and 20 times $L$. Class $c$ then adds $m_{c,t} E'_{0,c}$ execution gas and $m_{c,t} S'_{0,c}$ state gas to the queue (or $E_{0,c}$ and $S_{0,c}$ in the baseline).

3. **The new work gets a fee cap.** The arriving work is split into the five fee-cap groups. Share $w_j$ will pay up to $h_j B_t$ per gas, so its cap is set relative to the base fee it arrived at, as wallets do. In any block, queued work is eligible only while the base fee is at or below its cap. Above its cap it is not dropped. It waits until the base fee falls back.

4. **The block is filled.** All eligible work, both waiting and new, is included up to the limit $G$ in both execution and state gas. If it does not all fit, each eligible part of the queue is included in the same proportion, so it keeps its mix of execution and state gas, and the rest waits for the next block. Between classes:
   - With $\lambda = 1$, every class pays the same tip per gas, so including all classes in the same proportion is what a builder ordering by tip would do.
   - With $\lambda = 0$, class $c$ pays $\pi / k_c$ per gas, so heavy transactions (low $k_c$) outbid floor-bound ones. Classes are then included in order of tip per gas, lowest $k_c$ first. This step is new compared with the spam analysis, where all ordinary demand was one class.

5. **The base fee updates.** The base fee responds to the busier of the two dimensions:

   $$U_t = \max(\kappa' E_t,\ S_t), \qquad B_{t+1} = B_t + \Bigl\lfloor B_t\, \frac{U_t - T_G}{8\, T_G} \Bigr\rfloor,$$

   in integer arithmetic, with a floor of 1 wei. This is EIP-1559, with the base fee moving by at most 12.5% per block. The factor $\kappa'$ accounts for something the totals lose. In real blocks the mix of execution and state gas varies, so the larger of the two is, on average, above the average mix. Today that adds 6% ($\kappa = 1.06$). For the PQ runs, $\kappa'$ is the mean of $\max(E'_b, S'_b)$ over the mean of $E'_b$ across source blocks. With execution gas dominating, it should be close to 1.

6. **The price signal updates.** $\bar B$ and $\bar\pi$ move towards this block's $B_t$ and $\pi(B_t)$, with weight $2/(H+1) \approx 1\%$.

With $K = 1$ and $k_c = 1$, these steps are exactly the spam analysis's model without the attacker. A unit test checks this.

### 7.3 Runs

- **Warm-up.** Start from the simulator's starting base fee and run the baseline ($k_c = 1$, today's bundles) for 7,200 blocks (one day). The settled base fee and utilisation must match the spam analysis's for each demand level $L$. This checks the port and gives the starting state of the switch.
- **Switch.** At block $t_0$, every class switches to its frame-transaction bundle: new work arrives as $E'_{0,c}$ and $S'_{0,c}$, and work already queued is repriced the same way, as every account switches at once. The same work now needs about 2.7 times the gas, so blocks go above target and the base fee climbs, by at most 12.5% per block. Users respond only through the smoothed price, about $H$ blocks behind, so demand stays high at first and a queue can build. The run continues until it is stationary: the mean base fee over the last 1,000 blocks is within 1% of the mean over the 1,000 before.
- **Recorded per block:** $B_t$, $E_t$, $S_t$, $U_t$, and per class the work arrived, included and queued. Section 9 lists what is reported from them.

### 7.4 What the switch shows

- **The transition:** how many blocks the base fee takes to reach 90% of its new level, whether it overshoots, and how large the queue gets on the way.
- **The new settled state:** base fee, utilisation of each dimension, and how much work is included compared with the baseline, overall and by class: how much demand is priced out, and whose.

### 7.5 Closed-form check

In the settled state, the base fee is steady, so on average blocks sit exactly at target, and the smoothed prices equal the current ones ($\bar B = B^*$, $\bar\pi = \pi(B^*)$). Fee caps are relative to the arrival base fee, so they do not bind in a steady state. The settled base fee $B^*$ then solves

$$\max\Bigl(\kappa' \sum_c L\, m_c(B^*)\, E'_{0,c},\ \sum_c L\, m_c(B^*)\, S'_{0,c}\Bigr) = T_G,$$

where $m_c(B)$ is step 2's multiplier divided by $L$, at $\tilde P_c = k_c B + k_c^{\lambda} \pi(B)$. Find it by bisection. If demand is below target even at the floor, the base fee settles at the floor instead. $B^*$ checks the block model's settled values. It is also used for fast sweeps, including the choice of $K$ (Section 6.1).

### 7.6 Fixed-demand bound

The bound assumes no one is priced out by the higher cost of work: $\epsilon = 0$, so $m_{c,t} = L$ in every block. It is the mechanical upper bound on utilisation and the base fee, quoted next to the elastic results.

It needs one change to the model. The spam analysis scales each arrival's fee cap to the base fee at which it arrives. With fixed demand, that rule never lets anyone leave: if PQ demand sits between the target and the limit, blocks stay above target and the base fee rises without end. The bound therefore uses each transaction's **historical** `max_fee_per_gas` from the replay rows, held fixed in gwei, as the signed cap is. Work leaves (is dropped, not delayed) once the base fee exceeds its cap. Let $G_c(B)$ be the share of class $c$'s work whose cap is at least $B$. The settled base fee then solves

$$\kappa' \sum_c L\, G_c(B^{\dagger})\, E'_{0,c} = T_G.$$

Report three things:

- **$B^{\dagger}$:** the base fee at which enough work has dropped out through its fee cap alone.
- **Who drops out:** the work lost by class.
- **The transition:** blocks to reach $B^{\dagger}$, and the backlog built on the way. If PQ demand exceeds the 200M limit, the backlog grows until fee caps cut it back below the limit.

The bound is pessimistic about price and optimistic about demand. Real users would leave before reaching their cap, and would resubmit with a higher cap instead of being dropped. The elastic runs cover the first effect. The second is not modelled.

## 8. Scenarios

| Axis | Values | Headline |
| --- | --- | --- |
| Demand level $L$ (the spam analysis's cases) | 1 (today's trace demand), 1.5, 2.5 | **1** |
| Elasticity $\epsilon$ | 0 (fixed-demand bound, Section 7.6), 0.1, **0.2**, 0.5, 1.0 | 0.2 |
| Tip rule $\lambda$ | **1** (per gas), 0 (per transaction) | 1 |
| Adoption $\alpha$ (share of work moved to PQ) | 0, 0.25, 0.5, 0.75, **1** | 1 |
| `VERIFY` gas $v$ | 2k, **5k**, 10k | 5k |
| Proof size | **5,682 bytes** (spec); a 2–8 KB sweep | spec |
| Proof-byte pricing | **(P1)** spec: proof bytes count towards the 64-gas floor; **(P2)** proof bytes excluded from the floor (16 gas per byte only); **(P3)** proof bytes in the floor at a discount | P1 |
| Gas limit | **200M** (Glamsterdam); 300M, 400M | 200M |
| Classes $K$ | 1, **chosen $K$** (Section 6.1) | chosen $K$ |

P2 and P3 are not current spec. They show how much of the effect comes from the floor rather than from verification, which is the lever a pricing change would use.

## 9. Outputs

The report opens with the results that need no behavioural assumption, then adds behaviour step by step:

1. **Static check (Step 2):** gas and bytes per block for today's blocks repriced, and the share of blocks above the target and the limit.
2. **Fixed-demand bound (Section 7.6):** $B^{\dagger}$, utilisation, and the work dropped by class.
3. **Elastic runs:** the scenario grid below.

For each elastic scenario, baseline against PQ:

- **Base fee:** the settled value, its ratio to the baseline, and the transition path after the switch (blocks to reach 90% of the new level, peak backlog).
- **Utilisation:** execution and state, as a share of the limit and of the target, the share of blocks above target, and which dimension binds.
- **Throughput:** transactions per block, and work included as a share of the baseline, overall and by class (how much demand is priced out, and whose).
- **Cost per transaction:** in ETH at the settled prices, for a transfer, an ERC-20 transfer and a swap.
- **Bytes per block:** compared with the EIP-7934 cap.
- **Sensitivity:** a tornado chart of the settled base fee across the scenario axes.

## 10. Limitations to carry into the report

- **Frozen execution:** body gas and state are taken from the replay. Applications do not adapt, and transactions are not reordered.
- **Out-of-sample elasticity:** $\epsilon$ was calibrated on gas-price variation, but the PQ shock raises the cost of work 3–18 times at once. Report results across $\epsilon$ rather than as a point estimate.
- **Aggregate classes:** one $\epsilon$ for all classes, and packing only approximates builder ordering: all classes in proportion, or by tip per gas under $\lambda = 0$.
- **Excluded costs:** internal signatures, ERC-4337, migration costs and batching (which would lower the shock) are left out. Each is a separate extension.
- **Block size:** the byte count is checked against EIP-7934, but there is no propagation model.

**Optional cross-check:** a transaction-level run of the Glamsterdam simulator, fed with the repriced replay rows and with its demand redefined in units of baseline work. This gives distributions (p10/p90) that the deterministic model cannot.

## 11. Decisions to confirm

Each decision has a default, so work can start before it is settled.

1. **What "today's demand" means.** Default: $L = 1$, the trace demand of June 2026 at its observed price, reported with $L = 1.5$ and $L = 2.5$ for comparability with the spam analysis.
2. **Baseline rules.** Default: Glamsterdam (EIP-8037, 200M limit, 100M target), on the assumption that Hegota ships after it.
3. **Form of the PQ account.** Default: existing EOAs converted in place (same address, PQ key hash in account code, implicit `VERIFY` on the sender). There is then no new state in the steady state.
4. **Signature scope.** Default: the outer transaction signature only.
5. **Tip rule.** Default: tip per gas unchanged ($\lambda = 1$) as the headline, and tip per transaction ($\lambda = 0$) as the sensitivity.

## 12. Layout and steps

| Step | Script | Output |
| --- | --- | --- |
| 1a. Pin EIP-8141, leanSPHINCS and the schedule | `scripts/s1a_pin_protocol.py` | `inputs/frames_pin.json` |
| 1b. Fetch the replay rows and the Xatu enrichment from ClickHouse, check them, then join | `scripts/s1b_fetch_data.py` | `data/` (not committed) |
| 1c. Reprice transactions and run the checks | `scripts/s1c_reprice.py` | `inputs/repricing_summary.csv`, `inputs/repricing_checks.json` |
| 1d. Demand classes and anchors | `scripts/s1d_demand_classes.py` | `inputs/demand_classes.csv` |
| 1e. Calibration (reuse the spam analysis's; recompute $\kappa'$) | `scripts/s1e_calibration.py` | `inputs/references/` |
| 1f. Choose $K$: closed-form sweep against the per-transaction reference | `scripts/s1f_choose_k.py` | `inputs/k_selection.csv` |
| 2. Scenarios | `scripts/s2_scenarios.py` | `inputs/scenarios.json` |
| 3a. Static check on today's blocks | `scripts/s3a_static.py` | `results/s3a_static_*.csv` |
| 3b. Fixed-demand bound, closed-form solve and block-model runs | `scripts/s3b_runs.py` | `results/s3b_*.csv` |
| 4. Report | `scripts/s4_report.py` | `report/` |

The code goes in a `block_sim/` package: `clickhouse.py` (secrets, client, chunked and cached fetches, and the pinned run totals), `repricing.py`, `classes.py`, `block_model.py` (ported from `eip8483`), `static.py`, `equilibrium.py` and `inputs.py`. It uses Python 3.12 in the `.venv` at the repository root, with unit tests for:

- the repricing identity;
- the fixture value;
- the $k_c = 1$ reduction;
- the closed-form solutions, both elastic and the fixed-demand bound;
- the classed closed form converging to the per-transaction reference as $K$ grows;
- the static check's totals matching the class totals.
