"""Tests for block_sim.repricing (PLAN.md Section 4.3).

The expected values here are computed independently of the vectorised code: frames are built as real
byte strings and encoded with the small RLP encoder below, and gas is added up term by term from the
EIP-8141 / Amsterdam constants written out literally.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from block_sim import repricing as rp

# ---------------------------------------------------------------------------------------------------
# Independent reference implementation


def rlp(item) -> bytes:
    """Minimal RLP encoder: bytes, non-negative ints, lists."""
    if isinstance(item, int):
        item = b"" if item == 0 else item.to_bytes((item.bit_length() + 7) // 8, "big")
    if isinstance(item, (bytes, bytearray)):
        b = bytes(item)
        if len(b) == 1 and b[0] < 0x80:
            return b
        return _prefix(len(b), 0x80) + b
    payload = b"".join(rlp(x) for x in item)
    return _prefix(len(payload), 0xC0) + payload


def _prefix(n: int, off: int) -> bytes:
    if n <= 55:
        return bytes([off + n])
    ln = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([off + 55 + len(ln)]) + ln


def data_bytes(n: int, zeros: int) -> bytes:
    """n bytes with `zeros` zero bytes; nonzero bytes are 0xff (so a 1-byte string is never < 0x80)."""
    return b"\x00" * zeros + b"\xff" * (n - zeros)


def tokens(b: bytes) -> int:
    z = b.count(0)
    return z + 4 * (len(b) - z)


VERIFIER = (0x81A3).to_bytes(20, "big")
SENDER = bytes.fromhex("11" * 20)
TO = bytes.fromhex("22" * 20)
FACTORY = bytes.fromhex("4e59b44847b379578588920ca78fbf26c0b4956c")
VALUE = 10**18 + 1  # 8 bytes, the modelled value width
KEYHASH = b"\xab" * 32  # a hash with no zero byte
ZERO_MSG = b"\x00" * 32


def legacy_reference(n, z, create, self_, value, na=0, nk=0, nauth=0):
    """Amsterdam calculate_intrinsic_cost, written out."""
    recipient = 12000 if create else (0 if self_ else 3000 + (6000 if value else 0))
    init = 2 * ((n + 31) // 32) if create else 0
    al_data = 16 * (80 * na + 128 * nk)
    intrinsic = 12000 + recipient + init + 4 * (z + 4 * (n - z)) + 2900 * na + 2000 * nk + al_data + 7816 * nauth
    floor = 12000 + recipient + 64 * n + al_data
    return intrinsic, floor


def frame_reference(*, n, z, create, self_, value, x, s, verify=5000, proof_bytes=5682, proof_limit=21300,
                    precompile=False, na=0, nk=0, nauth=0, floor_rule="P1", p3=32):
    """Frame version, term by term, with real frames encoded by `rlp`."""
    intrinsic, _ = legacy_reference(n, z, create, self_, value, na, nk, nauth)
    body = x - intrinsic
    calldata = data_bytes(n, z)
    if create:
        w = (n + 31) // 32
        m = max(w, 1)
        target, data = FACTORY, b"\x00" * 32 + calldata
        access = 3000
        extra = 81 + 3 * w + (3 * m + m * m // 512) + 12000 + 6 * w + 2 * w
    else:
        target, data = (b"" if self_ else TO), calldata
        access = 100 if (self_ or precompile) else 3000
        extra = 0
    extra += 2900 * na + 2000 * nk  # dropped access list: cold surcharge in the body
    sender_exec = access + body + extra
    val = VALUE if value else 0
    proof = [3, 0, VERIFIER, [proof_limit, 0], 0, KEYHASH + ZERO_MSG + b"\xff" * proof_bytes]
    verify_f = [1, 3, b"", [verify, 0], 0, b""]
    sender_f = [2, 0, target, [sender_exec, s], val, data]
    lens = [len(rlp(f)) for f in (proof, verify_f, sender_f)]
    value_cost = 6000 if (value and not self_) else 0
    i_pq = (12000 + 3 * 475 + (32 * 16 + 32 * 4) + 16 * proof_bytes + 4 * tokens(data) + value_cost + 7816 * nauth)
    total = sum(lens)
    if floor_rule == "P1":
        f_pq = 12000 + 64 * total
    elif floor_rule == "P2":
        f_pq = 12000 + 64 * (total - proof_bytes)
    else:
        f_pq = 12000 + 64 * (total - proof_bytes) + p3 * proof_bytes
    body_branch = i_pq + proof_limit + verify + sender_exec
    return dict(intrinsic_pq=i_pq, floor_pq=f_pq, exec_gas_pq=max(body_branch, f_pq), lens=lens,
                body_branch=body_branch, sender_exec=sender_exec)


def make_rows(rows: list[dict]) -> pd.DataFrame:
    """Joined-schema rows (INTERFACES.md Section 1) from compact dicts."""
    recs = []
    for i, r in enumerate(rows):
        n, z = r["n"], r["z"]
        create, self_, value = r.get("create", False), r.get("self", False), r.get("value", False)
        na, nk, nauth = r.get("na", 0), r.get("nk", 0), r.get("nauth", 0)
        intrinsic, floor = legacy_reference(n, z, create, self_, value, na, nk, nauth)
        x = r["x"]
        to = "" if create else ("0x" + SENDER.hex() if self_ else r.get("to", "0x" + TO.hex()))
        recs.append(dict(
            block_number=25_300_000 + i // 3, tx_index=i, tx_type=r.get("tx_type", 2), replay_outcome="simulatable",
            total_gas=x + r.get("s", 0), state_gas=r.get("s", 0), exec_raw=x, floor_gas=floor,
            intrinsic_gas=r.get("intrinsic", intrinsic), exec_gas=max(x, floor), max_fee_per_gas=2e9,
            max_priority_fee_per_gas=1e8, is_create=create, is_self=self_, value_pos=value,
            n_input_bytes=n, n_input_zero_bytes=z, selector="", to_address=to, n_al_addresses=na, n_al_keys=nk,
            n_auth=nauth, n_blobs=r.get("blobs", 0), size=200 + n,
        ))
    df = pd.DataFrame(recs)
    df["intrinsic_gas"] = df["intrinsic_gas"].astype("Int64")
    for c in ("replay_outcome", "selector", "to_address"):
        df[c] = df[c].astype("category")
    return df


# Five hand-checked shapes (PLAN.md Section 4.3).
SHAPES = {
    "transfer": dict(n=0, z=0, value=True, x=21000, s=0),
    "erc20_transfer": dict(n=68, z=36, x=45_000, s=0),
    "swap": dict(n=260, z=150, value=True, x=150_000, s=97_920),
    "creation": dict(n=5000, z=1500, create=True, x=1_200_000, s=3_000_000),
    "large_calldata": dict(n=120_000, z=20_000, x=2_000_000, s=0),
}


# ---------------------------------------------------------------------------------------------------


def test_fixture_minimal_leansphincs():
    """Overview's minimal leanSPHINCS transaction: 5,781 + 11 + 31 = 5,823 bytes, 384,672 gas."""
    proof = [3, 0, VERIFIER, [21300, 0], 0, KEYHASH + ZERO_MSG + b"\xff" * 5682]
    verify = [1, 3, b"", [10000, 0], 0, b""]
    sender = [2, 0, TO, [5000, 0], 0, b""]
    lens = [len(rlp(f)) for f in (proof, verify, sender)]
    assert lens == [5781, 11, 31]
    assert 12000 + 64 * sum(lens) == 384_672
    # The same through the vectorised encoder and floor.
    p = rp.FrameParams()
    vec = [rp.proof_frame_len(p), int(rp.frame_rlp_len(0, 10000, 0, 0, 0, 3, 1)),
           int(rp.frame_rlp_len(20, 5000, 0, 0, 0, 0, 2))]
    assert vec == [5781, 11, 31]
    assert rp.floor_from_bytes(sum(vec), p) == 384_672
    # Intrinsic gas with an all-nonzero key hash: 104,977 (overview).
    assert rp.fixed_intrinsic(p) == 104_977
    assert rp.fixed_intrinsic(p) + 21300 + 10000 + 5000 == 141_277


