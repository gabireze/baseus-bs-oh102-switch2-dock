"""Synthetic MCS-51 conformance vectors. No external images or device I/O."""
import pytest

from oh102_sw2.asm8051 import assemble
from oh102_sw2.sim8051 import Sim8051


START = 0x7000


def machine(source):
    memory, _ = assemble(f".org {START:#x}\n{source}\n")
    code = bytearray(0x8000)
    for address, value in memory.items():
        code[address] = value
    cpu = Sim8051(bytes(code))
    cpu.pc = START
    return cpu


@pytest.mark.parametrize("operand", ["#0x33", "0x35", "r7", "@r0", "@r1"])
@pytest.mark.parametrize("operation, result, carry", [
    ("add", 0xF6, 0), ("addc", 0xF7, 0), ("subb", 0x8F, 0),
    ("anl", 0x03, 1), ("orl", 0xF3, 1), ("xrl", 0xF0, 1),
])
def test_accumulator_sources(operation, result, carry, operand):
    cpu = machine(f"{operation} a, {operand}")
    cpu.psw = 0x08  # Bank 1. Bank 0 stays empty to catch incorrect register selection.
    cpu.iram[8:10] = bytes([0x40, 0x41])
    for addr in (15, 0x35, 0x40, 0x41):
        cpu.iram[addr] = 0x33
    cpu.acc = 0xC3
    cpu.carry = 1
    before = bytes(cpu.iram)
    cpu.step()
    assert (cpu.acc, cpu.carry) == (result, carry)
    assert cpu.iram == before
    assert cpu.pc == START + (2 if operand in ("#0x33", "0x35") else 1)


@pytest.mark.parametrize("instruction, initial, expected, flags", [
    ("add a, #1", 0x7F, 0x80, 0x44),   # auxiliary carry and signed overflow
    ("add a, #1", 0xFF, 0, 0xC0),      # unsigned carry
    ("subb a, #1", 0x80, 0x7F, 0x44),
    ("subb a, #1", 0, 0xFF, 0xC0),
])
def test_arithmetic_flags(instruction, initial, expected, flags):
    cpu = machine(instruction)
    cpu.acc = initial
    cpu.step()
    assert cpu.acc == expected
    assert cpu.psw & 0xC4 == flags


@pytest.mark.parametrize("instruction, opcode, result, carry", [
    ("nop", 0x00, 0x81, 0), ("rr a", 0x03, 0xC0, 0),
    ("rrc a", 0x13, 0x40, 1), ("rl a", 0x23, 0x03, 0),
    ("rlc a", 0x33, 0x02, 1), ("swap a", 0xC4, 0x18, 0),
    ("cpl a", 0xF4, 0x7E, 0), ("clr a", 0xE4, 0, 0),
    ("cpl c", 0xB3, 0x81, 1), ("setb c", 0xD3, 0x81, 1),
])
def test_single_byte_instructions(instruction, opcode, result, carry):
    cpu = machine(instruction)
    assert cpu.code[START] == opcode
    cpu.acc = 0x81
    cpu.step()
    assert (cpu.pc, cpu.acc, cpu.carry) == (START + 1, result, carry)


@pytest.mark.parametrize("operand, address", [
    ("a", 0xE0), ("r6", 6), ("0x30", 0x30), ("@r0", 0x40), ("@r1", 0x41),
])
def test_increment_decrement_wrap_without_changing_carry(operand, address):
    cpu = machine(f"inc {operand}\ndec {operand}")
    cpu.iram[:2] = bytes([0x40, 0x41])
    cpu.write_dir(address, 255)
    cpu.carry = 1
    cpu.step()
    assert cpu.read_dir(address) == 0 and cpu.carry == 1
    cpu.step()
    assert cpu.read_dir(address) == 255 and cpu.carry == 1


@pytest.mark.parametrize("operation, expected", [("anl", 0x20), ("orl", 0xFE), ("xrl", 0xDE)])
@pytest.mark.parametrize("source", ["a", "#0x3C"])
def test_direct_logic_preserves_accumulator(operation, expected, source):
    cpu = machine(f"{operation} 0x31, {source}")
    cpu.iram[0x31] = 0xE2
    cpu.acc = 0x3C
    cpu.step()
    assert (cpu.iram[0x31], cpu.acc) == (expected, 0x3C)


@pytest.mark.parametrize("reg", ["@r0", "@r1"])
def test_indirect_moves_keep_memory_spaces_separate(reg):
    cpu = machine(f"""
        mov {reg}, #0x51
        mov 0x32, {reg}
        mov {reg}, 0x33
        mov a, {reg}
        movx {reg}, a
        mov a, #0xBC
        mov {reg}, a
        movx a, {reg}
    """)
    cpu.iram[:2] = bytes([0x40, 0x40])
    cpu.iram[0x33] = 0x27
    for _ in range(8):
        cpu.step()
    assert (cpu.iram[0x32], cpu.iram[0x40]) == (0x51, 0xBC)
    assert (cpu.acc, cpu.xdata[0x40]) == (0x27, 0x27)


