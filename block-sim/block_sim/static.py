"""Static check on today's blocks (PLAN.md Section 5): every source block repriced exactly as it was mined,
same transactions, every transaction in its frame version. No elasticity, tips or fee caps.

Per source block b: E_b = sum e_i, S_b = sum s_i, their PQ counterparts E'_b, S'_b, the encoded transaction
bytes and the transaction count. Blocks are the source blocks with at least one replay row (N_B of them; the
anchors E0, S0 are per such block), so blocks without rows do not enter the distributions.

Block-size cap. EIP-7934 (Final; ethereum/EIPs master, eip-7934.md) makes a block invalid when
len(rlp.encode(block)) > MAX_RLP_BLOCK_SIZE, with MAX_RLP_BLOCK_SIZE = MAX_BLOCK_SIZE - SAFETY_MARGIN
= 10,485,760 - 2,097,152 = 8,388,608 bytes. The trace gives each transaction's encoded size (Xatu `size`;
`size_pq` from the repricing), not the block's RLP. The block also holds the header (about 600-700 bytes), the
withdrawals list (16 withdrawals, about 0.7 KB), the ommers list (1 byte), list prefixes, and for each typed
transaction a byte-string wrapper of 1-4 bytes. The EIP-7928 block access list travels next to the block, not in
it, so it does not count. `bytes` is the sum of transaction sizes; the check is reported both on it and on
`bytes + BLOCK_OVERHEAD_BYTES + TX_WRAPPER_BYTES x n_tx`, an upper allowance for the rest.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from block_sim.classes import TxArrays

MAX_BLOCK_SIZE = 10_485_760  # EIP-7934
SAFETY_MARGIN = 2_097_152  # EIP-7934
MAX_RLP_BLOCK_SIZE = MAX_BLOCK_SIZE - SAFETY_MARGIN  # 8,388,608 bytes
BLOCK_OVERHEAD_BYTES = 2_048  # allowance: header, withdrawals, ommers and list prefixes
TX_WRAPPER_BYTES = 4  # allowance per transaction: byte-string wrapper of a typed transaction in the body

GAS_LIMIT = 200_000_000
TARGET = GAS_LIMIT // 2
QUANTILES = (0.5, 0.9, 0.99)


def block_sums(tx: TxArrays) -> pd.DataFrame:
    """Per source block: block_number, n_tx, E, S, E_pq, S_pq (gas, int64), bytes, bytes_pq (int64).

    Rows of a block are contiguous (files are sorted by block); sums are exact (float64 sums of integers
    below 2^53, cast to int64)."""
    bn = tx.block_number
    if bn.size == 0:
        raise ValueError("no transactions")
    starts = np.concatenate([[0], np.flatnonzero(np.diff(bn)) + 1])
    if np.any(np.diff(bn[starts]) <= 0):
        raise ValueError("block numbers are not sorted")

    def red(x):
        return np.add.reduceat(np.asarray(x, dtype=np.float64), starts)

    out = pd.DataFrame(dict(block_number=bn[starts].astype(np.int64), n_tx=np.diff(np.append(starts, bn.size)).astype(np.int64)))
    for name, arr in (("E", tx.e), ("S", tx.s), ("E_pq", tx.e_pq), ("S_pq", tx.s_pq), ("bytes", tx.size), ("bytes_pq", tx.size_pq)):
        v = red(arr)
        if np.any(np.abs(v) >= 2.0**53):
            raise OverflowError(f"{name}: block sum beyond exact float64 range")
        out[name] = np.rint(v).astype(np.int64)
    return out


def _dist(x: np.ndarray) -> dict:
    q = np.quantile(x, QUANTILES)
    return dict(mean=float(np.mean(x)), median=float(q[0]), p90=float(q[1]), p99=float(q[2]), max=float(np.max(x)))


def wait_share(E: np.ndarray, S: np.ndarray, limit: float, nbytes: np.ndarray | None = None, byte_cap: float | None = None) -> np.ndarray:
    """Share of each block's work that does not fit in one block: work is included in proportion, keeping its
    mix (as the block model fills a block), so the part that fits is min(1, limit / E, limit / S) and, with a
    byte cap, also byte_cap / bytes."""
    E = np.asarray(E, dtype=np.float64)
    S = np.asarray(S, dtype=np.float64)
    def room(cap, x):  # cap / x, infinite where x = 0
        return np.divide(cap, x, out=np.full(x.shape, np.inf), where=x > 0)

    fit = np.minimum(1.0, np.minimum(room(limit, E), room(limit, S)))
    if nbytes is not None:
        fit = np.minimum(fit, room(byte_cap, np.asarray(nbytes, dtype=np.float64)))
    return 1.0 - fit


def summarise(blocks: pd.DataFrame, gas_limits=(GAS_LIMIT,)) -> pd.DataFrame:
    """Long table (regime, metric, stat, value), regime in {baseline, pq}, plus ratio rows (regime "pq/baseline").

    Metrics: distributions (mean, median, p90, p99, max) of E, S, max(E, S), bytes, bytes with the overhead
    allowance, n_tx; for each gas limit G (target G/2): share of blocks with max(E, S) above the target and
    above the limit, and the work that would wait (blocks over the limit: work-weighted share of their work
    that does not fit; also as a share of all work); share of blocks where execution binds (E >= S); bytes
    against MAX_RLP_BLOCK_SIZE (share above, without and with the allowance), and the work that would wait under
    the byte cap and the gas limit together. Work of a block is its baseline gas E + S (the same work in both
    regimes).
    """
    rows = []
    work = (blocks["E"] + blocks["S"]).to_numpy(np.float64)
    n = len(blocks)
    for regime, (Ec, Sc, Bc) in {"baseline": ("E", "S", "bytes"), "pq": ("E_pq", "S_pq", "bytes_pq")}.items():
        E = blocks[Ec].to_numpy(np.float64)
        S = blocks[Sc].to_numpy(np.float64)
        M = np.maximum(E, S)
        nb = blocks[Bc].to_numpy(np.float64)
        nb_all = nb + BLOCK_OVERHEAD_BYTES + TX_WRAPPER_BYTES * blocks["n_tx"].to_numpy(np.float64)
        for metric, x in (("E", E), ("S", S), ("max_E_S", M), ("E_plus_S", E + S), ("bytes", nb), ("bytes_with_allowance", nb_all),
                          ("n_tx", blocks["n_tx"].to_numpy(np.float64))):
            for stat, v in _dist(x).items():
                rows.append((regime, metric, stat, v))
        rows.append((regime, "binding", "share_exec_binds", float(np.mean(E >= S))))
        rows.append((regime, "binding", "share_state_binds", float(np.mean(S > E))))
        rows.append((regime, "binding", "kappa_source_blocks", float(M.mean() / E.mean())))
        for G in gas_limits:
            T = G / 2
            over = M > G
            ws = wait_share(E, S, G)
            tag = f"G{G // 1_000_000}M"
            rows += [
                (regime, f"above_target_{tag}", "share_blocks", float(np.mean(M > T))),
                (regime, f"above_target_{tag}", "share_blocks_exec", float(np.mean(E > T))),
                (regime, f"above_target_{tag}", "share_blocks_state", float(np.mean(S > T))),
                (regime, f"above_limit_{tag}", "share_blocks", float(np.mean(over))),
                (regime, f"above_limit_{tag}", "n_blocks", float(np.sum(over))),
                (regime, f"wait_{tag}", "share_of_work_in_over_limit_blocks",
                 float(np.sum(ws * work) / np.sum(work[over])) if over.any() else 0.0),
                (regime, f"wait_{tag}", "share_of_all_work", float(np.sum(ws * work) / np.sum(work))),
                (regime, f"wait_{tag}", "mean_wait_share_over_limit_blocks", float(np.mean(ws[over])) if over.any() else 0.0),
            ]
        cap = MAX_RLP_BLOCK_SIZE
        ws_b = wait_share(E, S, GAS_LIMIT, nb_all, cap)
        over_any = (M > GAS_LIMIT) | (nb_all > cap)
        rows += [
            (regime, "bytes_vs_cap", "max_rlp_block_size", float(cap)),
            (regime, "bytes_vs_cap", "share_blocks_above_cap", float(np.mean(nb > cap))),
            (regime, "bytes_vs_cap", "share_blocks_above_cap_with_allowance", float(np.mean(nb_all > cap))),
            (regime, "bytes_vs_cap", "median_share_of_cap", float(np.median(nb_all) / cap)),
            (regime, "bytes_vs_cap", "p99_share_of_cap", float(np.quantile(nb_all, 0.99) / cap)),
            (regime, "bytes_vs_cap", "max_share_of_cap", float(nb_all.max() / cap)),
            (regime, "wait_G200M_and_bytes", "share_blocks_over_either", float(np.mean(over_any))),
            (regime, "wait_G200M_and_bytes", "share_of_work_in_those_blocks",
             float(np.sum(ws_b * work) / np.sum(work[over_any])) if over_any.any() else 0.0),
            (regime, "wait_G200M_and_bytes", "share_of_all_work", float(np.sum(ws_b * work) / np.sum(work))),
        ]
    df = pd.DataFrame(rows, columns=["regime", "metric", "stat", "value"])
    b = df[df.regime == "baseline"].set_index(["metric", "stat"])["value"]
    p = df[df.regime == "pq"].set_index(["metric", "stat"])["value"]
    keep = [m for m in ("E", "S", "max_E_S", "E_plus_S", "bytes", "bytes_with_allowance")]
    ratio = (p / b).reset_index()
    ratio = ratio[ratio.metric.isin(keep)]
    ratio.insert(0, "regime", "pq/baseline")
    df = pd.concat([df, ratio[["regime", "metric", "stat", "value"]]], ignore_index=True)
    df.attrs["n_blocks"] = n
    return df


def class_total_check(blocks: pd.DataFrame, tx: TxArrays, classes) -> dict:
    """PLAN.md Section 5, last paragraph: summed over blocks, E, S, E', S' equal the class totals (x N_B).
    Exact integer comparison of the block sums with the transaction sums; class bundles (float64, divided by
    N_B) are compared to float rounding."""
    NB = tx.n_blocks
    out = {"n_blocks_in_blocks_table": int(len(blocks)), "n_blocks_tx": NB, "blocks_match_n_blocks": int(len(blocks)) == NB}
    ok = out["blocks_match_n_blocks"]
    for col, arr, cl in (("E", tx.e, classes.E_base), ("S", tx.s, classes.S_base), ("E_pq", tx.e_pq, classes.E_pq), ("S_pq", tx.s_pq, classes.S_pq)):
        blk = int(blocks[col].sum())
        txs = int(round(float(np.sum(arr, dtype=np.float64))))
        cls_tot = float(np.sum(cl)) * NB
        rel = abs(cls_tot - blk) / max(blk, 1)
        ok &= (blk == txs) and rel < 1e-12
        out[col] = dict(blocks_sum=blk, tx_sum=txs, classes_sum_x_NB=cls_tot, blocks_eq_tx_exact=blk == txs, classes_rel_err=rel)
    out["pass"] = bool(ok)
    return out
