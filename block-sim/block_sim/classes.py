"""Per-transaction arrays and demand classes (PLAN.md Section 6; INTERFACES.md Section 5).

`load_tx(params)` reads every `data/reprice/components_*.parquet` (Step 1c), reprices each chunk with
`repricing.frame_gas(comp, params)` and returns one `TxArrays` of numpy arrays over all transactions read.
`build_classes(tx, K, rule)` splits the transactions into K classes by their cost ratio

    k_i = (e'_i + s'_i) / (e_i + s_i)        (k_i = 1 where e_i + s_i = 0)

with cut points from `cut_points` (work-weighted quantiles of k_i, work = e_i + s_i, or equal spacing in log k_i),
and returns a `block_model.DemandClasses` with bundles in trace units per source block.

Dtypes (memory at 44M rows in brackets):
- `block_number` int32 [176 MB]: block numbers are below 2^31.
- `e`, `s`, `e_pq`, `s_pq` float64 [4 x 352 MB]. float32 is not exact here: state gas reaches 1.07e8 (EIP-8037
  creations) and e' exceeds 2^24 for over-cap rows, and float32 is exact only for integers up to 2^24. In float64
  every value is an exact integer and every sum over the trace (below 1e13 < 2^53) is exact to the gas, so the
  class and block sums reproduce the anchors E0, S0 exactly.
- `k` float32 [176 MB]: a ratio; seven significant digits are ample for cut points and the closed form. It is
  computed in float64 from the exact gas, then stored as float32. Class ratios k_c are computed from the gas
  sums, not from this array.
- `fee_cap_wei` float64 [352 MB]: max_fee_per_gas in wei (values up to ~1e13 wei).
- `size`, `size_pq` int32 [2 x 176 MB]; `group`, `shape` int8; `over_tx_cap` bool.
Total about 2.6 GB at 44M rows. The parameter-free part (everything but e_pq, s_pq, k, size_pq, over_tx_cap) is
cached in memory for the last chunk set read, so a sweep over FrameParams rereads only the columns that
`frame_gas` needs.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from block_sim.block_model import DemandClasses
from block_sim.repricing import FrameParams, frame_gas

ROOT = Path(__file__).resolve().parents[1]  # block-sim/
REPRICE_DIR = ROOT / "data" / "reprice"
JOINED_DIR = ROOT / "data" / "joined"
FULL_BLOCKS = 151_144
FULL_ROWS = 44_013_261
FULL_CHUNKS = 31

# Reporting groups (fixed; by k_i at the spec FrameParams()).
GROUP_NAMES = ("floor_bound_small", "mid_sized", "heavy")  # codes 0, 1, 2
GROUP_FLOOR_BOUND, GROUP_MID, GROUP_HEAVY = 0, 1, 2
GROUP_K_HEAVY_MAX = 2.0  # heavy: k < 2
GROUP_K_MID_MAX = 8.0  # mid-sized: 2 <= k < 8; floor-bound small: k >= 8

# Shapes for the cost-per-transaction outputs.
SHAPE_NAMES = ("other", "plain_transfer", "erc20_transfer", "swap")  # codes 0..3
SEL_ERC20_TRANSFER = "0xa9059cbb"
SEL_UR_EXECUTE = "0x3593564c"  # Uniswap Universal Router execute(bytes,bytes[],uint256)

CUT_RULES = ("work_quantile", "log_equal")
_RULE_ALIASES = {"log_k_equal": "log_equal"}  # the name used in inputs/scenarios.json

# Columns read from the components files.
_BASE_COLS = ["block_number", "exec_gas", "state_gas", "max_fee_per_gas", "size", "is_create", "value_pos", "n_input_bytes"]
_FG_COLS = ["sender_exec", "intrinsic_np", "sender_frame_len", "size_np", "state_gas", "max_fee_per_gas",
            "max_priority_fee_per_gas", "legacy_invalid"]


@dataclass(frozen=True)
class TxArrays:
    """Per-transaction arrays over the chunks read, in file order (block_number, tx_index). See module docstring
    for dtypes. `n_blocks` is N_B: the number of source blocks with rows (151,144 for the full set)."""

    block_number: np.ndarray
    e: np.ndarray
    s: np.ndarray
    e_pq: np.ndarray
    s_pq: np.ndarray
    k: np.ndarray
    fee_cap_wei: np.ndarray
    size: np.ndarray
    size_pq: np.ndarray
    group: np.ndarray
    shape: np.ndarray
    n_blocks: int
    chunks: tuple
    params: FrameParams = FrameParams()
    over_tx_cap: np.ndarray | None = field(default=None, repr=False)

    @property
    def n_tx(self) -> int:
        return int(self.e.size)

    @property
    def work(self) -> np.ndarray:
        """Baseline gas e + s (float64): the weight of a transaction in today's work."""
        return self.e + self.s

    @property
    def complete(self) -> bool:
        return self.n_tx == FULL_ROWS and self.n_blocks == FULL_BLOCKS

    def coverage(self) -> dict:
        """What the arrays cover, for the provenance of every output."""
        names = [Path(c).stem.removeprefix("components_") for c in self.chunks]
        return dict(chunks=names, n_chunks=len(names), n_chunks_full=FULL_CHUNKS, n_tx=self.n_tx, n_tx_full=FULL_ROWS,
                    n_blocks=self.n_blocks, n_blocks_full=FULL_BLOCKS,
                    block_range=[int(self.block_number.min()), int(self.block_number.max())] if self.n_tx else None,
                    complete=self.complete)


