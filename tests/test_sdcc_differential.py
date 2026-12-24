"""Differential verification of custom asm8051 & Sim8051 against SDCC (sdas8051 + sdld) and uCsim (s51).

Runs automatically when SDCC (`sdas8051`, `sdld`) and uCsim (`s51`) are installed
(including Ubuntu CI where `REQUIRE_SDCC=1` enforces execution). Skips cleanly on
environments without SDCC unless `REQUIRE_SDCC=1` is set.
"""
from __future__ import annotations

import os
import pathlib
import re
import shutil
import subprocess
import tempfile
from typing import Dict

import pytest

from oh102_sw2.asm8051 import assemble
from oh102_sw2.sim8051 import Sim8051

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
V7_ASM_PATH = REPO_ROOT / "firmware" / "vl103_138_81_2_38" / "baseus_v7_sf_hpd2.asm"

HAS_SDAS = bool(shutil.which("sdas8051") and shutil.which("sdld"))
S51_BIN = shutil.which("ucsim_51") or shutil.which("s51")
HAS_S51 = bool(S51_BIN)
REQUIRE_SDCC = os.environ.get("REQUIRE_SDCC", "").strip() in ("1", "true", "TRUE", "yes")


def _require_or_skip(tool_available: bool, name: str) -> None:
    if tool_available:
        return
    if REQUIRE_SDCC:
        pytest.fail(f"REQUIRE_SDCC=1 is set, but {name} is not available in PATH")
    pytest.skip(f"{name} not installed in this environment")


def _to_sdas_source(src: str, *, include_reset_jump: int | None = None) -> str:
    out = [".area CSEG (ABS, CODE)"]
    if include_reset_jump is not None:
        out.append(".org 0x0000")
        out.append(f"    ljmp 0x{include_reset_jump:04X}")
    for raw in src.splitlines():
        code = raw.split(";", 1)[0].strip()
        if not code:
            continue
        m_equ = re.match(r"^\.equ\s+([A-Za-z_][A-Za-z0-9_]*)\s*,\s*(.+)$", code, re.I)
        if m_equ:
            out.append(f"{m_equ.group(1)} = {m_equ.group(2)}")
            continue
        out.append(code)
    return "\n".join(out) + "\n"


def _parse_ihex(text: str) -> Dict[int, int]:
    mem: Dict[int, int] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith(":"):
            continue
        n = int(line[1:3], 16)
        addr = int(line[3:7], 16)
        rtype = int(line[7:9], 16)
        if rtype == 0:
            for i in range(n):
                mem[addr + i] = int(line[9 + 2 * i : 11 + 2 * i], 16)
        elif rtype == 1:
            break
    return mem


def _sdas_assemble(src: str, *, include_reset_jump: int | None = None) -> tuple[Dict[int, int], str]:
    with tempfile.TemporaryDirectory() as td:
        td_p = pathlib.Path(td)
        asm_p = td_p / "prog.asm"
        rel_p = td_p / "prog.rel"
        ihx_p = td_p / "prog.ihx"
        asm_p.write_text(_to_sdas_source(src, include_reset_jump=include_reset_jump), encoding="utf-8")
        subprocess.run(["sdas8051", "-o", str(rel_p), str(asm_p)], check=True, capture_output=True, text=True)
        subprocess.run(["sdld", "-i", str(ihx_p), str(rel_p)], check=True, capture_output=True, text=True)
        ihx_text = ihx_p.read_text(encoding="utf-8")
        return _parse_ihex(ihx_text), ihx_text


