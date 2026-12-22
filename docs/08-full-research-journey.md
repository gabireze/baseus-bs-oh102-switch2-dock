# 08 — The Complete Research Journey (From Black Box to 4K@60Hz HDR10)

This document condenses the full multi-stage reverse-engineering trajectory behind `V7-SF-HPD2` — including **all dead ends, rejected hypotheses, offline prototypes (`V1` through `V7`), Linux/Windows measurements, and safety discoveries** — so other researchers do not have to repeat the same work from scratch.

---

## Phase 1 — Zero-Driver SPI Extraction Over Windows `WinUSB`

**Goal:** Dump the entire `512 KiB` external SPI NOR flash (`Puya P25Q40H`) from the Baseus BS-OH102 **without opening the enclosure, without installing kernel drivers, and without writing a single byte**.

1. **Dead end #1 — Direct WSL/USB passthrough & vendor filter driver (`vl810filter.sys`):** Static analysis of VIA Labs' `HUBIspTool` and `vl810filter.sys` (never installed or executed) revealed that VIA hub utilities communicate over USB vendor control requests — and that the `VL822`'s internal **USB Billboard device (`2109:8818`, Port 5)** already binds to Windows' inbox `WINUSB` driver!
2. **Static analysis of comparative `VL822` firmwares (`0984` vs `06D4`):** Confirmed that the `0xC0/0xC1` (`JEDEC 0x9F`, `RDSR 0x05`, `RDSR2 0x35`) and `0xC0/0xC4` (`READ 0x03`, 64-byte chunks) control transfers work purely in read-only mode on `VL822 REV_06D4`.
3. **Breakthrough #1 — Full `512 KiB` double-read factory backup:** Verified `JEDEC = 85 60 13 85` (`Puya P25Q40H`), `SR1 = 0x00`, `SR2 = 0x00`, and two bit-for-bit identical `524,288`-byte dumps:
   - `0x00000–0x1FFFF`: `VL822 06D4` + header + factory block (`0x1F000–0x1F03F`).
   - `0x20000–0x27FFF`: `VL103` FW `138.81.2.38` (`32 KiB`, `CRC-16/USB = 0x6111`, erased code cave `0x7000–0x7FFD`).
   - `0x28000–0x7FFFF` (`352 KiB`): `100% 0xFF` — proving the Realtek DP-to-HDMI chip does **not** use this SPI flash, and that **`FW2` (`0x28000–0x2FFFF`) was completely free** for dual-bank contingency!

---

## Phase 2 — Dead-End Investigations (Saved for Future Researchers)

Before writing a single line of firmware, we systematically tested several attractive ideas via static analysis and ruled them out:

| Question Investigated | Static / Empirical Verdict | Why It Matters |
|---|---|---|
| Can `Get_Sink_Cap_Extended` identify Switch 2 before `Discover Identity`? | **No.** Timing/support in stock `VL103` does not provide a reliable pre-identity hook before Switch 2 queries the dock. | Focused effort on `Discover Identity` and Sink vs Source guards. |
| Does `VL103` keep USB-PD logs after disconnect, or expose a live RAM diagnostic bridge over Billboard `2109:8818`? | **No.** Stock `VL103 138.81.2.38` does not persist PD transcripts across detach, and no stock Billboard control transfer reads `VL103` XDATA (`0x1080`) live. | Confirmed that live CC traces require an external USB-PD analyzer (`CY4500` / `KM003C` / `FNB58`). |
| Can we build a self-healing `VL103` watchdog boot selector (`XDATA 0x000B` / `0x00F0`)? | **Not safely proven.** Comparing four VIA `VL103` firmwares showed reset/standby RAM retention cannot guarantee recovery from an early CRC-valid hang. | Replaced with **`FW2` dual-bank stock mirroring (`fwupd#2940`)** + explicit `CH341A 3.3 V` hardware recovery guidance. |
| Is `VL822` Billboard (`2109:8818`, Port 5 `0x7640`/`0x764A`/`0x60A2`) guaranteed to survive a `VL103` cold-boot deadlock? | **Conditionally yes in simulation, NOT electrically proven on PCB.** `VL822` does not execute `VL103` code to serve Billboard, but without a Baseus PCB schematic, `RESET#` / 3.3 V rail / SPI bus arbitration during a `VL103` hang remain unmeasured. | Treated `2109:8818` as conditional and documented `CH341A 3.3 V + SOIC-8` as a USB-independent recovery path (still subject to PCB and SPI flash electrical integrity). |

---

## Phase 3 — Offline 8051 Prototype Evolution (`V1` → `V6-5W-PlanB`)

To verify every 8051 instruction offline before ever touching hardware, we built our own zero-dependency two-pass assembler (`asm8051.py`) and instruction-accurate CPU + VL103 PD TX/RX simulator (`sim8051.py`), running **290+ offline simulation tests** across iterations:

