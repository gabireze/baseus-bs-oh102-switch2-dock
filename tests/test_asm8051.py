"""Unit tests for the built-in two-pass MCS-51 assembler."""
from __future__ import annotations

import pytest

from oh102_sw2.asm8051 import assemble


def test_basic_instructions_and_bounds():
    mem, labels = assemble(".org 0x7000\nstart:\nclr a\nmov dptr, #0x2be2\nmovx @dptr, a\nret\n")
    assert labels["start"] == 0x7000
    assert bytes(mem[a] for a in range(0x7000, 0x7006)) == bytes([0xE4, 0x90, 0x2B, 0xE2, 0xF0, 0x22])

    with pytest.raises(ValueError, match="outside allowed ranges"):
        assemble(".org 0x6FFF\nnop\n", allowed_ranges=((0x7000, 0x7FFE),))


def test_rejects_overlap_and_bad_branch():
    with pytest.raises(ValueError, match="overlapping byte"):
        assemble(".org 0x7000\nljmp 0x1234\n.org 0x7001\nnop\n")
    with pytest.raises(ValueError, match="Relative branch out of range"):
        assemble(".org 0x7000\nsjmp far\n.org 0x7200\nfar:\nret\n")