# ------------------------------------------------------------------------------------------------ loading

_BASE_CACHE: dict = {}


def component_files(reprice_dir: Path = REPRICE_DIR) -> list[Path]:
    files = sorted(Path(reprice_dir).glob("components_*.parquet"))
    if not files:
        raise FileNotFoundError(f"no components_*.parquet in {reprice_dir}: run scripts/s1c_reprice.py first")
    return files


def clear_cache() -> None:
    _BASE_CACHE.clear()


def _shape_codes(sel: pd.Series, is_create: np.ndarray, n_input: np.ndarray, value_pos: np.ndarray) -> np.ndarray:
    if isinstance(sel.dtype, pd.CategoricalDtype):
        cats = sel.cat.categories.astype(str)
        codes = sel.cat.codes.to_numpy()
        erc20 = np.zeros(len(sel), bool)
        swap = np.zeros(len(sel), bool)
        for name, arr in ((SEL_ERC20_TRANSFER, erc20), (SEL_UR_EXECUTE, swap)):
            hit = np.flatnonzero(cats == name)
            if hit.size:
                arr[:] = codes == hit[0]
    else:
        s = sel.astype(str).to_numpy()
        erc20, swap = s == SEL_ERC20_TRANSFER, s == SEL_UR_EXECUTE
    out = np.zeros(len(sel), np.int8)
    out[~is_create & (n_input == 0) & value_pos] = 1
    out[~is_create & erc20] = 2
    out[~is_create & swap] = 3
    return out


def _group_codes(k_spec: np.ndarray) -> np.ndarray:
    g = np.full(k_spec.shape, GROUP_MID, np.int8)
    g[k_spec < GROUP_K_HEAVY_MAX] = GROUP_HEAVY
    g[k_spec >= GROUP_K_MID_MAX] = GROUP_FLOOR_BOUND
    return g


def _ratio(e, s, e_pq, s_pq) -> np.ndarray:
    base = e + s
    pqg = e_pq + s_pq
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(base > 0, pqg / np.where(base > 0, base, 1.0), 1.0)


def _load_base(files: list[Path], joined_dir: Path) -> dict:
    """Parameter-free arrays (and the spec reporting groups), cached for the last chunk set."""
    key = tuple((str(f), f.stat().st_mtime_ns) for f in files)
    if _BASE_CACHE.get("key") == key:
        return _BASE_CACHE["base"]
    _BASE_CACHE.clear()
    counts = [pq.ParquetFile(f).metadata.num_rows for f in files]
    n = int(sum(counts))
    base = dict(block_number=np.empty(n, np.int32), e=np.empty(n, np.float64), s=np.empty(n, np.float64),
                fee_cap_wei=np.empty(n, np.float64), size=np.empty(n, np.int32), shape=np.empty(n, np.int8),
                group=np.empty(n, np.int8))
    spec = FrameParams()
    i = 0
    for f, c in zip(files, counts):
        comp = pd.read_parquet(f, columns=sorted(set(_BASE_COLS) | set(_FG_COLS)))
        jf = Path(joined_dir) / f.name.replace("components_", "joined_")
        if not jf.exists():
            raise FileNotFoundError(f"{jf} missing: the shapes need the joined chunk's selector column")
        j = pd.read_parquet(jf, columns=["block_number", "selector"])
        if len(j) != c or not np.array_equal(j["block_number"].to_numpy(), comp["block_number"].to_numpy()):
            raise ValueError(f"{jf.name} and {f.name} are not row-aligned")
        sl = slice(i, i + c)
        bn = comp["block_number"].to_numpy(np.int64)
        base["block_number"][sl] = bn
        e = comp["exec_gas"].to_numpy(np.float64)
        s = comp["state_gas"].to_numpy(np.float64)
        base["e"][sl], base["s"][sl] = e, s
        base["fee_cap_wei"][sl] = comp["max_fee_per_gas"].to_numpy(np.float64)
        base["size"][sl] = comp["size"].to_numpy(np.int32)
        base["shape"][sl] = _shape_codes(j["selector"], comp["is_create"].to_numpy(bool), comp["n_input_bytes"].to_numpy(),
                                         comp["value_pos"].to_numpy(bool))
        g = frame_gas(comp, spec)
        k_spec = _ratio(e, s, g["exec_gas_pq"].to_numpy(np.float64), g["state_gas_pq"].to_numpy(np.float64))
        base["group"][sl] = _group_codes(k_spec)
        i += c
    bnb = base["block_number"]
    if np.any(np.diff(bnb) < 0):
        raise ValueError("components files are not in block order")
    base["n_blocks"] = int(np.count_nonzero(np.diff(bnb)) + 1) if n else 0
    _BASE_CACHE.update(key=key, base=base)
    return base