@pytest.mark.parametrize("name", list(SHAPES))
def test_hand_checked_shapes(name):
    r = SHAPES[name]
    df = make_rows([r])
    comp = rp.components(df)
    got = rp.frame_gas(comp, rp.FrameParams()).iloc[0]
    ref = frame_reference(n=r["n"], z=r["z"], create=r.get("create", False), self_=r.get("self", False),
                          value=r.get("value", False), x=r["x"], s=r.get("s", 0))
    assert int(comp["sender_exec"].iloc[0]) == ref["sender_exec"]
    assert int(comp["sender_frame_len"].iloc[0]) == ref["lens"][2]
    assert int(got["intrinsic_pq"]) == ref["intrinsic_pq"]
    assert int(got["floor_pq"]) == ref["floor_pq"]
    assert int(got["exec_gas_pq"]) == ref["exec_gas_pq"]
    assert int(got["state_gas_pq"]) == r.get("s", 0)
    assert bool(got["floor_binds_pq"]) == (ref["floor_pq"] > ref["body_branch"])


def test_transfer_numbers_written_out():
    """The plain transfer, every term by hand."""
    # Legacy: 12,000 + 3,000 + 6,000 = 21,000 (intrinsic = floor = exec), body 0.
    # Frame intrinsic: 12,000 + 1,425 + 640 + 90,912 + 6,000 = 110,977; frames 21,300 + 5,000 + 3,000.
    # SENDER frame: 1 + 1 + 21 + [0x82 0bb8, 0x80] (5) + 9 + 1 = 38 -> 39 bytes. VERIFY 11, PROOF 5,781.
    # Floor 12,000 + 64 * 5,831 = 385,184 > 140,277.
    got = rp.frame_gas(rp.components(make_rows([SHAPES["transfer"]]))).iloc[0]
    assert got["intrinsic_pq"] == 110_977
    assert got["floor_pq"] == 385_184
    assert got["exec_gas_pq"] == 385_184
    assert got["floor_binds_pq"]


