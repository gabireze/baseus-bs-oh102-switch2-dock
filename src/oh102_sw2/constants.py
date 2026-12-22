"""Hardware, SPI flash, and V7-SF-HPD2 firmware constants for Baseus BS-OH102 (Switch 2 dock)."""
from __future__ import annotations

# USB Identifiers observed on Baseus BS-OH102 (StarJoy 8-in-1, VL822 rev 06D4)
USB_VID_VLI = 0x2109
USB_PID_VL822_SS = 0x0822          # USB 3.2 Gen 2x1 SuperSpeed Hub (10 Gbps)
USB_PID_VL822_HS = 0x2822          # USB 2.0 High-Speed Hub (480 Mbps)
USB_PID_VL822_BILLBOARD = 0x8818   # Internal USB Billboard bridge (Port 5, Class 0x11)
USB_REV_VL822_TARGET = "06D4"

USB_VID_TERMINUS = 0x1A40
USB_PID_TERMINUS_HUB = 0x0101      # Auxiliary 4-port USB 2.0 hub
USB_VID_ASIX = 0x0B95
USB_PID_AX88179A = 0x1790          # Gigabit Ethernet (USB 3.0, CDC-NCM / vendor)

# Shared SPI NOR Flash (Puya P25Q40H, 4 Mbit = 512 KiB, 3.3 V)
SPI_FLASH_SIZE = 524_288           # 0x80000 bytes (512 KiB)
SPI_SECTOR_SIZE = 4_096            # 0x1000 bytes (4 KiB erase sector)
SPI_PAGE_CHUNK = 64                # 64-byte USB control-transfer chunk
EXPECTED_JEDEC_P25Q40H = bytes.fromhex("856013")

# SPI Flash memory map
VL822_REGION_START = 0x00000
VL822_REGION_END = 0x20000         # 128 KiB (VL822 code 0x02000..0x0A021 + factory 0x1F000..0x1F03F)
VL103_FW1_START = 0x20000
VL103_FW1_END = 0x28000            # 32 KiB active VL103 bank (FW1)
VL103_FW2_START = 0x28000
VL103_FW2_END = 0x30000            # 32 KiB dual-bank fallback VL103 bank (FW2)
SPI_TAIL_START = 0x30000
SPI_TAIL_END = 0x80000             # 320 KiB unused/erased tail (0xFF)

# Hard write boundaries for guarded VL103 bank operations (NEVER overlaps VL822!)
GUARDED_WRITE_LO = VL103_FW1_START
GUARDED_WRITE_HI = VL103_FW2_END

# VL103 8051 firmware image geometry
VL103_IMAGE_SIZE = 0x8000          # 32 KiB
VL103_CAVE_START = 0x7000
VL103_CAVE_END = 0x7FFE            # 0x7FFE..0x7FFF stores little-endian CRC-16/USB

# Stock reference digest for Baseus BS-OH102 VL103 138.81.2.38
# (Used strictly to guard user-supplied dumps; no vendor binaries are distributed here.)
STOCK_VL103_VERSION = "138.81.2.38"
STOCK_VL103_SHA256 = "fedf2a43c9cf8b8dfbad6e773d9af59e6a5ff7417d53ce0b260d94f615e8fd56"
STOCK_VL103_CRC16_USB = 0x6111

# Hardware-validated Switch 2 (23.6.0) 4K@60Hz HDR10 target digest (V7-SF-HPD2)
V7_SF_HPD2_VERSION = "v7-sf-hpd2"
V7_SF_HPD2_SHA256 = "e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d"
V7_SF_HPD2_CRC16_USB = 0x2076