def load_tx(params: FrameParams = FrameParams(), *, reprice_dir: Path = REPRICE_DIR, joined_dir: Path = JOINED_DIR,
            files: list[Path] | None = None) -> TxArrays:
    """Read every components chunk, reprice it under `params`, and return the per-transaction arrays.

    Reporting groups always use k_i at the spec FrameParams(), whatever `params` is. The arrays of the
    parameter-free part are shared between calls (cached), so do not modify them in place.
    """
    files = component_files(reprice_dir) if files is None else [Path(f) for f in files]
    base = _load_base(files, joined_dir)
    n = base["e"].size
    e_pq = np.empty(n, np.float64)
    s_pq = np.empty(n, np.float64)
    size_pq = np.empty(n, np.int32)
    over = np.empty(n, bool)
    i = 0
    for f in files:
        comp = pd.read_parquet(f, columns=_FG_COLS)
        c = len(comp)
        g = frame_gas(comp, params)
        sl = slice(i, i + c)
        e_pq[sl] = g["exec_gas_pq"].to_numpy(np.float64)
        s_pq[sl] = g["state_gas_pq"].to_numpy(np.float64)
        size_pq[sl] = g["size_pq"].to_numpy(np.int32)
        over[sl] = g["over_tx_cap"].to_numpy(bool)
        i += c
    if i != n:
        raise ValueError("components files changed between reads")
    k = np.empty(n, np.float32)
    CH = 1 << 22
    for a in range(0, n, CH):
        b = slice(a, a + CH)
        k[b] = _ratio(base["e"][b], base["s"][b], e_pq[b], s_pq[b])
    return TxArrays(block_number=base["block_number"], e=base["e"], s=base["s"], e_pq=e_pq, s_pq=s_pq, k=k,
                    fee_cap_wei=base["fee_cap_wei"], size=base["size"], size_pq=size_pq, group=base["group"],
                    shape=base["shape"], n_blocks=base["n_blocks"], chunks=tuple(str(f) for f in files), params=params,
                    over_tx_cap=over)


# ------------------------------------------------------------------------------------------------ cut points

N_QBINS = 1 << 16


def _weighted_quantiles(x: np.ndarray, w: np.ndarray, qs) -> np.ndarray:
    """Exact work-weighted quantiles: for each q, the smallest x_i with W(x <= x_i) >= q W_total (items with
    w > 0 only). Bins x on log x, then sorts only the items of the crossing bin."""
    qs = np.atleast_1d(np.asarray(qs, dtype=np.float64))
    pos = w > 0
    xp = x[pos].astype(np.float64)
    wp = w[pos].astype(np.float64)
    if xp.size == 0:
        raise ValueError("no item with positive work")
    lx = np.log(xp)
    lo, hi = float(lx.min()), float(lx.max())
    if hi - lo < 1e-15:
        return np.full(qs.shape, float(xp[0]))
    idx = np.minimum(((lx - lo) * (N_QBINS / (hi - lo))).astype(np.int64), N_QBINS - 1)
    del lx
    cw = np.cumsum(np.bincount(idx, weights=wp, minlength=N_QBINS))
    tot = cw[-1]
    out = np.empty(qs.shape)
    for j, q in enumerate(qs):
        t = q * tot
        b = int(min(np.searchsorted(cw, t, side="left"), N_QBINS - 1))
        before = cw[b - 1] if b > 0 else 0.0
        sel = np.flatnonzero(idx == b)
        o = np.argsort(xp[sel], kind="stable")
        c = before + np.cumsum(wp[sel][o])
        p = int(min(np.searchsorted(c, t, side="left"), o.size - 1))
        out[j] = xp[sel][o][p]
    return out


