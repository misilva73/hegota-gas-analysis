"""Step 1a (PLAN.md Section 12): pin every protocol constant the repricing uses.

Reads the sources with `git show <commit>:<path>` (no checkout, nothing modified) and writes
inputs/frames_pin.json: for each constant its value and its source (repository, commit, path, line,
and the line text). Values are parsed from the source where practical. Where a value is a modelling
choice or derived from several source values, it is computed here and every source line it rests on is
asserted to still say what we cite.

Sources:
- EIP-8141 at 2a8d5a4662 in the EIPs repository (frame transaction, proof frames, gas accounting).
- EIP-7997 at the same commit (deterministic CREATE2 factory: address and runtime code).
- execution-specs `forks/bogota` at 10b6ce9c6 (frame transaction implementation, PR #4056, 5,682-byte
  leanSPHINCS layout).
- execution-specs `forks/amsterdam` at 168980009 (`calculate_intrinsic_cost`, `GasCosts`).

Run from block-sim/:  ../.venv/bin/python scripts/s1a_pin_protocol.py [--eips PATH] [--specs PATH]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # block-sim/
OUT = ROOT / "inputs" / "frames_pin.json"

EIPS_DEFAULT = Path("/Users/maria/Documents/ef/EIPs")
SPECS_DEFAULT = Path("/Users/maria/Documents/ef/execution-specs")

EIPS_COMMIT = "2a8d5a4662"
BOGOTA_COMMIT = "10b6ce9c6"
AMSTERDAM_COMMIT = "168980009"

EIP8141 = "EIPS/eip-8141.md"
EIP7997 = "EIPS/eip-7997.md"
BOGOTA_FTX = "src/ethereum/forks/bogota/transactions/frame_transaction.py"
BOGOTA_TXS = "src/ethereum/forks/bogota/transactions/__init__.py"
BOGOTA_GAS = "src/ethereum/forks/bogota/vm/gas.py"
BOGOTA_FRAME_INTERP = "src/ethereum/forks/bogota/vm/frame_interpreter.py"
BOGOTA_PV = "src/ethereum/forks/bogota/vm/protocol_verifiers/__init__.py"
LEAN_SPHINCS = "src/ethereum/crypto/lean_sphincs.py"
AMS_TXS = "src/ethereum/forks/amsterdam/transactions.py"
AMS_GAS = "src/ethereum/forks/amsterdam/vm/gas.py"
AMS_PRECOMPILES = "src/ethereum/forks/amsterdam/vm/precompiled_contracts/__init__.py"


class Source:
    """One file at one commit, read with `git show`."""

    def __init__(self, repo: Path, repo_name: str, commit: str, path: str):
        self.repo_name, self.path = repo_name, path
        self.commit = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", commit], check=True, capture_output=True, text=True
        ).stdout.strip()
        self.text = subprocess.run(
            ["git", "-C", str(repo), "show", f"{commit}:{path}"], check=True, capture_output=True, text=True
        ).stdout

    def find(self, pattern: str, flags: int = 0) -> tuple[re.Match, int, str]:
        """First match of `pattern`; returns (match, 1-based line of the match start, its text)."""
        m = re.search(pattern, self.text, flags)
        if m is None:
            raise AssertionError(f"{self.repo_name}:{self.path}@{self.commit[:10]}: pattern not found: {pattern!r}")
        line = self.text.count("\n", 0, m.start()) + 1
        end_line = self.text.count("\n", 0, m.end()) + 1
        snippet = "\n".join(self.text.splitlines()[line - 1 : end_line]).strip()
        return m, line, snippet

    def cite(self, line: int, text: str, section: str | None = None) -> dict:
        d = {"repo": self.repo_name, "commit": self.commit, "path": self.path, "line": line, "text": text}
        if section:
            d["section"] = section
        return d


def section_of(src: Source, line: int) -> str:
    """Nearest markdown heading above `line` (for EIP citations)."""
    for ln in reversed(src.text.splitlines()[:line]):
        if ln.startswith("#"):
            return ln.lstrip("#").strip()
    return ""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--eips", type=Path, default=EIPS_DEFAULT)
    ap.add_argument("--specs", type=Path, default=SPECS_DEFAULT)
    args = ap.parse_args()

    eip = Source(args.eips, "ethereum/EIPs", EIPS_COMMIT, EIP8141)
    e7997 = Source(args.eips, "ethereum/EIPs", EIPS_COMMIT, EIP7997)
    b_ftx = Source(args.specs, "ethereum/execution-specs", BOGOTA_COMMIT, BOGOTA_FTX)
    b_txs = Source(args.specs, "ethereum/execution-specs", BOGOTA_COMMIT, BOGOTA_TXS)
    b_gas = Source(args.specs, "ethereum/execution-specs", BOGOTA_COMMIT, BOGOTA_GAS)
    b_fi = Source(args.specs, "ethereum/execution-specs", BOGOTA_COMMIT, BOGOTA_FRAME_INTERP)
    b_pv = Source(args.specs, "ethereum/execution-specs", BOGOTA_COMMIT, BOGOTA_PV)
    lsx = Source(args.specs, "ethereum/execution-specs", BOGOTA_COMMIT, LEAN_SPHINCS)
    a_txs = Source(args.specs, "ethereum/execution-specs", AMSTERDAM_COMMIT, AMS_TXS)
    a_gas = Source(args.specs, "ethereum/execution-specs", AMSTERDAM_COMMIT, AMS_GAS)
    a_pc = Source(args.specs, "ethereum/execution-specs", AMSTERDAM_COMMIT, AMS_PRECOMPILES)

    consts: dict[str, dict] = {}

    def put(name: str, value, *cites: dict, note: str | None = None) -> None:
        assert name not in consts, name
        consts[name] = {"value": value, "sources": list(cites)}
        if note:
            consts[name]["note"] = note

    # ---------- EIP-8141 tables ----------
    def eip_table(name: str) -> tuple[str, dict]:
        m, line, text = eip.find(rf"^\|\s*`{re.escape(name)}`\s*\|\s*`?([^`|]+?)`?\s*\|", re.M)
        return m.group(1).strip(), eip.cite(line, text, section_of(eip, line))

    def eip_int(name: str) -> tuple[int, dict]:
        v, c = eip_table(name)
        return int(v.replace(",", ""), 0), c

    def ams(name: str) -> tuple[int, dict]:
        m, line, text = a_gas.find(rf"^\s*{name}: Final\[\w+\] = \w+\(\s*Uint\(([\d_]+)\)\s*\)", re.M | re.S)
        return int(m.group(1).replace("_", "")), a_gas.cite(line, text)

    def bog(name: str) -> tuple[int, dict]:
        m, line, text = b_gas.find(rf"^\s*{name}: Final\[\w+\] = \w+\(\s*Uint\(([\d_]+)\)\s*\)", re.M | re.S)
        return int(m.group(1).replace("_", "")), b_gas.cite(line, text)


    # Frame transaction (EIP-8141 constants), cross-checked against the bogota spec code.
    v, c = eip_int("FRAME_TX_TYPE")
    _, ln, tx = b_txs.find(r'return b"\\x06" \+ rlp\.encode\(tx\)')
    assert v == 6
    put("FRAME_TX_TYPE", v, c, b_txs.cite(ln, tx))

    v, c = eip_int("FRAME_TX_INTRINSIC_COST")
    vb, cb = bog("TX_FRAME_INTRINSIC")
    assert v == vb == 12000, (v, vb)
    put("FRAME_TX_INTRINSIC_COST", v, c, cb)

    v, c = eip_int("FRAME_TX_PER_FRAME_COST")
    vb, cb = bog("TX_PER_FRAME")
    assert v == vb == 475
    put("FRAME_TX_PER_FRAME_COST", v, c, cb)

    v, c = eip_int("MAX_FRAMES")
    m, ln, tx = b_ftx.find(r"MAX_FRAMES_PER_TX: Final\[Uint\] = Uint\((\d+)\)")
    assert v == int(m.group(1)) == 64
    put("MAX_FRAMES", v, c, b_ftx.cite(ln, tx))

    v, c = eip_table("LEANSPHINCS_VERIFIER")
    m, ln, tx = b_pv.find(r'LEANSPHINCS_VERIFIER_ADDRESS = hex_to_address\("(0x[0-9a-f]+)"\)')
    addr = int(re.search(r"0x[0-9a-fA-F]+", v).group(0), 16)
    assert addr == int(m.group(1), 16) == 0x81A3
    put("LEANSPHINCS_VERIFIER", f"0x{addr:040x}", c, b_pv.cite(ln, tx),
        note="Provisional devnet address; encoded as a 20-byte address in the PROOF frame's target.")

    for name in ["TX_MAX_GAS_LIMIT", "TX_VALUE_COST", "STANDARD_TOKEN_COST", "TOTAL_COST_FLOOR_PER_TOKEN"]:
        v, c = eip_int(name)
        put(name, v, c)
    _, c = eip_table("FLOOR_GAS_PER_BYTE")
    _, ln, tx = b_gas.find(r"TX_FRAME_FLOOR_PER_BYTE: Final\[ExecutionGas\] = ExecutionGas\(\s*Uint\(4\) \* TX_DATA_TOKEN_FLOOR\s*\)", re.S)
    vf, cf = bog("TX_DATA_TOKEN_FLOOR")
    v = 4 * vf
    assert v == 4 * consts["TOTAL_COST_FLOOR_PER_TOKEN"]["value"] == 64
    put("FLOOR_GAS_PER_BYTE", v, c, b_gas.cite(ln, tx), cf)

    # Frame modes, flags and payload layout.
    for mode, val in [("VERIFY", 1), ("SENDER", 2), ("PROOF", 3)]:
        m, ln, tx = eip.find(rf"^\|\s*(\d)\s*\|\s*`{mode}` mode", re.M)
        _, ln2, tx2 = b_ftx.find(rf"^\s*{mode} = Uint\({val}\)", re.M)
        assert int(m.group(1)) == val
        put(f"MODE_{mode}", val, eip.cite(ln, tx, section_of(eip, ln)), b_ftx.cite(ln2, tx2))
    m, ln, tx = eip.find(r"`APPROVE_EXECUTION_AND_PAYMENT` \(`(0x[0-9a-f]+)`\)")
    assert int(m.group(1), 16) == 3
    put("APPROVE_EXECUTION_AND_PAYMENT", 3, eip.cite(ln, tx, section_of(eip, ln)),
        note="The VERIFY frame's flags carry this scope (one RLP byte, 0x03).")
    _, ln, tx = eip.find(r"\[chain_id, nonce_keys, nonce, sender, frames, fees, blob_versioned_hashes\]")
    _, ln2, tx2 = eip.find(r"frames = \[\[mode, flags, target, limits, value, data\], \.\.\.\]")
    _, ln3, tx3 = eip.find(r"limits = \[execution, state\]")
    _, ln4, tx4 = eip.find(r"fees = \[max_fee, max_priority_fee_per_gas\]")
    put("PAYLOAD_LAYOUT",
        {"tx": ["chain_id", "nonce_keys", "nonce", "sender", "frames", "fees", "blob_versioned_hashes"],
         "frame": ["mode", "flags", "target", ["limits.execution", "limits.state"], "value", "data"],
         "fees": ["max_fee", "max_priority_fee_per_gas"]},
        eip.cite(ln, tx, "Payload Encoding"), eip.cite(ln2, tx2), eip.cite(ln3, tx3), eip.cite(ln4, tx4),
        note="Encoded as 0x06 || rlp(payload). A null target (resolves to tx.sender) encodes as the empty string 0x80. "
             "nonce_keys must be empty (0xc0). No authorization list and no access list.")
    _, ln, tx = eip.find(r"content_bytes = sum\(len\(rlp\(frame\)\) for frame in tx\.frames\)")
    _, ln2, tx2 = eip.find(r"calldata_floor_gas = FRAME_TX_INTRINSIC_COST \+ FLOOR_GAS_PER_BYTE \* content_bytes")
    _, ln3, tx3 = b_ftx.find(r"content_bytes \+= ulen\(rlp\.encode\(frame\)\)")
    put("FLOOR_RULE", "FRAME_TX_INTRINSIC_COST + FLOOR_GAS_PER_BYTE * sum(len(rlp(frame)))",
        eip.cite(ln, tx, "Gas Accounting"), eip.cite(ln2, tx2, "Gas Accounting"), b_ftx.cite(ln3, tx3))

    # Proof frame: claim header and leanSPHINCS layout.
    m, ln, tx = eip.find(r"data = key \((\d+) bytes\) \|\| msg \((\d+) bytes\) \|\| proof")
    m2, ln2, tx2 = b_ftx.find(r"PROOF_CLAIM_LENGTH: Final\[int\] = (\d+)")
    assert int(m.group(1)) + int(m.group(2)) == int(m2.group(1)) == 64
    put("PROOF_CLAIM_LENGTH", 64, eip.cite(ln, tx, "Proof Frames"), b_ftx.cite(ln2, tx2))
    _, ln, tx = eip.find(r"A zero `msg` stands for the canonical signature hash `compute_sig_hash\(tx\)`, since the encoded `msg` is itself covered by the hash\.")
    _, ln2, tx2 = eip.find(r"return tokens_in\(frame\.data\[0:64\]\) \+ floor_tokens_in\(frame\.data\[64:\]\)")
    _, ln3, tx3 = eip.find(r"The hash of a leanSPHINCS public key is `keccak256\(pk\)`")
    put("PROOF_HEADER_PRICING", {"key_bytes": 32, "key_nonzero_bytes": 32, "msg_bytes": 32, "msg_nonzero_bytes": 0},
        eip.cite(ln, tx, "Proof Frames"), eip.cite(ln2, tx2, "Gas Accounting"), eip.cite(ln3, tx3, "Protocol Verifiers"),
        note="The 64-byte header is key || msg at ordinary 4/16 token pricing. key = keccak256(pk) is a hash, priced as "
             "32 nonzero bytes (each byte is zero with probability 1/256; the expected saving is 1.5 gas). msg is "
             "encoded as 32 zero bytes, which stands for the signature hash: the signature hash cannot be written "
             "into msg because msg is itself covered by the hash. Header cost = 32*16 + 32*4 = 640 gas.")
    m, ln, tx = eip.find(r"^\|\s*`LEANSPHINCS_VERIFIER`\s*\|\s*public key hash\s*\|\s*`pk \((\d+) bytes\) \|\| signature \((\d+) bytes\)`\s*\|\s*(\d+)\s*\|", re.M)
    pk, sig, vgas = int(m.group(1)), int(m.group(2)), int(m.group(3))
    m2, l2, t2 = lsx.find(r"PUBLIC_KEY_LENGTH: Final\[int\] = (\d+)")
    m3, l3, t3 = lsx.find(r"SIGNATURE_LENGTH: Final\[int\] = (\d+)")
    assert (pk, sig) == (int(m2.group(1)), int(m3.group(1))) == (36, 5646)
    put("LEANSPHINCS_PROOF_BYTES", pk + sig, eip.cite(ln, tx, "Protocol Verifiers"), lsx.cite(l2, t2), lsx.cite(l3, t3),
        note="Proof bytes after the 64-byte claim: public key (36) || signature (5,646).")
    vb, cb = bog("PROTOCOL_VERIFIER_LEANSPHINCS")
    assert vgas == vb == 21200
    put("LEANSPHINCS_VERIFIER_GAS", vgas, eip.cite(ln, tx, "Protocol Verifiers"), cb)
    _, ln, tx = eip.find(r"A proof frame is charged its full `limits\.execution`, whatever its verifier consumes\.")
    _, ln2, tx2 = b_fi.find(r"accessed_addresses\.update\(PROTOCOL_VERIFIERS\.keys\(\)\)")
    _, ln3, tx3 = b_fi.find(r"charge_gas_from_meter\(gas_meter, GasCosts\.WARM_ACCESS\)")
    warm, cw = ams("WARM_ACCESS")
    put("PROOF_FRAME_LIMIT", vgas + warm, eip.cite(ln, tx, "Proof Frames"), b_fi.cite(ln2, tx2), b_fi.cite(ln3, tx3), cw,
        note="Tightest limit = verifier gas 21,200 + warm entry 100 (protocol verifiers are prewarmed in the proof "
             "frame's own access sets); charged in full. Matches the overview's 21,300.")
    _, ln, tx = eip.find(r"def value_cost\(frame\):\n\s+if frame\.value > 0 and frame\.target is not None and frame\.target != tx\.sender:", re.S)
    put("VALUE_COST_RULE", "TX_VALUE_COST if value > 0 and target is not None and target != tx.sender",
        eip.cite(ln, tx, "Gas Accounting"))
    _, ln, tx = eip.find(r"Charge the resolved target's warm or cold account access \(\[EIP-2929\]\(\./eip-2929\.md\)\) from `gas_left`")
    _, ln2, tx2 = b_fi.find(r"warm_addresses=\{tx\.sender\}")
    _, ln3, tx3 = b_fi.find(r"accessed_addresses\.add\(block_env\.coinbase\)\n\s+accessed_addresses\.update\(PRE_COMPILED_CONTRACTS\.keys\(\)\)", re.S)
    put("FRAME_TARGET_ACCESS", {"cold": 3000, "warm": warm}, eip.cite(ln, tx, "Behavior"), b_fi.cite(ln2, tx2), b_fi.cite(ln3, tx3),
        note="Charged inside each frame's execution limit. Warm at frame start: tx.sender, coinbase, precompiles.")
    _, ln, tx = eip.find(r"^### No authorization list", re.M)
    _, ln2, tx2 = eip.find(r"^### No access list", re.M)
    put("NO_AUTH_OR_ACCESS_LIST", True, eip.cite(ln, tx), eip.cite(ln2, tx2))

    # ---------- Amsterdam legacy intrinsic rules ----------
    for name, exp in [("TX_BASE", 12000), ("TX_VALUE_COST", 6000), ("TX_DATA_TOKEN_STANDARD", 4),
                      ("TX_DATA_TOKEN_FLOOR", 16), ("COLD_ACCOUNT_ACCESS", 3000), ("WARM_ACCESS", 100),
                      ("COLD_STORAGE_ACCESS", 2100), ("ACCOUNT_WRITE", 9000), ("CODE_INIT_PER_WORD", 2),
                      ("MEMORY_PER_WORD", 3), ("OPCODE_KECCAK256_PER_WORD", 6), ("OPCODE_COPY_PER_WORD", 3),
                      ("PRECOMPILE_ECRECOVER", 3000), ("AUTH_TUPLE_BYTES", 101), ("VERY_LOW", 3), ("BASE", 2),
                      ("HIGH", 10), ("OPCODE_JUMPDEST", 1)]:
        if name == "AUTH_TUPLE_BYTES":
            m, ln, tx = a_gas.find(r"AUTH_TUPLE_BYTES: Final\[Uint\] = Uint\((\d+)\)")
            v, c = int(m.group(1)), a_gas.cite(ln, tx)
        else:
            v, c = ams(name)
        assert v == exp, (name, v, exp)
        put(f"AMS_{name}", v, c)
    v_ca = consts["AMS_ACCOUNT_WRITE"]["value"] + consts["AMS_COLD_ACCOUNT_ACCESS"]["value"]
    _, ln, tx = a_gas.find(r"^\s*CREATE_ACCESS: Final\[ExecutionGas\] = ACCOUNT_WRITE \+ COLD_ACCOUNT_ACCESS\s*$", re.M)
    put("AMS_CREATE_ACCESS", v_ca, a_gas.cite(ln, tx))
    _, ln, tx = a_gas.find(r"TX_ACCESS_LIST_ADDRESS: Final\[ExecutionGas\] = \(\s*COLD_ACCOUNT_ACCESS - WARM_ACCESS\s*\)", re.S)
    put("AMS_TX_ACCESS_LIST_ADDRESS", 3000 - 100, a_gas.cite(ln, tx))
    _, ln, tx = a_gas.find(r"TX_ACCESS_LIST_STORAGE_KEY: Final\[ExecutionGas\] = \(\s*COLD_STORAGE_ACCESS - WARM_ACCESS\s*\)", re.S)
    put("AMS_TX_ACCESS_LIST_STORAGE_KEY", 2100 - 100, a_gas.cite(ln, tx))
    _, ln, tx = a_gas.find(r"EXECUTION_PER_AUTH_BASE_COST: Final\[ExecutionGas\] = ExecutionGas\(\s*AUTH_TUPLE_BYTES \* TX_DATA_TOKEN_FLOOR\s*\+ PRECOMPILE_ECRECOVER\s*\+ COLD_ACCOUNT_ACCESS\s*\+ Uint\(2\) \* WARM_ACCESS\s*\)", re.S)
    put("AMS_EXECUTION_PER_AUTH_BASE_COST", 101 * 16 + 3000 + 3000 + 2 * 100, a_gas.cite(ln, tx))
    for name, exp in [("ACCESS_LIST_ADDRESS_FLOOR_TOKENS", 80), ("ACCESS_LIST_STORAGE_KEY_FLOOR_TOKENS", 128)]:
        m, ln, tx = a_txs.find(rf"^{name} = Uint\((\d+)\)", re.M)
        assert int(m.group(1)) == exp
        put(f"AMS_{name}", exp, a_txs.cite(ln, tx))
    m, ln, tx = a_gas.find(r"TX_MAX_GAS_LIMIT: Final\[Uint\] = Uint\(([\d_]+)\)")
    assert int(m.group(1).replace("_", "")) == consts["TX_MAX_GAS_LIMIT"]["value"]
    consts["TX_MAX_GAS_LIMIT"]["sources"].append(a_gas.cite(ln, tx))
    _, ln, tx = a_gas.find(r"quadratic_cost = size_in_words \*\* Uint\(2\) // Uint\(512\)")
    put("AMS_MEMORY_QUADRATIC_DIVISOR", 512, a_gas.cite(ln, tx))
    _, ln, tx = a_gas.find(r"GasCosts\.CODE_INIT_PER_WORD \* ceil32\(init_code_length\) // Uint\(32\)")
    put("AMS_INIT_CODE_COST_RULE", "2 * ceil(len/32)", a_gas.cite(ln, tx))
    # calculate_intrinsic_cost: the structure we reproduce.
    rules = [
        r"recipient_execution_gas = GasCosts\.CREATE_ACCESS\n\s+init_code_gas = init_code_cost\(ulen\(tx\.data\)\)",
        r"elif not is_self_transfer:\n\s+recipient_execution_gas = GasCosts\.COLD_ACCOUNT_ACCESS\n\s+if tx\.value > U256\(0\):\n\s+recipient_execution_gas \+= GasCosts\.TX_VALUE_COST",
        r"floor_tokens_in_calldata = ulen\(tx\.data\) \* GasCosts\.TX_DATA_TOKEN_STANDARD",
        r"base_execution_gas = GasCosts\.TX_BASE \+ recipient_execution_gas",
        r"data_floor_gas_cost = \(\n\s+base_execution_gas\n\s+\+ floor_tokens_in_calldata \* GasCosts\.TX_DATA_TOKEN_FLOOR\n\s+\+ access_list_data_cost\n\s+\)",
        r"base_execution_gas\n\s+\+ init_code_gas\n\s+\+ data_cost\n\s+\+ access_list_cost\n\s+\+ access_list_data_cost\n\s+\+ auth_cost",
    ]
    put("AMS_INTRINSIC_RULES",
        {"intrinsic": "TX_BASE + recipient + init_code + 4*tokens + AL entries + AL data surcharge + 7816*n_auth",
         "recipient": "create: CREATE_ACCESS (12,000); self-transfer: 0; else COLD_ACCOUNT_ACCESS (3,000) + 6,000 if value > 0",
         "floor": "TX_BASE + recipient + 64*len(data) + AL data surcharge",
         "tokens": "zero byte 1, nonzero byte 4"},
        *[a_txs.cite(ln, tx) for _, ln, tx in (a_txs.find(r, re.S) for r in rules)])

    # Precompiles (warm targets) in Amsterdam.
    pcs = [int(m.group(1), 16) for m in re.finditer(r'_ADDRESS = hex_to_address\("(0x[0-9a-f]+)"\)', a_pc.text)]
    _, ln, tx = a_pc.find(r'ECRECOVER_ADDRESS = hex_to_address\("0x01"\)')
    put("AMS_PRECOMPILES", [f"0x{a:040x}" for a in pcs], a_pc.cite(ln, tx),
        note="Frame targets that are precompiles are warm (100), like tx.sender and the coinbase.")

    # ---------- EIP-7997 factory ----------
    m, ln, tx = e7997.find(r"`FACTORY_ADDRESS` = `(0x[0-9a-fA-F]{40})`")
    factory = m.group(1).lower()
    m2, ln2, tx2 = e7997.find(r"^0x(7fff[0-9a-f]+)$", re.M)
    code = bytes.fromhex(m2.group(1))
    _, ln3, tx3 = e7997.find(r"with a salt equal to the first 32 bytes of the call's input data, init code equal to the remaining data, and value equal to the call's value")
    # Static gas of the success path through the factory, from its bytecode and Amsterdam opcode prices.
    # CALLDATACOPY's per-word cost, memory expansion and CREATE2's charges are word-dependent and added
    # in the repricing (see FACTORY_CREATE_RULE).
    g = {k: consts[f"AMS_{k}"]["value"] for k in ("VERY_LOW", "BASE", "HIGH", "OPCODE_JUMPDEST")}
    static = {0x7F: g["VERY_LOW"], 0x60: g["VERY_LOW"], 0x36: g["BASE"], 0x01: g["VERY_LOW"],
              0x80: g["VERY_LOW"], 0x81: g["VERY_LOW"], 0x82: g["VERY_LOW"], 0x37: g["VERY_LOW"],
              0x35: g["VERY_LOW"], 0x34: g["BASE"], 0xF5: 0, 0x15: g["VERY_LOW"], 0x57: g["HIGH"],
              0x5B: g["OPCODE_JUMPDEST"], 0x52: g["VERY_LOW"], 0x50: g["BASE"], 0xF3: 0, 0xFD: 0}
    pc, total, trace = 0, 0, []
    while pc < len(code):
        op = code[pc]
        if op == 0xFD:  # revert branch, skipped on success
            break
        total += static[op]
        trace.append(op)
        if op == 0x57:  # JUMPI taken on success: jump to 0x39
            pc = 0x39
            continue
        if op == 0xF3:
            break
        pc += 1 + (op - 0x5F if 0x60 <= op <= 0x7F else 0)
    assert total == 81, total
    put("EIP7997_FACTORY_ADDRESS", factory, e7997.cite(ln, tx, "Specification"))
    put("EIP7997_FACTORY_STATIC_GAS", total, e7997.cite(ln2, tx2, "Specification"), e7997.cite(ln3, tx3, "Specification"),
        note="Sum of the base costs of the opcodes on the success path (PUSH32 .. RETURN) at Amsterdam prices; "
             f"{len(trace)} opcodes. CALLDATACOPY copies the init code to memory offset 0; MSTORE then writes "
             "the address at offset 0, so memory is max(w, 1) words.")
    put("FACTORY_CREATE_RULE",
        "SENDER frame to the factory with data salt(32 zero bytes) || initcode; its execution = cold factory access "
        "3,000 + 81 static + 3w (CALLDATACOPY per word) + memory 3m + floor(m^2/512) with m = max(w, 1) + CREATE2 "
        "(CREATE_ACCESS 12,000 + 6w hashing + 2w init-code) + body. Relative to the legacy creation, whose "
        "intrinsic held 12,000 + 2w, the extra is 3,081 + 12w + floor(m^2/512) + 3(m - w).",
        e7997.cite(ln3, tx3, "Specification"))

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "script": "scripts/s1a_pin_protocol.py",
        "sources": {
            "eip_8141": {"repo": "ethereum/EIPs", "commit": eip.commit, "path": EIP8141},
            "eip_7997": {"repo": "ethereum/EIPs", "commit": e7997.commit, "path": EIP7997},
            "bogota": {"repo": "ethereum/execution-specs", "commit": b_ftx.commit, "branch": "forks/bogota",
                       "paths": [BOGOTA_FTX, BOGOTA_GAS, BOGOTA_FRAME_INTERP, BOGOTA_PV, BOGOTA_TXS, LEAN_SPHINCS]},
            "amsterdam": {"repo": "ethereum/execution-specs", "commit": a_txs.commit, "branch": "forks/amsterdam",
                          "paths": [AMS_TXS, AMS_GAS, AMS_PRECOMPILES]},
        },
        "constants": consts,
        "modelling_defaults": {
            "verify_gas": {"value": 5000, "source": "PLAN.md Section 4.2 (default; sensitivity 2,000 and 10,000). "
                           "Gas used by the VERIFY frame including its warm entry to the sender; also its declared limit."},
            "proof_bytes": {"value": pk + sig, "source": "LEANSPHINCS_PROOF_BYTES"},
            "proof_limit": {"value": vgas + warm, "source": "PROOF_FRAME_LIMIT"},
            "floor_rule": {"value": "P1", "source": "EIP-8141 (spec). P2/P3 are PLAN.md Section 8 counterfactuals."},
            "p3_floor_per_byte": {"value": 32, "source": "PLAN.md Section 8 / INTERFACES.md Section 2"},
            "value_bytes": {"value": 8, "source": "Assumption: the joined data has only value > 0, not the amount; "
                            "8 bytes covers 0.0003-18 ETH. Affects only the SENDER frame's encoding (64 gas/byte)."},
            "nonce_bytes": {"value": 2, "source": "Assumption for size_pq only (nonce < 65,536)."},
            "salt": {"value": "32 zero bytes", "source": "Assumption: the cheapest salt (4 gas/byte intrinsic)."},
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(consts)} constants")


if __name__ == "__main__":
    main()