- **`V1`–`V3` (Early Dual-Profile & Arbitration):** Explored `SinkTxNG` (`0x691F`) and reducing the critical window before `XDATA[0x103E]` TX strobe.
- **`V4` / `V4-5W`:** Added `15.0 V / 2.67 A` (`5.0 W` reserve instead of stock `18.0 W` reserve) and full 6-stage Switch 2 VDM responder (`0x01`, `0x02 = 0003006E`, `0x04`, `0x06`, `0x20`, `0x23`, `0x29`, `0x41`, `0x44`, `0x49`, `0x51`, `0x131`).
- **`V5-5W` / `V5-5W-PlanB`:** Added unified control-message probe guard (`0x1376`), 22 PC/Mac compatibility cases, and tightened `probe_commit` to 5 residual instruction boundaries.
- **`V6-5W` (Plan A) & `V6-5W-PlanB` (Plan B):** After auditing `theofficialgman/switch2-hub-patcher` PR #2 and `sap6/s2dock`, added:
  - Sleep/Wake HPD handling (`0x23(1)` → `0x1A`, `0x23(0)` or 3rd `0x20` → `0x9A`) mapped to Baseus's exact native HPD bits (**`bit 0x1B`** and **`bit 0x21`** — different from Cable Matters' `0x1C` / `0x22`!).
  - Flexible `15.0 V >= 2.60 A` power floor + bus-powered Sink (`0x36.0 == 0`) stock identity guard.

---

## Phase 4 — Passive Linux Live & Windows 11 Video/HDR10 Proof

Before flashing anything, we needed to prove whether the Baseus's unknown DP-to-HDMI chip could even handle **4K@60Hz 10-bit HDR10 + LPCM 5.1**:

1. **Linux Live (`Ubuntu 26.04.1 LTS`, kernel `7.0.0-30-generic`):**
   - Initially booting with `nomodeset` hid `/dev/drm_dp_aux*`; booting normally with `nouveau` exposed DPCD and revealed **Realtek (`00:E0:4C`, `"Dp1.4"`, HW `0x30`, FW `2.0`)**, `HBR3 × 2 lanes`, `HDMI 2.0b 600 MHz`, `VSC_SDP_EXT_FOR_COLORIMETRY = 1`, **HDCP 1.4 + 2.2/2.3 Repeater**, **LPCM 5.1 192 kHz/24-bit** via ELD, and `vrr_range = 0`.
   - Discovered that Samsung TVs require **Input Signal Plus** enabled on the HDMI port to advertise `600 MHz` and `BT.2020`.
2. **Windows 11 + NVIDIA `621.01`:**
   - Proved live **`3840×2160 @ 59.94 Hz` (`593.41 MHz`), `YCbCr 4:2:2`, `10 bpc`, `HDR10 PQ / BT.2020`** (`11.87 Gbps` within `12.96 Gbps` 2-lane HBR3 budget) with active HDR badge on the TV, normal non-washed-out colors, `LPCM 5.1`, and all 5 USB devices running simultaneously.

---

## Phase 5 — Non-Destructive SPI Canary Proof (`0x07F000`)

Before touching `FW1` or `FW2`, we validated the entire WinUSB write/erase path inside the completely empty `4 KiB` sector at **`0x07F000–0x07FFFF`**:
- `WREN (0x06)` → `SR1 = 0x02` (`0.29 ms`)
- `Page Program 64 B (0x02)` → `2.62 ms` (64/64 readback match, zero bleed to `0x07F040`)
- `Sector Erase 4 KiB (0x20)` → `18.89 ms` (4,096/4,096 bytes back to `0xFF`)
- Full `512 KiB` readback (`3.28 s`): **100% bit-for-bit identical to the factory backup**.

---

## Phase 6 — The 7-Iteration Physical Switch 2 (`23.6.0`) Campaign → `V7-SF-HPD2`

With `FW2` (`0x28000–0x2FFFF`) mirrored with verified stock `138.81.2.38`, seven rapid physical iterations isolated and fixed every real-world Switch 2 (`23.6.0`) bug:

1. `V6-5W` & `V6-5W-PlanB` failed on both chargers → ruled out charger and power reserve.
2. `V7-Diag-SW2` (no pre-`DR_SWAP` probe) achieved **first TV video + audio on Switch 2 `23.6.0`**, but intermittently (~1/5) → led to discovering Baseus's **`0x18FB` Sink-first DRP race**.
3. `V7-Dual` (`s2_policy` + 0 ms probe) failed 0/N while **`V7-Diag-SF`** (`s2_policy` alone) went **6/6 consecutive successes** across both chargers with **normal-color 4K@60Hz HDR10** → binary-search proved the pre-`DR_SWAP` probe was the blocker!
4. `V7-SF-HPD` still needed lock→unlock on hot replugs → disassembly uncovered **`0x1451–0x1457` silently clearing `bit 0x1B` while `XDATA[0x0070].7 == 0` during the first `300 ms` after `DP Configure`**.
5. **`V7-SF-HPD2` (`CRC 0x2076`)** added `dp_status_hook` (`0x0F46 → 0x1A` Low) + waiting for `XDATA[0x0070].7 == 1` & `bit 0x25 == 1` in `sw2_wake_hpd_pump` → **Scenarios 1, 2, and 3 worked directly in 4K@60Hz HDR10 on every attempt observed (single unit).**