def test_creation_extra_matches_plan_formula():
    """Creation extra over legacy: 3,081 + 12w + floor(w^2/512) (+ 32-byte salt data costs)."""
    n = 5000
    w = (n + 31) // 32
    comp = rp.components(make_rows([SHAPES["creation"]]))
    legacy_i, _ = legacy_reference(n, 1500, True, False, False)
    x = 1_200_000
    body = x - legacy_i
    # sender_exec - body - 3,000 (factory access) is the CREATE2 path; minus the 12,000 + 2w moved out of I_i
    extra = int(comp["sender_exec"].iloc[0]) - body - (12000 + 2 * w)
    assert extra == 3081 + 12 * w + (w * w) // 512


def test_self_transfer_and_precompile_targets():
    rows = [dict(n=0, z=0, self=True, value=True, x=12_000), dict(n=4, z=0, x=15_064 + 500, to="0x" + "00" * 19 + "01")]
    comp = rp.components(make_rows(rows))
    assert list(comp["target_access"]) == [100, 100]
    assert list(comp["value_cost_pq"]) == [0, 0]
    got = rp.frame_gas(comp)
    ref0 = frame_reference(n=0, z=0, create=False, self_=True, value=True, x=12_000, s=0)
    ref1 = frame_reference(n=4, z=0, create=False, self_=False, value=False, x=15_564, s=0, precompile=True)
    assert got["exec_gas_pq"].tolist() == [ref0["exec_gas_pq"], ref1["exec_gas_pq"]]
    assert got["floor_pq"].tolist() == [ref0["floor_pq"], ref1["floor_pq"]]