def cut_points(k, work, K: int, rule: str = "work_quantile") -> np.ndarray:
    """K - 1 strictly increasing cut points on k. Class c (0-based) is cuts[c-1] <= k < cuts[c].

    rule "work_quantile": the work-weighted quantiles at c / K (work = e + s; items with zero work ignored),
    each the k value of an actual transaction. Where a heavy tie (e.g. every plain transfer has the same k)
    makes a quantile repeat or fall on the smallest k, the cut moves up to the next distinct k value, so that
    every class holds work. rule "log_equal" (alias "log_k_equal"): equal spacing in log k between the
    work-weighted 0.1% and 99.9% points (K equal intervals; the outer classes also take the tails).
    Raises if fewer than K distinct k values carry work.
    """
    rule = _RULE_ALIASES.get(rule, rule)
    if rule not in CUT_RULES:
        raise ValueError(f"rule must be one of {CUT_RULES}, not {rule!r}")
    if K < 1:
        raise ValueError("K must be at least 1")
    if K == 1:
        return np.empty(0)
    k = np.asarray(k)
    work = np.asarray(work)
    if rule == "log_equal":
        lo, hi = _weighted_quantiles(k, work, [0.001, 0.999])
        if not hi > lo:
            raise ValueError("the 0.1% and 99.9% points coincide: cannot space cut points in log k")
        cuts = np.exp(np.log(lo) + (np.log(hi) - np.log(lo)) * np.arange(1, K) / K)
        return cuts
    cuts = _weighted_quantiles(k, work, np.arange(1, K) / K)
    pos = work > 0
    kmin = float(np.min(k[pos]))
    prev = kmin
    for j in range(cuts.size):
        if not cuts[j] > prev:
            above = k[pos & (k > prev)]
            if above.size == 0:
                raise ValueError(f"fewer than {K} distinct k values carry work")
            cuts[j] = float(above.min())
        prev = cuts[j]
    return cuts


def class_index(k, cuts) -> np.ndarray:
    """Class of each item (int16, 0-based): the number of cut points at or below k."""
    return np.searchsorted(np.asarray(cuts, dtype=np.float64), np.asarray(k, dtype=np.float64), side="right").astype(np.int16)


# ------------------------------------------------------------------------------------------------ classes

def class_table(tx: TxArrays, cuts) -> pd.DataFrame:
    """Per class sums over the transactions read, per source block (trace units; / tx.n_blocks).

    Columns: class (0-based), k_lo, k_hi (observed min and max k_i in the class), k_c (work-weighted, from the gas
    sums: (E_pq + S_pq) / (E_base + S_base)), E_base, S_base, E_pq, S_pq, work_share, n_tx, tx_per_block,
    bytes_per_block, bytes_per_block_pq, over_tx_cap, and for each reporting group g the share of the class's
    work in g (`work_share_<g>`) and the class's work in g as a share of all work (`work_<g>`).
    """
    cuts = np.asarray(cuts, dtype=np.float64)
    K = cuts.size + 1
    ci = class_index(tx.k, cuts)
    NB = tx.n_blocks

    def bc(wts=None):
        return np.bincount(ci, weights=wts, minlength=K).astype(np.float64)

    E, S, Ep, Sp = bc(tx.e), bc(tx.s), bc(tx.e_pq), bc(tx.s_pq)
    n = bc()
    work = E + S
    tbl = pd.DataFrame(dict(cls=np.arange(K), E_base=E / NB, S_base=S / NB, E_pq=Ep / NB, S_pq=Sp / NB))
    with np.errstate(invalid="ignore", divide="ignore"):
        tbl["k_c"] = (Ep + Sp) / work
    tbl["work_share"] = work / work.sum()
    tbl["n_tx"] = n.astype(np.int64)
    tbl["tx_per_block"] = n / NB
    tbl["bytes_per_block"] = bc(tx.size) / NB
    tbl["bytes_per_block_pq"] = bc(tx.size_pq) / NB
    if tx.over_tx_cap is not None:
        tbl["over_tx_cap"] = bc(tx.over_tx_cap.astype(np.float64)).astype(np.int64)
    kf = tx.k
    lo = np.full(K, np.nan)
    hi = np.full(K, np.nan)
    order_min = pd.Series(kf).groupby(ci).agg(["min", "max"])
    lo[order_min.index.to_numpy()] = order_min["min"].to_numpy()
    hi[order_min.index.to_numpy()] = order_min["max"].to_numpy()
    tbl["k_lo"], tbl["k_hi"] = lo, hi
    gw = np.bincount(ci.astype(np.int64) * 3 + tx.group, weights=tx.e + tx.s, minlength=3 * K).reshape(K, 3)
    for g, name in enumerate(GROUP_NAMES):
        with np.errstate(invalid="ignore", divide="ignore"):
            tbl[f"work_share_{name}"] = gw[:, g] / work
        tbl[f"work_{name}"] = gw[:, g] / work.sum()
    tbl = tbl.rename(columns={"cls": "class"})
    return tbl


