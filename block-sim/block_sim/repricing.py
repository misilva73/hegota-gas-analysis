"""Reprice each replay transaction as a leanSPHINCS frame transaction (PLAN.md Section 4.2).

The frame version of transaction i has three frames, in this order:

- PROOF:  mode 3, flags 0, target LEANSPHINCS_VERIFIER (20 bytes), limits [proof_limit, 0], value 0,
          data = key hash (32) || zero msg (32) || proof (proof_bytes). Charged its full limit.
- VERIFY: mode 1, flags APPROVE_EXECUTION_AND_PAYMENT (3), target null (the sender), limits [verify_gas, 0],
          value 0, empty data. Uses verify_gas, which includes its warm entry to the sender.
- SENDER: mode 2, flags 0, target = the original `to` (null for a self-transfer, the EIP-7997 factory for
          a creation), limits [its execution, s_i], value, data = calldata (salt || init code for a creation).
          Its execution is the target access (100 warm or 3,000 cold) plus the unchanged body b_i = x_i - I_i,
          plus, for a creation, the factory's work, and for a dropped access list, the cold surcharges.

    I'_i = 12,000 + 3 * 475 + 640 (claim header) + 16 * proof_bytes + 4 * tokens(SENDER data)
           + 6,000 * [value > 0 and target not the sender] + 7,816 * n_auth (kept authorizations)
    F'_i = 12,000 + 64 * sum_frames len(rlp(frame))              (P1, the spec)
    e'_i = max(I'_i + proof_limit + verify_gas + sender_exec_i, F'_i),   s'_i = s_i

`components` computes everything that does not depend on `FrameParams` once per chunk; `frame_gas`
evaluates a parameter set with a handful of vector operations. Constants come from
inputs/frames_pin.json (scripts/s1a_pin_protocol.py), which cites their sources.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

PIN_PATH = Path(__file__).resolve().parents[1] / "inputs" / "frames_pin.json"


def _load_pin(path: Path = PIN_PATH) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"{path} missing: run scripts/s1a_pin_protocol.py first")
    return json.loads(path.read_text())


PIN = _load_pin()
_C = {k: v["value"] for k, v in PIN["constants"].items()}
_D = {k: v["value"] for k, v in PIN["modelling_defaults"].items()}

# Frame transaction (EIP-8141, bogota spec).
FRAME_BASE = _C["FRAME_TX_INTRINSIC_COST"]  # 12,000
PER_FRAME = _C["FRAME_TX_PER_FRAME_COST"]  # 475
N_FRAMES = 3
TOKEN_COST = _C["STANDARD_TOKEN_COST"]  # 4
FLOOR_PER_BYTE = _C["FLOOR_GAS_PER_BYTE"]  # 64
VALUE_COST = _C["TX_VALUE_COST"]  # 6,000
TX_CAP = _C["TX_MAX_GAS_LIMIT"]  # 16,777,216
_hdr = _C["PROOF_HEADER_PRICING"]
HEADER_TOKENS = (_hdr["key_bytes"] - _hdr["key_nonzero_bytes"]) + 4 * _hdr["key_nonzero_bytes"] + (
    _hdr["msg_bytes"] - _hdr["msg_nonzero_bytes"]
) + 4 * _hdr["msg_nonzero_bytes"]
HEADER_GAS = TOKEN_COST * HEADER_TOKENS  # 640
CLAIM_LEN = _C["PROOF_CLAIM_LENGTH"]  # 64
PROOF_WITNESS_PER_BYTE = TOKEN_COST * 4  # 16: floor_tokens_in(proof) * STANDARD_TOKEN_COST
MODE_VERIFY, MODE_SENDER, MODE_PROOF = _C["MODE_VERIFY"], _C["MODE_SENDER"], _C["MODE_PROOF"]
VERIFY_FLAGS = _C["APPROVE_EXECUTION_AND_PAYMENT"]
WARM = _C["AMS_WARM_ACCESS"]  # 100
COLD = _C["AMS_COLD_ACCOUNT_ACCESS"]  # 3,000

# Legacy (Amsterdam) intrinsic rules.
TX_BASE = _C["AMS_TX_BASE"]
CREATE_ACCESS = _C["AMS_CREATE_ACCESS"]
INIT_PER_WORD = _C["AMS_CODE_INIT_PER_WORD"]
DATA_FLOOR_TOKEN = _C["AMS_TX_DATA_TOKEN_FLOOR"]  # 16
AL_ADDR = _C["AMS_TX_ACCESS_LIST_ADDRESS"]  # 2,900
AL_KEY = _C["AMS_TX_ACCESS_LIST_STORAGE_KEY"]  # 2,000
AL_ADDR_FLOOR_TOKENS = _C["AMS_ACCESS_LIST_ADDRESS_FLOOR_TOKENS"]  # 80
AL_KEY_FLOOR_TOKENS = _C["AMS_ACCESS_LIST_STORAGE_KEY_FLOOR_TOKENS"]  # 128
AUTH_COST = _C["AMS_EXECUTION_PER_AUTH_BASE_COST"]  # 7,816
AUTH_TUPLE_BYTES = _C["AMS_AUTH_TUPLE_BYTES"]  # 101
PRECOMPILES = frozenset(_C["AMS_PRECOMPILES"])

# CREATE2 through the EIP-7997 factory.
FACTORY_STATIC = _C["EIP7997_FACTORY_STATIC_GAS"]  # 81
COPY_PER_WORD = _C["AMS_OPCODE_COPY_PER_WORD"]  # 3
KECCAK_PER_WORD = _C["AMS_OPCODE_KECCAK256_PER_WORD"]  # 6
MEM_PER_WORD = _C["AMS_MEMORY_PER_WORD"]  # 3
MEM_QUAD = _C["AMS_MEMORY_QUADRATIC_DIVISOR"]  # 512
SALT_BYTES = 32  # zero salt: 32 tokens

# Encoding assumptions for fields the data does not carry.
VALUE_BYTES = _D["value_bytes"]
NONCE_BYTES = _D["nonce_bytes"]


@dataclass(frozen=True)
class FrameParams:
    """Parameters of the frame version; defaults are the spec values of inputs/frames_pin.json."""

    verify_gas: int = _D["verify_gas"]  # VERIFY frame gas used and its declared limit
    proof_bytes: int = _D["proof_bytes"]  # proof bytes after the 64-byte claim header (5,682)
    floor_rule: str = _D["floor_rule"]  # "P1" spec, "P2" proof bytes out of the floor, "P3" discounted
    p3_floor_per_byte: int = _D["p3_floor_per_byte"]  # floor gas per proof byte under P3
    proof_limit: int = _D["proof_limit"]  # PROOF frame's declared (and charged) execution limit, 21,300

    def __post_init__(self) -> None:
        if self.floor_rule not in ("P1", "P2", "P3"):
            raise ValueError(f"floor_rule must be P1, P2 or P3, not {self.floor_rule!r}")
        if self.proof_bytes < 0 or self.verify_gas < 0 or self.proof_limit < 0:
            raise ValueError("proof_bytes, verify_gas and proof_limit must be non-negative")


# ---------------------------------------------------------------------------------------------------
# RLP lengths (vectorised). Lengths only: an item is never materialised.


def _nbytes(x) -> np.ndarray:
    """Minimal big-endian byte length of non-negative integers (0 -> 0). Exact for int64 input."""
    x = np.asarray(x)
    if x.dtype.kind == "f":
        out = np.zeros(x.shape, dtype=np.int64)
        pos = x >= 1
        out[pos] = (np.floor(np.log2(x[pos]) / 8) + 1).astype(np.int64)
        return out
    x = x.astype(np.int64)
    out = (x > 0).astype(np.int64)
    for k in range(1, 8):
        out += x >= (1 << (8 * k))
    return out


def rlp_int_len(x) -> np.ndarray:
    """Encoded length of an RLP integer: 0 -> 0x80, 1..127 -> one byte, else 1 + its bytes."""
    x = np.asarray(x)
    nb = _nbytes(x)
    small = (x >= 1) & (x < 128)
    return np.where(small, 1, 1 + nb)


def rlp_str_len(n) -> np.ndarray:
    """Encoded length of an RLP byte string of length n (a one-byte string is assumed >= 0x80)."""
    n = np.asarray(n, dtype=np.int64)
    return np.where(n <= 55, 1 + n, 1 + _nbytes(n) + n)


def rlp_list_len(payload) -> np.ndarray:
    """Encoded length of an RLP list whose items encode to `payload` bytes in total."""
    p = np.asarray(payload, dtype=np.int64)
    return np.where(p <= 55, 1 + p, 1 + _nbytes(p) + p)


def frame_rlp_len(target_len, exec_limit, state_limit, value_len, data_len, flags=0, mode=1) -> np.ndarray:
    """len(rlp([mode, flags, target, [exec, state], value, data])).

    target_len: 20 for an address, 0 for null. value_len: byte length of value (0 for zero).
    """
    mode_len = rlp_int_len(mode)
    flags_len = rlp_int_len(flags)
    target = np.where(np.asarray(target_len) == 0, 1, 1 + np.asarray(target_len))
    limits = rlp_list_len(rlp_int_len(exec_limit) + rlp_int_len(state_limit))
    vlen = np.asarray(value_len)
    value = np.where(vlen == 0, 1, 1 + vlen)  # a value of >= 2 bytes has a 1-byte prefix
    data = rlp_str_len(data_len)
    return rlp_list_len(mode_len + flags_len + target + limits + value + data)


# ---------------------------------------------------------------------------------------------------
# Per-transaction components


CARRY = [
    "block_number", "tx_index", "tx_type", "replay_outcome", "state_gas", "exec_gas", "exec_raw",
    "intrinsic_gas", "floor_gas", "max_fee_per_gas", "max_priority_fee_per_gas", "size",
    "is_create", "is_self", "value_pos", "n_input_bytes", "n_input_zero_bytes",
    "n_al_addresses", "n_al_keys", "n_auth", "n_blobs",
]


def _legacy_rules(n, z, is_create, is_self, value_pos, na, nk, nauth):
    """Amsterdam `calculate_intrinsic_cost`: (intrinsic, floor) for arrays of transaction fields."""
    tokens = z + 4 * (n - z)
    words = (n + 31) // 32
    recipient = np.where(is_create, CREATE_ACCESS, np.where(is_self, 0, COLD + VALUE_COST * value_pos))
    init = np.where(is_create, INIT_PER_WORD * words, 0)
    al_entries = AL_ADDR * na + AL_KEY * nk
    al_data = DATA_FLOOR_TOKEN * (AL_ADDR_FLOOR_TOKENS * na + AL_KEY_FLOOR_TOKENS * nk)
    intrinsic = TX_BASE + recipient + init + TOKEN_COST * tokens + al_entries + al_data + AUTH_COST * nauth
    floor = TX_BASE + recipient + TOKEN_COST * DATA_FLOOR_TOKEN * n + al_data
    return intrinsic.astype(np.int64), floor.astype(np.int64)


def components(df: pd.DataFrame) -> pd.DataFrame:
    """Parameter-free per-transaction quantities of the frame version, from a joined chunk.

    Columns added to the carried-through joined columns (INTERFACES.md Section 1):
      intrinsic_rule, floor_rule_legacy  legacy I_i and f_i recomputed with Amsterdam rules
      intrinsic_null                     the replay's intrinsic_gas was null (I_i taken from the rule)
      legacy_invalid                     invalid under Amsterdam (I_i or f_i above 16,777,216): zero gas in the
                                         replay, and zero gas (over_tx_cap) in the frame version too
      body_gas                           b_i = x_i - I_i (I_i from the replay, else the rule)
      target_access                      SENDER frame entry: 100 (self, precompile) or 3,000
      create_extra                       factory work + CREATE2 charges for a creation (0 otherwise)
      al_body_extra                      cold surcharges the body pays once the access list is dropped
      sender_exec                        SENDER frame execution: target_access + body + extras
      sender_data_len, sender_data_tokens  SENDER frame data (salt || init code for a creation)
      value_cost_pq                      6,000 if value > 0 and the target is not the sender
      auth_cost_pq                       7,816 per kept EIP-7702 authorization
      intrinsic_np                       non-proof, non-fixed part of I'_i: data + value + auth costs
      sender_frame_len                   len(rlp(SENDER frame))
      size_np                            bytes of the frame tx payload outside the frames list and fees
    """
    out = df[[c for c in CARRY if c in df.columns]].copy()
    n = df["n_input_bytes"].to_numpy(np.int64)
    z = df["n_input_zero_bytes"].to_numpy(np.int64)
    is_create = df["is_create"].to_numpy(bool)
    is_self = df["is_self"].to_numpy(bool) & ~is_create
    value_pos = df["value_pos"].to_numpy(bool)
    na = df["n_al_addresses"].to_numpy(np.int64)
    nk = df["n_al_keys"].to_numpy(np.int64)
    nauth = df["n_auth"].to_numpy(np.int64)
    nblobs = df["n_blobs"].to_numpy(np.int64)
    x = df["exec_raw"].to_numpy(np.int64)
    s = df["state_gas"].to_numpy(np.int64)

    i_rule, f_rule = _legacy_rules(n, z, is_create, is_self, value_pos, na, nk, nauth)
    ig = df["intrinsic_gas"]
    i_null = ig.isna().to_numpy()
    i_used = np.where(i_null, i_rule, ig.fillna(0).to_numpy(np.int64))
    # Invalid under Amsterdam (intrinsic gas or floor above TX_MAX_GAS_LIMIT): the replay records zero gas.
    # Such a transaction is never included, in either version; it keeps zero gas and a zero body.
    legacy_invalid = (np.maximum(i_rule, f_rule) > TX_CAP) & (x == 0)
    body = np.where(legacy_invalid, 0, x - i_used)

    # Target access in the SENDER frame (EIP-8141 Behavior; warm set: sender, coinbase, precompiles).
    to = df["to_address"]
    if isinstance(to.dtype, pd.CategoricalDtype):
        cats = to.cat.categories.str.lower()
        is_pc = np.asarray(cats.isin(PRECOMPILES))[to.cat.codes.to_numpy()] & (to.cat.codes.to_numpy() >= 0)
    else:
        is_pc = to.str.lower().isin(PRECOMPILES).to_numpy()
    warm_target = (is_self | is_pc) & ~is_create
    target_access = np.where(warm_target, WARM, COLD)

    # Creation through the EIP-7997 factory: everything the SENDER frame executes besides the factory
    # access and the body. CREATE_ACCESS and the init-code cost leave the intrinsic gas (I_i) and are
    # charged by CREATE2 instead.
    w = (n + 31) // 32
    m = np.maximum(w, 1)
    create_extra = np.where(
        is_create,
        FACTORY_STATIC + COPY_PER_WORD * w + MEM_PER_WORD * m + (m * m) // MEM_QUAD
        + CREATE_ACCESS + (KECCAK_PER_WORD + INIT_PER_WORD) * w,
        0,
    )
    # Access list dropped: assume each listed address and key is accessed once, cold instead of warm.
    al_body_extra = AL_ADDR * na + AL_KEY * nk
    sender_exec = target_access + body + create_extra + al_body_extra

    sender_data_len = n + np.where(is_create, SALT_BYTES, 0)
    sender_data_tokens = (z + 4 * (n - z)) + np.where(is_create, SALT_BYTES, 0)  # zero salt: 1 token/byte
    value_cost = np.where(value_pos & ~is_self, VALUE_COST, 0)
    auth_cost = AUTH_COST * nauth
    intrinsic_np = TOKEN_COST * sender_data_tokens + value_cost + auth_cost

    target_len = np.where(is_self, 0, 20)
    value_len = np.where(value_pos, VALUE_BYTES, 0)
    sender_frame_len = frame_rlp_len(
        target_len, np.maximum(sender_exec, 0), np.maximum(s, 0), value_len, sender_data_len, 0, MODE_SENDER
    )

    # Outer fields other than frames and fees: chain_id (1), nonce_keys (0xc0), nonce, sender (21),
    # blob_versioned_hashes; plus kept authorizations, which have no field in EIP-8141 (see repricing_checks).
    blobs = rlp_list_len(33 * nblobs)
    auths = np.where(nauth > 0, rlp_list_len(AUTH_TUPLE_BYTES * nauth), 0)
    size_np = 1 + 1 + (1 + NONCE_BYTES) + 21 + blobs + auths

    out["intrinsic_rule"] = i_rule
    out["floor_rule_legacy"] = f_rule
    out["intrinsic_null"] = i_null
    out["legacy_invalid"] = legacy_invalid
    out["body_gas"] = body
    out["target_access"] = target_access.astype(np.int32)
    out["create_extra"] = create_extra.astype(np.int64)
    out["al_body_extra"] = al_body_extra.astype(np.int64)
    out["sender_exec"] = sender_exec.astype(np.int64)
    out["sender_data_len"] = sender_data_len.astype(np.int64)
    out["sender_data_tokens"] = sender_data_tokens.astype(np.int64)
    out["value_cost_pq"] = value_cost.astype(np.int32)
    out["auth_cost_pq"] = auth_cost.astype(np.int64)
    out["intrinsic_np"] = intrinsic_np.astype(np.int64)
    out["sender_frame_len"] = sender_frame_len.astype(np.int64)
    out["size_np"] = size_np.astype(np.int64)
    return out


# ---------------------------------------------------------------------------------------------------
# Gas of the frame version under a parameter set


def proof_frame_len(params: FrameParams) -> int:
    return int(frame_rlp_len(20, params.proof_limit, 0, 0, CLAIM_LEN + params.proof_bytes, 0, MODE_PROOF))


def verify_frame_len(params: FrameParams) -> int:
    return int(frame_rlp_len(0, params.verify_gas, 0, 0, 0, VERIFY_FLAGS, MODE_VERIFY))


def fixed_intrinsic(params: FrameParams) -> int:
    """Parts of I' common to every transaction: base, per-frame, claim header, proof witness."""
    return FRAME_BASE + N_FRAMES * PER_FRAME + HEADER_GAS + PROOF_WITNESS_PER_BYTE * params.proof_bytes


