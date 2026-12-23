"""Bounded differential check using only generated arithmetic instructions."""
from oh102_sw2.asm8051 import assemble
from oh102_sw2.sim8051 import Sim8051


def check_arithmetic(data: bytes) -> None:
    # Each pair selects one supported immediate operation and its byte operand.
    ops = ("add", "anl", "orl", "xrl")
    expected = data[0] if data else 0
    lines = [".org 0x7000", f"mov a, #{expected}"]
    for kind, value in zip(data[1:17:2], data[2:17:2]):
        op = ops[kind % 4]
        lines.append(f"{op} a, #{value}")
        if op == "add":
            expected = (expected + value) & 255
        elif op == "anl":
            expected &= value
        elif op == "orl":
            expected |= value
        else:
            expected ^= value

    memory, _ = assemble("\n".join(lines))
    code = bytearray(32768)
    for address, value in memory.items():
        code[address] = value
    cpu = Sim8051(bytes(code))
    cpu.pc = 0x7000
    count = len(lines) - 1
    for _ in range(count):
        cpu.step()
    if (cpu.acc, cpu.pc) != (expected, 0x7000 + 2 * count):
        raise AssertionError(f"Incorrect accumulator or PC for {data.hex()}")
