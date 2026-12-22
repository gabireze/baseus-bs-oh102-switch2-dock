"""Unit tests for Sim8051 CPU and VL103 TX FIFO capture."""
from __future__ import annotations

from oh102_sw2.asm8051 import assemble
from oh102_sw2.sim8051 import Sim8051


def test_sim8051_tx_fifo_and_mul():
    src = """
    .org 0x7000
    entry:
        mov a, #20
        mov 0xf0, #3
        mul ab
        clr c
        rrc a
        mov dptr, #0x1020
        movx @dptr, a
        mov dptr, #0x103e
        mov a, #0x01
        movx @dptr, a
        ret
    """
    mem, _ = assemble(src)
    code = bytearray(0x8000)
    for k, v in mem.items():
        code[k] = v
    sim = Sim8051(bytes(code))
    sim.iram[0x36] = 0x01
    sim.call_func(0x7000)
    assert len(sim.tx_packets) == 1
    assert sim.xdata[0x1020] == 30
