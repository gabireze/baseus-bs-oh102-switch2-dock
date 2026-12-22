"""Deterministic two-pass MCS-51 (8051) assembler for Baseus BS-OH102 VL103 patches.

Zero external assembler (no SDCC) required. Supports labels, `.org`, `.db`, `.equ`,
and the complete MCS-51 instruction subset used by V7-SF-HPD2, with strict code-cave
address bounds and overlap detection.
"""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

REGS = {f"r{i}": i for i in range(8)}


def parse_num(tok: str, labels: Dict[str, int] | None = None) -> int:
    t = tok.strip()
    if t.startswith("#"):
        t = t[1:].strip()
    if labels is not None and t in labels:
        return labels[t]
    if t.lower().startswith("0x"):
        return int(t, 16)
    if t.lower().endswith("h") and all(c in "0123456789abcdefABCDEF" for c in t[:-1]):
        return int(t[:-1], 16)
    return int(t, 0)


def encode_rel(pc_next: int, target: int) -> int:
    delta = target - pc_next
    if not -128 <= delta <= 127:
        raise ValueError(
            f"Relative branch out of range: pc=0x{pc_next:04X}, target=0x{target:04X} (delta={delta})"
        )
    return delta & 0xFF


def assemble_instruction(
    mnem: str,
    ops: List[str],
    pc: int,
    labels: Dict[str, int],
    pass_num: int,
) -> bytes:
    m = mnem.lower()
    o = [x.strip() for x in ops]
    ol = [x.lower() for x in o]

    def val(tok: str) -> int:
        if pass_num == 1:
            try:
                return parse_num(tok, labels)
            except Exception:
                return 0
        return parse_num(tok, labels)

    def rel(tok: str, instr_len: int) -> int:
        if pass_num == 1:
            return 0
        return encode_rel(pc + instr_len, parse_num(tok, labels))

    if m == "nop":
        return bytes([0x00])
    if m == "ret":
        return bytes([0x22])
    if m == "reti":
        return bytes([0x32])
    if m == "ljmp":
        a = val(o[0])
        return bytes([0x02, (a >> 8) & 0xFF, a & 0xFF])
    if m == "lcall":
        a = val(o[0])
        return bytes([0x12, (a >> 8) & 0xFF, a & 0xFF])
    if m == "sjmp":
        return bytes([0x80, rel(o[0], 2)])
    if m == "jz":
        return bytes([0x60, rel(o[0], 2)])
    if m == "jnz":
        return bytes([0x70, rel(o[0], 2)])
    if m == "jc":
        return bytes([0x40, rel(o[0], 2)])
    if m == "jnc":
        return bytes([0x50, rel(o[0], 2)])
    if m == "jb":
        return bytes([0x20, val(o[0]) & 0xFF, rel(o[1], 3)])
    if m == "jnb":
        return bytes([0x30, val(o[0]) & 0xFF, rel(o[1], 3)])
    if m == "jbc":
        return bytes([0x10, val(o[0]) & 0xFF, rel(o[1], 3)])
    if m == "push":
        return bytes([0xC0, val(o[0]) & 0xFF])
    if m == "pop":
        return bytes([0xD0, val(o[0]) & 0xFF])
    if m == "swap" and ol == ["a"]:
        return bytes([0xC4])
    if m == "rr" and ol == ["a"]:
        return bytes([0x03])
    if m == "rrc" and ol == ["a"]:
        return bytes([0x13])
    if m == "rl" and ol == ["a"]:
        return bytes([0x23])
    if m == "rlc" and ol == ["a"]:
        return bytes([0x33])
    if m == "cpl":
        if ol == ["a"]:
            return bytes([0xF4])
        if ol == ["c"]:
            return bytes([0xB3])
        return bytes([0xB2, val(o[0]) & 0xFF])
    if m == "mul" and ol == ["ab"]:
        return bytes([0xA4])
    if m == "div" and ol == ["ab"]:
        return bytes([0x84])
    if m == "clr":
        if ol == ["a"]:
            return bytes([0xE4])
        if ol == ["c"]:
            return bytes([0xC3])
        return bytes([0xC2, val(o[0]) & 0xFF])
    if m == "setb":
        if ol == ["c"]:
            return bytes([0xD3])
        return bytes([0xD2, val(o[0]) & 0xFF])
    if m == "inc":
        if ol == ["a"]:
            return bytes([0x04])
        if ol == ["dptr"]:
            return bytes([0xA3])
        if ol[0] in REGS:
            return bytes([0x08 + REGS[ol[0]]])
        if ol[0] == "@r0":
            return bytes([0x06])
        if ol[0] == "@r1":
            return bytes([0x07])
        return bytes([0x05, val(o[0]) & 0xFF])
    if m == "dec":
        if ol == ["a"]:
            return bytes([0x14])
        if ol[0] in REGS:
            return bytes([0x18 + REGS[ol[0]]])
        if ol[0] == "@r0":
            return bytes([0x16])
        if ol[0] == "@r1":
            return bytes([0x17])
        return bytes([0x15, val(o[0]) & 0xFF])
    if m == "djnz":
        if ol[0] in REGS:
            return bytes([0xD8 + REGS[ol[0]], rel(o[1], 2)])
        return bytes([0xD5, val(o[0]) & 0xFF, rel(o[1], 3)])
    if m == "movc":
        if ol == ["a", "@a+dptr"]:
            return bytes([0x93])
        if ol == ["a", "@a+pc"]:
            return bytes([0x83])
    if m == "movx":
        if ol == ["a", "@dptr"]:
            return bytes([0xE0])
        if ol == ["@dptr", "a"]:
            return bytes([0xF0])
        if ol == ["a", "@r0"]:
            return bytes([0xE2])
        if ol == ["a", "@r1"]:
            return bytes([0xE3])
        if ol == ["@r0", "a"]:
            return bytes([0xF2])
        if ol == ["@r1", "a"]:
            return bytes([0xF3])
    if m == "mov":
        dst, src = ol[0], ol[1]
        if dst == "dptr" and o[1].startswith("#"):
            a = val(o[1])
            return bytes([0x90, (a >> 8) & 0xFF, a & 0xFF])
        if dst == "a":
            if o[1].startswith("#"):
                return bytes([0x74, val(o[1]) & 0xFF])
            if src in REGS:
                return bytes([0xE8 + REGS[src]])
            if src == "@r0":
                return bytes([0xE6])
            if src == "@r1":
                return bytes([0xE7])
            return bytes([0xE5, val(o[1]) & 0xFF])
        if dst in REGS:
            r = REGS[dst]
            if src == "a":
                return bytes([0xF8 + r])
            if o[1].startswith("#"):
                return bytes([0x78 + r, val(o[1]) & 0xFF])
            return bytes([0xA8 + r, val(o[1]) & 0xFF])
        if dst in ("@r0", "@r1"):
            idx = 0 if dst == "@r0" else 1
            if src == "a":
                return bytes([0xF6 + idx])
            if o[1].startswith("#"):
                return bytes([0x76 + idx, val(o[1]) & 0xFF])
            return bytes([0xA6 + idx, val(o[1]) & 0xFF])
        if dst == "c":
            return bytes([0xA2, val(o[1]) & 0xFF])
        if src == "c":
            return bytes([0x92, val(o[0]) & 0xFF])
        d = val(o[0]) & 0xFF
        if src == "a":
            return bytes([0xF5, d])
        if src in REGS:
            return bytes([0x88 + REGS[src], d])
        if src == "@r0":
            return bytes([0x86, d])
        if src == "@r1":
            return bytes([0x87, d])
        if o[1].startswith("#"):
            return bytes([0x75, d, val(o[1]) & 0xFF])
        return bytes([0x85, val(o[1]) & 0xFF, d])
    if m in ("add", "addc", "subb", "anl", "orl", "xrl"):
        dst, src = ol[0], ol[1]
        base_a = {
            "add": 0x20,
            "addc": 0x30,
            "subb": 0x90,
            "orl": 0x40,
            "anl": 0x50,
            "xrl": 0x60,
        }[m]
        if dst == "a":
            if o[1].startswith("#"):
                return bytes([base_a + 0x04, val(o[1]) & 0xFF])
            if src in REGS:
                return bytes([base_a + 0x08 + REGS[src]])
            if src == "@r0":
                return bytes([base_a + 0x06])
            if src == "@r1":
                return bytes([base_a + 0x07])
            return bytes([base_a + 0x05, val(o[1]) & 0xFF])
        if m in ("orl", "anl", "xrl"):
            d = val(o[0]) & 0xFF
            if src == "a":
                return bytes([base_a + 0x02, d])
            if o[1].startswith("#"):
                return bytes([base_a + 0x03, d, val(o[1]) & 0xFF])
    if m == "cjne":
        a0, a1, a2 = ol[0], o[1], o[2]
        if a0 == "a":
            if a1.startswith("#"):
                return bytes([0xB4, val(a1) & 0xFF, rel(a2, 3)])
            return bytes([0xB5, val(a1) & 0xFF, rel(a2, 3)])
        if a0 in REGS and a1.startswith("#"):
            return bytes([0xB8 + REGS[a0], val(a1) & 0xFF, rel(a2, 3)])
        if a0 == "@r0" and a1.startswith("#"):
            return bytes([0xB6, val(a1) & 0xFF, rel(a2, 3)])
        if a0 == "@r1" and a1.startswith("#"):
            return bytes([0xB7, val(a1) & 0xFF, rel(a2, 3)])

    raise ValueError(f"Unsupported instruction at 0x{pc:04X}: {mnem} {', '.join(ops)}")