def floor_from_bytes(frame_bytes, params: FrameParams):
    """F' from the total encoded frame bytes, under the proof-byte pricing rule."""
    if params.floor_rule == "P1":
        return FRAME_BASE + FLOOR_PER_BYTE * frame_bytes
    rest = frame_bytes - params.proof_bytes
    per = 0 if params.floor_rule == "P2" else params.p3_floor_per_byte
    return FRAME_BASE + FLOOR_PER_BYTE * rest + per * params.proof_bytes


def frame_gas(comp: pd.DataFrame, params: FrameParams = FrameParams()) -> pd.DataFrame:
    """e'_i, s'_i, I'_i, F'_i, whether the floor binds, size and the EIP-7825 cap check."""
    sender_exec = comp["sender_exec"].to_numpy(np.int64)
    intrinsic = fixed_intrinsic(params) + comp["intrinsic_np"].to_numpy(np.int64)
    body_branch = intrinsic + (params.proof_limit + params.verify_gas) + sender_exec
    pf, vf = proof_frame_len(params), verify_frame_len(params)
    frames_payload = pf + vf + comp["sender_frame_len"].to_numpy(np.int64)
    floor = floor_from_bytes(frames_payload, params)
    exec_pq = np.maximum(body_branch, floor)

    # size: 0x06 || rlp([chain_id, nonce_keys, nonce, sender, frames, fees, blobs]) (+ kept auths).
    mf = comp["max_fee_per_gas"].to_numpy(np.float64)
    prio = comp["max_priority_fee_per_gas"].to_numpy(np.float64)
    prio = np.where(np.isnan(prio), mf, prio)
    s = comp["state_gas"].to_numpy(np.int64)
    max_gas = np.maximum(body_branch + s, floor + s).astype(np.float64)  # all limits are tight
    fees = rlp_list_len(rlp_int_len(mf * max_gas) + rlp_int_len(np.round(prio)))
    payload = comp["size_np"].to_numpy(np.int64) + rlp_list_len(frames_payload) + fees
    size_pq = 1 + rlp_list_len(payload)

    # A transaction invalid under Amsterdam stays out of blocks: zero gas, flagged over the cap.
    invalid = comp["legacy_invalid"].to_numpy(bool)
    over = (exec_pq > TX_CAP) | invalid
    exec_pq = np.where(invalid, 0, exec_pq)
    s = np.where(invalid, 0, s)

    return pd.DataFrame(
        {
            "exec_gas_pq": exec_pq.astype(np.int64),
            "state_gas_pq": s,
            "intrinsic_pq": intrinsic.astype(np.int64),
            "floor_pq": np.asarray(floor, dtype=np.int64),
            "floor_binds_pq": floor > body_branch,
            "size_pq": size_pq.astype(np.int64),
            "over_tx_cap": over,
        },
        index=comp.index,
    )


def legacy_gas(comp: pd.DataFrame) -> pd.DataFrame:
    """Identity reconstruction with Amsterdam rules: I_i, f_i, and e_i = max(x_i, f_i)."""
    i_rule = comp["intrinsic_rule"].to_numpy(np.int64)
    invalid = comp["legacy_invalid"].to_numpy(bool)
    # The replay records an invalid transaction with zero floor and zero gas.
    f_rule = np.where(invalid, 0, comp["floor_rule_legacy"].to_numpy(np.int64))
    # Restoring the legacy intrinsic gas on the unchanged body gives back x_i exactly by construction
    # when I_i comes from the replay; with the rule's I_i, the check is on I_i itself.
    x_rec = np.where(invalid, 0, comp["body_gas"].to_numpy(np.int64) + i_rule)
    e_rec = np.maximum(x_rec, f_rule)
    return pd.DataFrame(
        {"intrinsic_legacy": i_rule, "floor_legacy": f_rule, "exec_raw_legacy": x_rec, "exec_gas_legacy": e_rec},
        index=comp.index,
    )