def test_register_direct_stack_and_forward_reference():
    cpu = machine("""
        .equ value, 0A5h
        mov 0x30, #value
        mov r3, 0x30
        mov 0x31, r3
        mov 0x32, 0x31
        push 0x32
        lcall clear
        pop 0xe0
        ret
    clear:
        clr a
        ret
    """)
    sp = cpu.sp
    cpu.call_func(START, max_steps=12)
    assert cpu.sp == sp
    assert cpu.acc == cpu.iram[3] == 0xA5
    assert cpu.iram[0x30:0x33] == b"\xa5" * 3


@pytest.mark.parametrize("bit", [0x03, 0xE4])
def test_test_and_clear_bit_branches_only_when_set(bit):
    cpu = machine(f"""
        setb {bit}
        mov c, {bit}
    check:
        jbc {bit}, check
        mov {bit}, c
        cpl {bit}
    """)
    cpu.step()
    cpu.step()
    assert cpu.carry == 1
    branch = cpu.pc
    cpu.step()
    assert cpu.pc == branch and cpu.read_bit(bit) == 0
    cpu.step()
    assert cpu.pc == branch + 3
    cpu.step()
    assert cpu.read_bit(bit) == 1
    cpu.step()
    assert cpu.read_bit(bit) == 0


@pytest.mark.parametrize("source", ["a, #5", "a, 0x30", "r3, #5", "@r0, #5", "@r1, #5"])
@pytest.mark.parametrize("value", [4, 5, 6])
def test_compare_and_branch_unsigned(source, value):
    cpu = machine(f"cjne {source}, target\nnop\ntarget: ret")
    cpu.iram[:2] = bytes([0x40, 0x40])
    cpu.iram[0x30] = 5
    cpu.iram[0x40] = cpu.iram[3] = cpu.acc = value
    cpu.step()
    assert cpu.carry == int(value < 5)
    assert cpu.pc == START + (3 if value == 5 else 4)


@pytest.mark.parametrize("operand, addr", [("r2", 2), ("0x31", 0x31)])
def test_counted_loop_uses_negative_offset(operand, addr):
    cpu = machine(f"again: inc a\ndjnz {operand}, again\nret")
    cpu.iram[addr] = 3
    assert cpu.call_func(START, max_steps=8) == 7
    assert (cpu.acc, cpu.iram[addr]) == (3, 0)


@pytest.mark.parametrize("op, a, b, low, high, overflow", [
    ("mul", 7, 3, 21, 0, False), ("mul", 255, 2, 254, 1, True),
    ("div", 23, 5, 4, 3, False),
])
def test_product_or_quotient_and_remainder(op, a, b, low, high, overflow):
    cpu = machine(f"{op} ab")
    cpu.acc, cpu.b_reg, cpu.carry = a, b, 1
    cpu.step()
    assert (cpu.acc, cpu.b_reg, cpu.carry) == (low, high, 0)
    assert bool(cpu.psw & 4) == overflow


def test_divide_by_zero_flags():
    cpu = machine("div ab")
    cpu.carry = 1
    cpu.step()
    assert cpu.carry == 0 and cpu.psw & 4


@pytest.mark.parametrize("source, message", [
    ("add r2, a", "Unsupported instruction"),
    ("anl 0x33, r2", "Unsupported instruction"),
    ("bad-label: nop", "invalid label"),
    ("x: nop\nx: nop", "duplicate label"),
    ("movx a, @r5", "Unsupported instruction"),
    ("movc a, @r1", "Unsupported instruction"),
    ("cjne r1, r2, target", "Unsupported instruction"),
])
def test_invalid_assembly(source, message):
    with pytest.raises(ValueError, match=message):
        machine(source)


def test_execution_limits():
    with pytest.raises(ValueError, match="Expected 32 KiB"):
        Sim8051(bytes(32767))
    with pytest.raises(RuntimeError, match="Execution exceeded"):
        machine("loop: sjmp loop").call_func(START, max_steps=5)
    with pytest.raises(NotImplementedError, match="Opcode 0xA5"):
        machine(".db 0xA5").step()


@pytest.mark.parametrize("base, opcode", [("pc", 0x83), ("dptr", 0x93)])
def test_code_lookup_uses_accumulator_offset(base, opcode):
    cpu = machine(f"movc a, @a+{base}\n.db 0x11, 0x22, 0x33")
    cpu.dptr = START + 2
    cpu.acc = 1
    assert cpu.code[START] == opcode
    cpu.step()
    assert cpu.acc == (0x22 if base == "pc" else 0x33)
    assert cpu.pc == START + 1