def assemble(
    source: str,
    allowed_ranges: Tuple[Tuple[int, int], ...] = ((0x7000, 0x7FFE),),
) -> Tuple[Dict[int, int], Dict[str, int]]:
    """Assemble MCS-51 source into ``({address: byte}, {label: address})``."""
    parsed: List[Tuple[int, str, List[str]]] = []
    for lineno, raw in enumerate(source.splitlines(), 1):
        line = raw.split(";", 1)[0].strip()
        if not line:
            continue
        while ":" in line:
            lbl, rest = line.split(":", 1)
            lbl = lbl.strip()
            if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", lbl):
                raise ValueError(f"Line {lineno}: invalid label {lbl!r}")
            parsed.append((lineno, ".label", [lbl]))
            line = rest.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        mnem = parts[0]
        ops = [x.strip() for x in parts[1].split(",")] if len(parts) > 1 else []
        parsed.append((lineno, mnem, ops))

    labels: Dict[str, int] = {}
    for pass_num in (1, 2):
        pc = 0
        mem: Dict[int, int] = {}
        for lineno, mnem, ops in parsed:
            ml = mnem.lower()
            if ml == ".label":
                lbl = ops[0]
                if pass_num == 1:
                    if lbl in labels:
                        raise ValueError(f"Line {lineno}: duplicate label {lbl!r}")
                    labels[lbl] = pc
                continue
            if ml == ".org":
                pc = parse_num(ops[0], labels)
                continue
            if ml == ".db":
                bs = bytes(parse_num(x, labels) & 0xFF for x in ops)
            elif ml == ".equ":
                labels[ops[0]] = parse_num(ops[1], labels)
                continue
            else:
                try:
                    bs = assemble_instruction(mnem, ops, pc, labels, pass_num)
                except Exception as exc:
                    raise ValueError(f"Line {lineno} (0x{pc:04X}): {exc}") from exc
            if pass_num == 2:
                for i, b in enumerate(bs):
                    addr = pc + i
                    if not any(lo <= addr < hi for lo, hi in allowed_ranges):
                        raise ValueError(
                            f"Line {lineno}: byte at 0x{addr:04X} outside allowed ranges {allowed_ranges}"
                        )
                    if addr in mem:
                        raise ValueError(f"Line {lineno}: overlapping byte at 0x{addr:04X}")
                    mem[addr] = b
            pc += len(bs)
    return mem, labels