def test_access_list_and_authorizations():
    rows = [dict(n=100, z=40, x=90_000, na=2, nk=5, tx_type=2), dict(n=200, z=100, x=120_000, nauth=2, tx_type=4)]
    got = rp.frame_gas(rp.components(make_rows(rows)))
    for i, r in enumerate(rows):
        ref = frame_reference(n=r["n"], z=r["z"], create=False, self_=False, value=False, x=r["x"], s=0,
                              na=r.get("na", 0), nk=r.get("nk", 0), nauth=r.get("nauth", 0))
        assert got["intrinsic_pq"].iloc[i] == ref["intrinsic_pq"]
        assert got["exec_gas_pq"].iloc[i] == ref["exec_gas_pq"]


def _random_rows(n_rows: int, seed: int = 0) -> list[dict]:
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(n_rows):
        kind = rng.choice(["call", "create", "self"], p=[0.85, 0.05, 0.10])
        n = int(rng.choice([0, 4, 68, 132, 260, 1000, 5000, 40000]))
        if kind == "create":
            n = max(n, 50)
        z = int(rng.integers(0, n + 1))
        t = int(rng.choice([0, 1, 2, 3, 4]))
        na = int(rng.integers(0, 3)) if t in (1, 2) and rng.random() < 0.3 else 0
        nk = int(rng.integers(0, 6)) if na else 0
        nauth = int(rng.integers(1, 3)) if t == 4 else 0
        r = dict(n=n, z=z, create=kind == "create", self=kind == "self", value=bool(rng.random() < 0.4),
                 na=na, nk=nk, nauth=nauth, tx_type=t, s=int(rng.choice([0, 97_920, 183_600, 2_000_000])),
                 blobs=int(rng.integers(1, 7)) if t == 3 else 0)
        i, _ = legacy_reference(n, z, r["create"], r["self"], r["value"], na, nk, nauth)
        r["x"] = i + int(rng.integers(0, 3_000_000))
        rows.append(r)
    return rows


def test_identity_on_synthetic_rows():
    """Legacy rules reproduce intrinsic, floor and exec gas for every row; nulls fall back to the rule."""
    rows = _random_rows(2000)
    df = make_rows(rows)
    df.loc[df.index[::97], "intrinsic_gas"] = pd.NA
    comp = rp.components(df)
    lg = rp.legacy_gas(comp)
    ok = df["intrinsic_gas"].notna()
    assert (lg["intrinsic_legacy"][ok] == df["intrinsic_gas"][ok].astype(np.int64)).all()
    assert (lg["floor_legacy"] == df["floor_gas"]).all()
    assert (lg["exec_raw_legacy"] == df["exec_raw"]).all()
    assert (lg["exec_gas_legacy"] == df["exec_gas"]).all()
    assert comp["intrinsic_null"].sum() == len(df.index[::97])


def test_vectorised_matches_reference_on_random_rows():
    rows = _random_rows(400, seed=1)
    got = rp.frame_gas(rp.components(make_rows(rows)))
    for i, r in enumerate(rows):
        ref = frame_reference(n=r["n"], z=r["z"], create=r["create"], self_=r["self"], value=r["value"], x=r["x"],
                              s=r["s"], na=r["na"], nk=r["nk"], nauth=r["nauth"])
        assert got["exec_gas_pq"].iloc[i] == ref["exec_gas_pq"], (i, r)
        assert got["floor_pq"].iloc[i] == ref["floor_pq"], (i, r)
        assert got["intrinsic_pq"].iloc[i] == ref["intrinsic_pq"], (i, r)


@pytest.mark.parametrize("rule", ["P1", "P2", "P3"])
def test_floor_rules_match_reference(rule):
    rows = _random_rows(100, seed=2)
    got = rp.frame_gas(rp.components(make_rows(rows)), rp.FrameParams(floor_rule=rule))
    for i, r in enumerate(rows):
        ref = frame_reference(n=r["n"], z=r["z"], create=r["create"], self_=r["self"], value=r["value"], x=r["x"],
                              s=r["s"], na=r["na"], nk=r["nk"], nauth=r["nauth"], floor_rule=rule)
        assert got["floor_pq"].iloc[i] == ref["floor_pq"]