def _class_names(cuts, kmin: float, kmax: float) -> tuple:
    """Names like "c1[1.00,1.87)", with 2 decimals, or more (up to 6) where 2 would make two edges look equal."""
    edges = [kmin, *np.asarray(cuts, dtype=np.float64), kmax]
    K = len(edges) - 1
    for d in range(2, 7):
        txt = [f"{x:.{d}f}" for x in edges]
        if len(set(txt[1:-1])) == len(txt) - 2 and all(a != b for a, b in zip(txt, txt[1:])):
            break
    return tuple(f"c{c + 1}[{txt[c]},{txt[c + 1]}{']' if c == K - 1 else ')'}" for c in range(K))


def build_classes(tx: TxArrays, K: int, rule: str = "work_quantile") -> DemandClasses:
    """K demand classes from the transactions: bundles in trace units per source block (sums / tx.n_blocks),
    k the class's work-weighted ratio (E_pq + S_pq) / (E_base + S_base), w the class's share of baseline gas
    (today's work), names like "c1[1.00,1.87)". Summed over classes, E_base and S_base equal sum(e) / N_B and
    sum(s) / N_B exactly (float64 sums of integers). The cut points and rule are attached as `.cuts`, `.rule`
    (and the class table as `.table`) for `class_fee_caps` and reporting. Raises if a class is empty.
    """
    rule = _RULE_ALIASES.get(rule, rule)
    cuts = cut_points(tx.k, tx.work, K, rule)
    tbl = class_table(tx, cuts)
    if np.any(tbl["n_tx"].to_numpy() == 0) or np.any(tbl["work_share"].to_numpy() <= 0):
        raise ValueError(f"K = {K}, rule {rule}: a class holds no work (cut points {cuts})")
    pos = tx.work > 0
    names = _class_names(cuts, float(tx.k[pos].min()), float(tx.k[pos].max()))
    dc = DemandClasses(names, tbl["E_base"].to_numpy(), tbl["S_base"].to_numpy(), tbl["E_pq"].to_numpy(), tbl["S_pq"].to_numpy(),
                       tbl["k_c"].to_numpy(), w=tbl["work_share"].to_numpy())
    object.__setattr__(dc, "cuts", cuts)
    object.__setattr__(dc, "rule", rule)
    object.__setattr__(dc, "table", tbl.assign(name=list(names)))
    return dc


def class_fee_caps(tx: TxArrays, classes_cuts, n_groups: int = 20) -> list[list[tuple[float, float]]]:
    """Absolute fee-cap groups per class for the block model's fixed-demand mode (PLAN.md 7.6).

    `classes_cuts`: the cut points (np.ndarray, e.g. `build_classes(...).cuts`) or a DemandClasses carrying
    `.cuts`. For class c, group j's cap is the work-weighted quantile of fee_cap_wei at (j + 0.5) / n_groups
    (the midpoint of the j-th work quantile band) and its weight is 1 / n_groups; weights sum to 1 per class.
    """
    cuts = getattr(classes_cuts, "cuts", classes_cuts)
    cuts = np.asarray(cuts, dtype=np.float64)
    K = cuts.size + 1
    ci = class_index(tx.k, cuts)
    work = tx.work
    qs = (np.arange(n_groups) + 0.5) / n_groups
    out = []
    for c in range(K):
        sel = ci == c
        caps = _weighted_quantiles(tx.fee_cap_wei[sel], work[sel], qs)
        out.append([(float(cap), 1.0 / n_groups) for cap in caps])
    return out


def timed_load(params: FrameParams = FrameParams(), **kw) -> tuple[TxArrays, float]:
    """load_tx with its wall time in seconds (cold cache: clears the cache first)."""
    clear_cache()
    t = time.perf_counter()
    tx = load_tx(params, **kw)
    return tx, time.perf_counter() - t
