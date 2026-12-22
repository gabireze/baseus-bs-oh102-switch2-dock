"""Deterministic MCS-51 (8051) CPU + VL103 USB-PD TX/RX FIFO simulator."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List


@dataclass
class PdPacket:
    header: int
    vdos: List[int]
    raw_tx: bytes
    data_role_hw: int
    power_role: int
    sop_flag_bit40: int

    @property
    def msg_type(self) -> int:
        return self.header & 0x1F

    @property
    def spec_rev(self) -> int:
        return (self.header >> 6) & 0x03

    @property
    def ndo(self) -> int:
        return (self.header >> 12) & 0x07


class Sim8051:
    """Full MCS-51 CPU emulator with VL103 XDATA PD TX/RX FIFO modeling."""

    def __init__(self, code: bytes):
        if len(code) != 0x8000:
            raise ValueError(f"Expected 32 KiB (0x8000) CODE image, got {len(code)} bytes")
        self.code = bytearray(code)
        self.iram = bytearray(256)
        self.sfr = bytearray(128)
        self.xdata = bytearray(0x4000)
        self.pc = 0x0000
        self.steps = 0
        self.tx_packets: List[PdPacket] = []
        self.sfr[0x81 - 0x80] = 0x9B
        self.xdata[0x28D1] = 0x01

    @property
    def acc(self) -> int:
        return self.sfr[0xE0 - 0x80]

    @acc.setter
    def acc(self, v: int) -> None:
        v &= 0xFF
        self.sfr[0xE0 - 0x80] = v
        p = bin(v).count("1") & 1
        if p:
            self.sfr[0xD0 - 0x80] |= 1
        else:
            self.sfr[0xD0 - 0x80] &= ~1

    @property
    def b_reg(self) -> int:
        return self.sfr[0xF0 - 0x80]

    @b_reg.setter
    def b_reg(self, v: int) -> None:
        self.sfr[0xF0 - 0x80] = v & 0xFF

    @property
    def psw(self) -> int:
        return self.sfr[0xD0 - 0x80]

    @psw.setter
    def psw(self, v: int) -> None:
        self.sfr[0xD0 - 0x80] = v & 0xFF

    @property
    def carry(self) -> int:
        return (self.psw >> 7) & 1

    @carry.setter
    def carry(self, c: int) -> None:
        if c:
            self.sfr[0xD0 - 0x80] |= 0x80
        else:
            self.sfr[0xD0 - 0x80] &= ~0x80

    @property
    def sp(self) -> int:
        return self.sfr[0x81 - 0x80]

    @sp.setter
    def sp(self, v: int) -> None:
        self.sfr[0x81 - 0x80] = v & 0xFF

    @property
    def dptr(self) -> int:
        return (self.sfr[0x83 - 0x80] << 8) | self.sfr[0x82 - 0x80]

    @dptr.setter
    def dptr(self, v: int) -> None:
        self.sfr[0x82 - 0x80] = v & 0xFF
        self.sfr[0x83 - 0x80] = (v >> 8) & 0xFF

    def reg_addr(self, r: int) -> int:
        bank = (self.psw >> 3) & 0x03
        return bank * 8 + r

    def read_dir(self, addr: int) -> int:
        if addr < 0x80:
            return self.iram[addr]
        return self.sfr[addr - 0x80]

    def write_dir(self, addr: int, val: int) -> None:
        val &= 0xFF
        if addr < 0x80:
            self.iram[addr] = val
        elif addr == 0xE0:
            self.acc = val
        else:
            self.sfr[addr - 0x80] = val

    def read_bit(self, b: int) -> int:
        if b < 0x80:
            byte_addr = 0x20 + (b >> 3)
            return (self.iram[byte_addr] >> (b & 7)) & 1
        sfr_addr = b & 0xF8
        return (self.sfr[sfr_addr - 0x80] >> (b & 7)) & 1

    def write_bit(self, b: int, val: int) -> None:
        mask = 1 << (b & 7)
        if b < 0x80:
            byte_addr = 0x20 + (b >> 3)
            if val:
                self.iram[byte_addr] |= mask
            else:
                self.iram[byte_addr] &= ~mask
        else:
            sfr_addr = b & 0xF8
            if val:
                self.sfr[sfr_addr - 0x80] |= mask
            else:
                self.sfr[sfr_addr - 0x80] &= ~mask
            if sfr_addr == 0xE0:
                self.acc = self.sfr[0xE0 - 0x80]

    def push(self, val: int) -> None:
        self.sp = (self.sp + 1) & 0xFF
        self.iram[self.sp] = val & 0xFF

    def pop(self) -> int:
        v = self.iram[self.sp]
        self.sp = (self.sp - 1) & 0xFF
        return v

    def read_xdata(self, addr: int) -> int:
        return self.xdata[addr & 0x3FFF]

    def write_xdata(self, addr: int, val: int) -> None:
        addr &= 0x3FFF
        val &= 0xFF
        old = self.xdata[addr]
        self.xdata[addr] = val
        if addr == 0x103E and (val & 1) and not (old & 1):
            self._capture_tx_packet()
            self.xdata[0x103E] &= ~1
            self.xdata[0x28D1] |= 0x01
            self.iram[0x4B] |= 0x01

    def _capture_tx_packet(self) -> None:
        raw = bytes(self.xdata[0x1020:0x103E])
        hdr = raw[0] | (raw[1] << 8)
        ndo = (hdr >> 12) & 0x07
        vdos = []
        for i in range(ndo):
            off = 2 + i * 4
            v = raw[off] | (raw[off + 1] << 8) | (raw[off + 2] << 16) | (raw[off + 3] << 24)
            vdos.append(v)
        data_role = 1 if (self.iram[0x36] & 0x02) else 0
        power_role = 1 if (self.iram[0x36] & 0x01) else 0
        self.tx_packets.append(
            PdPacket(
                header=hdr,
                vdos=vdos,
                raw_tx=raw,
                data_role_hw=data_role,
                power_role=power_role,
                sop_flag_bit40=self.read_bit(0x40),
            )
        )

    def call_func(self, addr: int, max_steps: int = 50_000) -> int:
        sentinel = 0xFFFE
        self.push(sentinel & 0xFF)
        self.push((sentinel >> 8) & 0xFF)
        self.pc = addr
        start_steps = self.steps
        while self.pc != sentinel:
            if self.steps - start_steps > max_steps:
                raise RuntimeError(f"Execution exceeded {max_steps} steps at PC=0x{self.pc:04X}")
            self.step()
        return self.steps - start_steps

    @staticmethod
    def _s8(b: int) -> int:
        return b - 256 if b >= 128 else b

    def _add(self, a: int, b: int, cin: int = 0) -> int:
        res = a + b + cin
        self.carry = 1 if res > 0xFF else 0
        if ((a & 0xF) + (b & 0xF) + cin) > 0xF:
            self.sfr[0xD0 - 0x80] |= 0x40
        else:
            self.sfr[0xD0 - 0x80] &= ~0x40
        ov = (((a ^ res) & (b ^ res)) & 0x80) != 0
        if ov:
            self.sfr[0xD0 - 0x80] |= 0x04
        else:
            self.sfr[0xD0 - 0x80] &= ~0x04
        return res & 0xFF

    def _subb(self, a: int, b: int) -> int:
        cin = self.carry
        res = a - b - cin
        self.carry = 1 if res < 0 else 0
        if ((a & 0xF) - (b & 0xF) - cin) < 0:
            self.sfr[0xD0 - 0x80] |= 0x40
        else:
            self.sfr[0xD0 - 0x80] &= ~0x40
        ov = (((a ^ b) & (a ^ (res & 0xFF))) & 0x80) != 0
        if ov:
            self.sfr[0xD0 - 0x80] |= 0x04
        else:
            self.sfr[0xD0 - 0x80] &= ~0x04
        return res & 0xFF

    def step(self) -> None:
        self.steps += 1
        pc = self.pc
        op = self.code[pc]
        b1 = self.code[(pc + 1) & 0x7FFF]
        b2 = self.code[(pc + 2) & 0x7FFF]

        if op == 0x00:
            self.pc = pc + 1
        elif (op & 0x1F) == 0x01:
            nxt = pc + 2
            self.pc = (nxt & 0xF800) | ((op & 0xE0) << 3) | b1
        elif (op & 0x1F) == 0x11:
            nxt = pc + 2
            self.push(nxt & 0xFF)
            self.push((nxt >> 8) & 0xFF)
            self.pc = (nxt & 0xF800) | ((op & 0xE0) << 3) | b1
        elif op == 0x02:
            self.pc = (b1 << 8) | b2
        elif op == 0x12:
            nxt = pc + 3
            self.push(nxt & 0xFF)
            self.push((nxt >> 8) & 0xFF)
            self.pc = (b1 << 8) | b2
        elif op == 0x22 or op == 0x32:
            hi = self.pop()
            lo = self.pop()
            self.pc = (hi << 8) | lo
        elif op == 0x03:
            a = self.acc
            self.acc = ((a >> 1) | ((a & 1) << 7)) & 0xFF
            self.pc = pc + 1
        elif op == 0x13:
            a = self.acc
            c = self.carry
            self.carry = a & 1
            self.acc = ((a >> 1) | (c << 7)) & 0xFF
            self.pc = pc + 1
        elif op == 0x23:
            a = self.acc
            self.acc = ((a << 1) | (a >> 7)) & 0xFF
            self.pc = pc + 1
        elif op == 0x33:
            a = self.acc
            c = self.carry
            self.carry = (a >> 7) & 1
            self.acc = ((a << 1) | c) & 0xFF
            self.pc = pc + 1
        elif op == 0x04:
            self.acc = (self.acc + 1) & 0xFF
            self.pc = pc + 1
        elif op == 0x05:
            self.write_dir(b1, (self.read_dir(b1) + 1) & 0xFF)
            self.pc = pc + 2
        elif op in (0x06, 0x07):
            a = self.iram[self.reg_addr(op - 0x06)]
            self.iram[a] = (self.iram[a] + 1) & 0xFF
            self.pc = pc + 1
        elif 0x08 <= op <= 0x0F:
            ra = self.reg_addr(op - 0x08)
            self.iram[ra] = (self.iram[ra] + 1) & 0xFF
            self.pc = pc + 1
        elif op == 0x14:
            self.acc = (self.acc - 1) & 0xFF
            self.pc = pc + 1
        elif op == 0x15:
            self.write_dir(b1, (self.read_dir(b1) - 1) & 0xFF)
            self.pc = pc + 2
        elif op in (0x16, 0x17):
            a = self.iram[self.reg_addr(op - 0x16)]
            self.iram[a] = (self.iram[a] - 1) & 0xFF
            self.pc = pc + 1
        elif 0x18 <= op <= 0x1F:
            ra = self.reg_addr(op - 0x18)
            self.iram[ra] = (self.iram[ra] - 1) & 0xFF
            self.pc = pc + 1
        elif op == 0x10:
            if self.read_bit(b1):
                self.write_bit(b1, 0)
                self.pc = (pc + 3 + self._s8(b2)) & 0xFFFF
            else:
                self.pc = pc + 3
        elif op == 0x20:
            self.pc = ((pc + 3 + self._s8(b2)) & 0xFFFF) if self.read_bit(b1) else pc + 3
        elif op == 0x30:
            self.pc = ((pc + 3 + self._s8(b2)) & 0xFFFF) if not self.read_bit(b1) else pc + 3
        elif op == 0x40:
            self.pc = ((pc + 2 + self._s8(b1)) & 0xFFFF) if self.carry else pc + 2
        elif op == 0x50:
            self.pc = ((pc + 2 + self._s8(b1)) & 0xFFFF) if not self.carry else pc + 2
        elif op == 0x60:
            self.pc = ((pc + 2 + self._s8(b1)) & 0xFFFF) if self.acc == 0 else pc + 2
        elif op == 0x70:
            self.pc = ((pc + 2 + self._s8(b1)) & 0xFFFF) if self.acc != 0 else pc + 2
        elif op == 0x80:
            self.pc = (pc + 2 + self._s8(b1)) & 0xFFFF
        elif op == 0x73:
            self.pc = (self.dptr + self.acc) & 0xFFFF
        elif op == 0x24:
            self.acc = self._add(self.acc, b1)
            self.pc = pc + 2
        elif op == 0x25:
            self.acc = self._add(self.acc, self.read_dir(b1))
            self.pc = pc + 2
        elif op in (0x26, 0x27):
            self.acc = self._add(self.acc, self.iram[self.iram[self.reg_addr(op - 0x26)]])
            self.pc = pc + 1
        elif 0x28 <= op <= 0x2F:
            self.acc = self._add(self.acc, self.iram[self.reg_addr(op - 0x28)])
            self.pc = pc + 1
        elif op == 0x34:
            self.acc = self._add(self.acc, b1, self.carry)
            self.pc = pc + 2
        elif op == 0x35:
            self.acc = self._add(self.acc, self.read_dir(b1), self.carry)
            self.pc = pc + 2
        elif op in (0x36, 0x37):
            self.acc = self._add(self.acc, self.iram[self.iram[self.reg_addr(op - 0x36)]], self.carry)
            self.pc = pc + 1
        elif 0x38 <= op <= 0x3F:
            self.acc = self._add(self.acc, self.iram[self.reg_addr(op - 0x38)], self.carry)
            self.pc = pc + 1
        elif op == 0x94:
            self.acc = self._subb(self.acc, b1)
            self.pc = pc + 2
        elif op == 0x95:
            self.acc = self._subb(self.acc, self.read_dir(b1))
            self.pc = pc + 2
        elif op in (0x96, 0x97):
            self.acc = self._subb(self.acc, self.iram[self.iram[self.reg_addr(op - 0x96)]])
            self.pc = pc + 1
        elif 0x98 <= op <= 0x9F:
            self.acc = self._subb(self.acc, self.iram[self.reg_addr(op - 0x98)])
            self.pc = pc + 1
        elif op == 0x42:
            self.write_dir(b1, self.read_dir(b1) | self.acc)
            self.pc = pc + 2
        elif op == 0x43:
            self.write_dir(b1, self.read_dir(b1) | b2)
            self.pc = pc + 3
        elif op == 0x44:
            self.acc = self.acc | b1
            self.pc = pc + 2
        elif op == 0x45:
            self.acc = self.acc | self.read_dir(b1)
            self.pc = pc + 2
        elif op in (0x46, 0x47):
            self.acc = self.acc | self.iram[self.iram[self.reg_addr(op - 0x46)]]
            self.pc = pc + 1
        elif 0x48 <= op <= 0x4F:
            self.acc = self.acc | self.iram[self.reg_addr(op - 0x48)]
            self.pc = pc + 1
        elif op == 0x52:
            self.write_dir(b1, self.read_dir(b1) & self.acc)
            self.pc = pc + 2
        elif op == 0x53:
            self.write_dir(b1, self.read_dir(b1) & b2)
            self.pc = pc + 3
        elif op == 0x54:
            self.acc = self.acc & b1
            self.pc = pc + 2
        elif op == 0x55:
            self.acc = self.acc & self.read_dir(b1)
            self.pc = pc + 2
        elif op in (0x56, 0x57):
            self.acc = self.acc & self.iram[self.iram[self.reg_addr(op - 0x56)]]
            self.pc = pc + 1
        elif 0x58 <= op <= 0x5F:
            self.acc = self.acc & self.iram[self.reg_addr(op - 0x58)]
            self.pc = pc + 1
        elif op == 0x62:
            self.write_dir(b1, self.read_dir(b1) ^ self.acc)
            self.pc = pc + 2
        elif op == 0x63:
            self.write_dir(b1, self.read_dir(b1) ^ b2)
            self.pc = pc + 3
        elif op == 0x64:
            self.acc = self.acc ^ b1
            self.pc = pc + 2
        elif op == 0x65:
            self.acc = self.acc ^ self.read_dir(b1)
            self.pc = pc + 2
        elif op in (0x66, 0x67):
            self.acc = self.acc ^ self.iram[self.iram[self.reg_addr(op - 0x66)]]
            self.pc = pc + 1
        elif 0x68 <= op <= 0x6F:
            self.acc = self.acc ^ self.iram[self.reg_addr(op - 0x68)]
            self.pc = pc + 1
        elif op == 0x72:
            self.carry = self.carry | self.read_bit(b1)
            self.pc = pc + 2
        elif op == 0x82:
            self.carry = self.carry & self.read_bit(b1)
            self.pc = pc + 2
        elif op == 0xA0:
            self.carry = self.carry | (1 ^ self.read_bit(b1))
            self.pc = pc + 2
        elif op == 0xB0:
            self.carry = self.carry & (1 ^ self.read_bit(b1))
            self.pc = pc + 2
        elif op == 0xA2:
            self.carry = self.read_bit(b1)
            self.pc = pc + 2
        elif op == 0x92:
            self.write_bit(b1, self.carry)
            self.pc = pc + 2
        elif op == 0xC2:
            self.write_bit(b1, 0)
            self.pc = pc + 2
        elif op == 0xC3:
            self.carry = 0
            self.pc = pc + 1
        elif op == 0xD2:
            self.write_bit(b1, 1)
            self.pc = pc + 2
        elif op == 0xD3:
            self.carry = 1
            self.pc = pc + 1
        elif op == 0xB2:
            self.write_bit(b1, 1 ^ self.read_bit(b1))
            self.pc = pc + 2
        elif op == 0xB3:
            self.carry = 1 ^ self.carry
            self.pc = pc + 1
        elif op == 0x74:
            self.acc = b1
            self.pc = pc + 2
        elif op == 0x75:
            self.write_dir(b1, b2)
            self.pc = pc + 3
        elif op in (0x76, 0x77):
            self.iram[self.iram[self.reg_addr(op - 0x76)]] = b1
            self.pc = pc + 2
        elif 0x78 <= op <= 0x7F:
            self.iram[self.reg_addr(op - 0x78)] = b1
            self.pc = pc + 2
        elif op == 0x85:
            self.write_dir(b2, self.read_dir(b1))
            self.pc = pc + 3
        elif op in (0x86, 0x87):
            self.write_dir(b1, self.iram[self.iram[self.reg_addr(op - 0x86)]])
            self.pc = pc + 2
        elif 0x88 <= op <= 0x8F:
            self.write_dir(b1, self.iram[self.reg_addr(op - 0x88)])
            self.pc = pc + 2
        elif op == 0x90:
            self.dptr = (b1 << 8) | b2
            self.pc = pc + 3
        elif op == 0xA3:
            self.dptr = (self.dptr + 1) & 0xFFFF
            self.pc = pc + 1
        elif op == 0xA4:
            p = self.acc * self.b_reg
            self.acc = p & 0xFF
            self.b_reg = (p >> 8) & 0xFF
            self.carry = 0
            if p > 0xFF:
                self.sfr[0xD0 - 0x80] |= 0x04
            else:
                self.sfr[0xD0 - 0x80] &= ~0x04
            self.pc = pc + 1
        elif op == 0x84:
            if self.b_reg == 0:
                self.sfr[0xD0 - 0x80] |= 0x04
            else:
                q, r = divmod(self.acc, self.b_reg)
                self.acc = q
                self.b_reg = r
                self.sfr[0xD0 - 0x80] &= ~0x04
            self.carry = 0
            self.pc = pc + 1
        elif op in (0xA6, 0xA7):
            self.iram[self.iram[self.reg_addr(op - 0xA6)]] = self.read_dir(b1)
            self.pc = pc + 2
        elif 0xA8 <= op <= 0xAF:
            self.iram[self.reg_addr(op - 0xA8)] = self.read_dir(b1)
            self.pc = pc + 2
        elif op == 0x83:
            self.acc = self.code[(pc + 1 + self.acc) & 0x7FFF]
            self.pc = pc + 1
        elif op == 0x93:
            self.acc = self.code[(self.dptr + self.acc) & 0x7FFF]
            self.pc = pc + 1
        elif op == 0xE0:
            self.acc = self.read_xdata(self.dptr)
            self.pc = pc + 1
        elif op == 0xF0:
            self.write_xdata(self.dptr, self.acc)
            self.pc = pc + 1
        elif op in (0xE2, 0xE3):
            self.acc = self.read_xdata(self.iram[self.reg_addr(op - 0xE2)])
            self.pc = pc + 1
        elif op in (0xF2, 0xF3):
            self.write_xdata(self.iram[self.reg_addr(op - 0xF2)], self.acc)
            self.pc = pc + 1
        elif op == 0xE4:
            self.acc = 0
            self.pc = pc + 1
        elif op == 0xF4:
            self.acc = (~self.acc) & 0xFF
            self.pc = pc + 1
        elif op == 0xE5:
            self.acc = self.read_dir(b1)
            self.pc = pc + 2
        elif op in (0xE6, 0xE7):
            self.acc = self.iram[self.iram[self.reg_addr(op - 0xE6)]]
            self.pc = pc + 1
        elif 0xE8 <= op <= 0xEF:
            self.acc = self.iram[self.reg_addr(op - 0xE8)]
            self.pc = pc + 1
        elif op == 0xF5:
            self.write_dir(b1, self.acc)
            self.pc = pc + 2
        elif op in (0xF6, 0xF7):
            self.iram[self.iram[self.reg_addr(op - 0xF6)]] = self.acc
            self.pc = pc + 1
        elif 0xF8 <= op <= 0xFF:
            self.iram[self.reg_addr(op - 0xF8)] = self.acc
            self.pc = pc + 1
        elif op == 0xC0:
            self.push(self.read_dir(b1))
            self.pc = pc + 2
        elif op == 0xD0:
            self.write_dir(b1, self.pop())
            self.pc = pc + 2
        elif op == 0xC4:
            a = self.acc
            self.acc = ((a >> 4) | (a << 4)) & 0xFF
            self.pc = pc + 1
        elif op == 0xC5:
            t = self.acc
            self.acc = self.read_dir(b1)
            self.write_dir(b1, t)
            self.pc = pc + 2
        elif op in (0xC6, 0xC7):
            ia = self.iram[self.reg_addr(op - 0xC6)]
            t = self.acc
            self.acc = self.iram[ia]
            self.iram[ia] = t
            self.pc = pc + 1
        elif 0xC8 <= op <= 0xCF:
            ra = self.reg_addr(op - 0xC8)
            t = self.acc
            self.acc = self.iram[ra]
            self.iram[ra] = t
            self.pc = pc + 1
        elif op == 0xB4:
            self.carry = 1 if self.acc < b1 else 0
            self.pc = ((pc + 3 + self._s8(b2)) & 0xFFFF) if self.acc != b1 else pc + 3
        elif op == 0xB5:
            v = self.read_dir(b1)
            self.carry = 1 if self.acc < v else 0
            self.pc = ((pc + 3 + self._s8(b2)) & 0xFFFF) if self.acc != v else pc + 3
        elif op in (0xB6, 0xB7):
            v = self.iram[self.iram[self.reg_addr(op - 0xB6)]]
            self.carry = 1 if v < b1 else 0
            self.pc = ((pc + 3 + self._s8(b2)) & 0xFFFF) if v != b1 else pc + 3
        elif 0xB8 <= op <= 0xBF:
            v = self.iram[self.reg_addr(op - 0xB8)]
            self.carry = 1 if v < b1 else 0
            self.pc = ((pc + 3 + self._s8(b2)) & 0xFFFF) if v != b1 else pc + 3
        elif op == 0xD5:
            v = (self.read_dir(b1) - 1) & 0xFF
            self.write_dir(b1, v)
            self.pc = ((pc + 3 + self._s8(b2)) & 0xFFFF) if v != 0 else pc + 3
        elif 0xD8 <= op <= 0xDF:
            ra = self.reg_addr(op - 0xD8)
            v = (self.iram[ra] - 1) & 0xFF
            self.iram[ra] = v
            self.pc = ((pc + 2 + self._s8(b1)) & 0xFFFF) if v != 0 else pc + 2
        else:
            raise NotImplementedError(f"Opcode 0x{op:02X} at PC=0x{pc:04X}")