def test_sweeps_are_monotone():
    comp = rp.components(make_rows(_random_rows(3000, seed=3)))
    # More proof bytes never lowers gas, under every floor rule.
    for rule in ("P1", "P2", "P3"):
        prev = None
        for pb in range(2000, 8001, 250):
            e = rp.frame_gas(comp, rp.FrameParams(proof_bytes=pb, floor_rule=rule))["exec_gas_pq"].to_numpy()
            if prev is not None:
                assert (e >= prev).all(), (rule, pb)
            prev = e
    # A higher floor price for proof bytes never lowers gas: P2 (0) <= P3 (8..64) <= P1 (64).
    e_p2 = rp.frame_gas(comp, rp.FrameParams(floor_rule="P2"))["exec_gas_pq"].to_numpy()
    prev = e_p2
    for per in (8, 16, 32, 48, 64):
        e = rp.frame_gas(comp, rp.FrameParams(floor_rule="P3", p3_floor_per_byte=per))["exec_gas_pq"].to_numpy()
        assert (e >= prev).all()
        prev = e
    e_p1 = rp.frame_gas(comp, rp.FrameParams(floor_rule="P1"))["exec_gas_pq"].to_numpy()
    assert (e_p1 == prev).all()  # P3 at 64 gas/byte is P1
    # More VERIFY gas never lowers gas.
    prev = None
    for v in (2000, 5000, 10000, 50000):
        e = rp.frame_gas(comp, rp.FrameParams(verify_gas=v))["exec_gas_pq"].to_numpy()
        if prev is not None:
            assert (e >= prev).all()
        prev = e


def test_size_matches_real_encoding():
    """size_pq equals the length of the real encoded frame transaction (no auths)."""
    rows = [SHAPES["transfer"], SHAPES["swap"], SHAPES["creation"], dict(n=10, z=2, x=40_000, tx_type=3, blobs=3)]
    df = make_rows(rows)
    comp = rp.components(df)
    got = rp.frame_gas(comp)
    for i, r in enumerate(rows):
        ref = frame_reference(n=r["n"], z=r["z"], create=r.get("create", False), self_=False,
                              value=r.get("value", False), x=r["x"], s=r.get("s", 0))
        calldata = data_bytes(r["n"], r["z"])
        data = b"\x00" * 32 + calldata if r.get("create") else calldata
        target = FACTORY if r.get("create") else TO
        frames = [[3, 0, VERIFIER, [21300, 0], 0, KEYHASH + ZERO_MSG + b"\xff" * 5682],
                  [1, 3, b"", [5000, 0], 0, b""],
                  [2, 0, target, [ref["sender_exec"], r.get("s", 0)], VALUE if r.get("value") else 0, data]]
        max_gas = ref["exec_gas_pq"] + r.get("s", 0)
        tx = [1, [], 1000, SENDER, frames, [int(2e9) * max_gas, int(1e8)], [b"\x01" * 32] * r.get("blobs", 0)]
        assert got["size_pq"].iloc[i] == 1 + len(rlp(tx)), i


def test_params_validation():
    with pytest.raises(ValueError):
        rp.FrameParams(floor_rule="P4")


def test_invalid_under_amsterdam_stays_out():
    """A floor above 16,777,216 makes the legacy tx invalid: the replay records zero gas (as on mainnet data)."""
    df = make_rows([dict(n=325_904, z=1, x=0), SHAPES["transfer"]])
    df.loc[0, ["floor_gas", "exec_gas", "total_gas"]] = 0
    comp = rp.components(df)
    assert comp["legacy_invalid"].tolist() == [True, False]
    lg = rp.legacy_gas(comp)
    assert lg["exec_gas_legacy"].tolist() == df["exec_gas"].tolist()
    assert lg["floor_legacy"].tolist() == df["floor_gas"].tolist()
    got = rp.frame_gas(comp)
    assert got["exec_gas_pq"].iloc[0] == 0 and got["state_gas_pq"].iloc[0] == 0
    assert got["over_tx_cap"].tolist() == [True, False]