def _run_s51(ihx_text: str, stop_addr: int, iram_range: tuple[int, int], xram_range: tuple[int, int]) -> dict:
    with tempfile.TemporaryDirectory() as td:
        ihx_p = pathlib.Path(td) / "prog.ihx"
        ihx_p.write_text(ihx_text, encoding="utf-8")
        cmds = (
            f"break 0x{stop_addr:04x}\n"
            "run\n"
            "info reg\n"
            f"dump iram 0x{iram_range[0]:02x} 0x{iram_range[1]:02x}\n"
            f"dump xram 0x{xram_range[0]:04x} 0x{xram_range[1]:04x}\n"
            "quit\n"
        )
        assert S51_BIN is not None
        res = subprocess.run(
            [S51_BIN, "-t", "8052", str(ihx_p)],
            input=cmds,
            text=True,
            capture_output=True,
            timeout=10,
            check=True,
        )
        out = res.stdout

    # Parse last info reg block
    acc_m = list(re.finditer(r"ACC=\s*0x([0-9a-fA-F]{2})", out))
    b_m = list(re.finditer(r"B=\s*0x([0-9a-fA-F]{2})", out))
    cy_m = list(re.finditer(r"CY=([01])", out))
    sp_m = list(re.finditer(r"SP\s+0x([0-9a-fA-F]{2})", out))
    dptr_m = list(re.finditer(r"DPTR=\s*0x([0-9a-fA-F]{4})", out))
    regs_m = list(re.finditer(r"R0 R1 R2 R3 R4 R5 R6 R7\s*\n\s*([0-9a-fA-F]{2}(?:\s+[0-9a-fA-F]{2}){7})", out))
    assert acc_m and b_m and cy_m and sp_m and dptr_m and regs_m, f"Failed to parse s51 output:\n{out}"

    def parse_dump(start_addr: int, count: int) -> list[int]:
        pat = rf"0x{start_addr:02x}\s+((?:[0-9a-fA-F]{{2}}\s+){{{count}}})" if start_addr < 0x100 else rf"0x{start_addr:04x}\s+((?:[0-9a-fA-F]{{2}}\s+){{{count}}})"
        matches = list(re.finditer(pat, out, re.I))
        assert matches, f"Failed to parse dump at 0x{start_addr:x} in:\n{out}"
        return [int(x, 16) for x in matches[-1].group(1).split()[:count]]

    return {
        "acc": int(acc_m[-1].group(1), 16),
        "b": int(b_m[-1].group(1), 16),
        "cy": int(cy_m[-1].group(1)),
        "sp": int(sp_m[-1].group(1), 16),
        "dptr": int(dptr_m[-1].group(1), 16),
        "regs": [int(x, 16) for x in regs_m[-1].group(1).split()],
        "iram": parse_dump(iram_range[0], iram_range[1] - iram_range[0] + 1),
        "xram": parse_dump(xram_range[0], xram_range[1] - xram_range[0] + 1),
    }


def _run_sim8051(mem: Dict[int, int], entry: int, stop_addr: int) -> Sim8051:
    rom = bytearray([0xFF] * 0x8000)
    for addr, b in mem.items():
        rom[addr] = b
    sim = Sim8051(bytes(rom))
    sim.pc = entry
    sim.sfr[0xD0 - 0x80] = 0x00  # PSW = 0
    for _ in range(5000):
        if sim.pc == stop_addr:
            break
        sim.step()
    assert sim.pc == stop_addr, f"Sim8051 did not reach 0x{stop_addr:04X} (ended at 0x{sim.pc:04X})"
    return sim


def test_sdas8051_exact_match_v7_sf_hpd2_firmware() -> None:
    """Every byte of the hardware-validated V7-SF-HPD2 assembly matches SDCC sdas8051."""
    _require_or_skip(HAS_SDAS, "sdas8051/sdld")
    src = V7_ASM_PATH.read_text(encoding="utf-8")
    ours, _ = assemble(src)
    theirs, _ = _sdas_assemble(src)
    assert len(ours) == 1907
    assert ours == theirs


def test_sdas8051_exact_match_all_supported_opcodes() -> None:
    """Differential assembly across every MCS-51 instruction family supported by asm8051."""
    _require_or_skip(HAS_SDAS, "sdas8051/sdld")
    torture_src = """
.org 0x7000
start:
    nop
    mov a, #0x5A
    mov r0, #0x30
    mov r1, #0x31
    mov r2, a
    mov 0x30, a
    mov 0x31, #0xA5
    mov 0x32, 0x31
    mov 0x33, r2
    mov 0x34, @r0
    mov 0x35, @r1
    mov @r0, a
    mov @r1, #0x77
    mov @r0, 0x31
    mov a, r2
    mov a, @r0
    mov a, @r1
    mov a, 0x31
    mov r3, 0x31
    mov dptr, #0x2BE2
    movx @dptr, a
    movx a, @dptr
    movx @r0, a
    movx a, @r0
    movx @r1, a
    movx a, @r1
    movc a, @a+dptr
    movc a, @a+pc
    add a, #0x11
    add a, r2
    add a, @r0
    add a, @r1
    add a, 0x30
    addc a, #0x01
    addc a, r3
    subb a, #0x02
    subb a, r2
    anl a, #0xF0
    anl 0x30, a
    anl 0x30, #0x0F
    orl a, #0x05
    orl 0x30, a
    orl 0x30, #0x80
    xrl a, #0xFF
    xrl 0x30, a
    xrl 0x30, #0x55
    inc a
    inc dptr
    inc r4
    inc @r0
    inc @r1
    inc 0x30
    dec a
    dec r4
    dec @r0
    dec @r1
    dec 0x30
    swap a
    rr a
    rrc a
    rl a
    rlc a
    cpl a
    cpl c
    cpl 0x20
    clr a
    clr c
    clr 0x20
    setb c
    setb 0x21
    mov c, 0x21
    mov 0x22, c
    mul ab
    div ab
    push 0xE0
    pop 0xF0
    jz target_a
    jnz target_a
    jc target_a
    jnc target_a
    jb 0x21, target_a
    jnb 0x20, target_a
    jbc 0x21, target_a
    cjne a, #0x00, target_a
    cjne a, 0x30, target_a
    cjne r5, #0x01, target_a
    cjne @r0, #0x02, target_a
    cjne @r1, #0x03, target_a
    djnz r6, target_a
    djnz 0x30, target_a
    sjmp target_a
target_a:
    lcall helper
    ljmp finish
helper:
    ret
    reti
finish:
    .db 0xDE, 0xAD, 0xBE, 0xEF
"""
    ours, _ = assemble(torture_src)
    theirs, _ = _sdas_assemble(torture_src)
    assert ours == theirs


def test_ucsim_s51_differential_alu_bitops_stack_and_xdata() -> None:
    """Compare Sim8051 registers, CY, IRAM, and XDATA against uCsim s51 on a real program."""
    _require_or_skip(HAS_SDAS and HAS_S51, "sdas8051/sdld/s51")
    prog = """
.org 0x7000
entry:
    mov 0x81, #0x60
    mov 0x27, #0x00
    mov r1, #0x00
    mov r3, #0x00
    mov r4, #0x00
    mov r5, #0x00
    mov r6, #0x00
    mov r7, #0x00
    mov a, #0x35
    add a, #0x4A
    mov 0x30, a
    mov dptr, #0x2BE2
    movx @dptr, a
    mov r0, #0x30
    mov a, @r0
    mov 0xF0, #0x03
    mul ab
    mov 0x31, a
    mov 0x32, 0xF0
    mov 0x33, 0x31
    orl 0x33, #0x02
    anl 0x33, #0x7F
    xrl 0x33, #0x15
    setb 0x3A
    jnb 0x3A, skip_bit
    mov 0x34, #0x99
skip_bit:
    mov r2, #0x04
    clr a
loop_sum:
    add a, r2
    djnz r2, loop_sum
    mov 0x35, a
    lcall sub_add
    mov 0x36, a
    mov dptr, #0x2BE3
    movx @dptr, a
    mov 0x37, #0x00
    cjne a, #0x1E, not_match
    mov 0x37, #0x55
not_match:
    sjmp done
sub_add:
    add a, #0x14
    ret
done:
    nop
"""
    mem, labels = assemble(prog)
    _, ihx_text = _sdas_assemble(prog, include_reset_jump=0x7000)

    sim = _run_sim8051(mem, entry=0x7000, stop_addr=labels["done"])
    s51 = _run_s51(ihx_text, stop_addr=labels["done"], iram_range=(0x30, 0x37), xram_range=(0x2BE2, 0x2BE3))

    assert sim.acc == s51["acc"]
    assert sim.sfr[0xF0 - 0x80] == s51["b"]
    assert ((sim.sfr[0xD0 - 0x80] >> 7) & 1) == s51["cy"]
    assert sim.sfr[0x81 - 0x80] == s51["sp"]
    assert ((sim.sfr[0x83 - 0x80] << 8) | sim.sfr[0x82 - 0x80]) == s51["dptr"]
    assert [sim.iram[i] for i in range(8)] == s51["regs"]
    assert [sim.iram[a] for a in range(0x30, 0x38)] == s51["iram"]
    assert [sim.xdata[a] for a in range(0x2BE2, 0x2BE4)] == s51["xram"]
    assert s51["iram"] == [0x7F, 0x7D, 0x01, 0x6A, 0x99, 0x0A, 0x1E, 0x55]
    assert s51["xram"] == [0x7F, 0x1E]


@pytest.mark.parametrize("instruction,initial,expected,carry", [
    ("addc a, #0x00", 255, 0, 1),
    ("subb a, #0x7F", 128, 0, 0),
    ("subb a, #0x00", 0, 255, 1),
    ("rrc a", 2, 129, 0),
    ("rlc a", 128, 1, 1),
])
def test_carry_boundaries_against_s51(instruction, initial, expected, carry):
    _require_or_skip(HAS_SDAS and HAS_S51, "sdas8051/sdld/s51")
    prog = f"""
.org 0x7000
    mov a, #0x{initial:02X}
    setb c
    {instruction}
    mov 0x30, a
    mov dptr, #0x2BE2
    movx @dptr, a
done:
    nop
"""
    mem, labels = assemble(prog)
    ref, ihx = _sdas_assemble(prog, include_reset_jump=0x7000)
    assert all(ref[addr] == value for addr, value in mem.items())
    sim = _run_sim8051(mem, 0x7000, labels["done"])
    oracle = _run_s51(ihx, labels["done"], (0x30, 0x37), (0x2BE2, 0x2BE3))
    assert sim.acc == oracle["acc"] == expected
    assert sim.carry == oracle["cy"] == carry
    assert sim.iram[0x30] == oracle["iram"][0] == expected
    assert sim.xdata[0x2BE2] == oracle["xram"][0] == expected
