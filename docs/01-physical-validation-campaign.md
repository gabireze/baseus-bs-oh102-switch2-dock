# 01 — Complete 7-Iteration Physical Validation Campaign

This document records the complete, unvarnished physical test campaign on the **Baseus BS-OH102 (StarJoy 8-in-1)** with **Nintendo Switch 2 (system `23.6.0`)** + **Samsung 4K HDR TV (`SAM7226`)** + **Windows 11**, including **every failure, every pivot, every exact hash/timing, and how each bug was isolated and solved**.

> **Evidence Rigor:** Observations are explicitly classified as **[Physical Evidence]**, **[Static Analysis]**, **[Simulation]**, or **[Hypothesis]**.

---

## 1. Physical Test Bench

- **Hub:** Baseus BS-OH102 (StarJoy 8-in-1), `VL822 REV_06D4`, `VL103 138.81.2.38`, `Puya P25Q40H` (`512 KiB` SPI), Realtek `"Dp1.4"` (HW `0x30`, FW `2.0`), ASIX `AX88179A`, Terminus `1A40:0101`.
- **Console:** Nintendo Switch 2, **bottom USB-C port**, system software **`23.6.0`**, **VRR disabled**.
- **Display:** Samsung 4K HDR TV (`SAM7226`) with **Input Signal Plus** enabled on the HDMI input.
- **Power Adapters Tested:**
  1. **Baseus 100 W GaN (`CCXFK100CE`)** + 240 W USB-C cable
  2. **Official Nintendo Switch 2 AC adapter**
- **Flashing & Telemetry Host:** Windows 11 Pro for Workstations (`10.0.26300`), NVIDIA RTX 3060 Laptop GPU (`driver 621.01`), native `winusb.dll` over `USB\VID_2109&PID_8818` (zero extra drivers, zero external SPI clip).

---

## 2. Complete Timeline of All 7 Physical Flash Iterations

Every single flash passed all 8× `4 KiB` sectors on **attempt #1 (`attempts = 1`)**, with `JEDEC = 85601385`, `SR1 = 0x00`, `SR2 = 0x00`, `VL822` (`0x00000–0x1FFFF`) 100% untouched, `FW2` (`0x28000–0x2FFFF`) holding verified stock `138.81.2.38` (`CRC 0x6111`), and full `512 KiB` post-flash audit `ALL_CHECKS_PASSED = true`.

| # | `FW1` Firmware Flashed | `CRC-16/USB` | `FW1` `SHA-256` (12 hex) | Full `512 KiB` `SHA-256` (12 hex) | Flash / Audit Time | Physical Result on Switch 2 (`23.6.0`) & Windows | Root-Cause Diagnosis |
|---:|---|---|---|---|---:|---|---|
| 1 | **`V6-5W` (Plan A)** *(pre-`DR_SWAP` probe + dynamic 15 V re-offer)* | `0x214A` | `84d3d4f58c66` | `e512efd3173f` | `2.52 s` / `2.98 s` *(+`2.37 s` `FW2`)* | **Windows:** Cold boot OK, all 5 USB devices OK, `3840×2160 @ 59.94 Hz YCbCr 4:2:2 10-bit HDR10` OK (after switching off initial DCI `4096×2160`). **Switch 2 (Baseus 100 W):** Charged console, console screen stayed ON, no TV signal. | Initial suspect: stock 18 W initial reserve (`15 V / 1.80 A`). Real causes later proven: Sink-first DRP race (`0x18FB`) + pre-`DR_SWAP` probe. |
| 2 | **`V6-5W-PlanB` (Plan B)** *(pre-`DR_SWAP` probe + immediate 5 W reserve on 15 V)* | `0x70E5` | `3de960052551` | `6aead4331fa6` | `2.71 s` / `3.19 s` | **Switch 2 (BOTH Baseus 100 W AND Official Nintendo charger):** Charged on both chargers, console screen stayed ON, no TV signal. | **Eliminated both charger and initial 18 W vs 5 W power reserve** as the blocker. |
| 3 | **`V7-Diag-SW2`** *(diagnostic: removed pre-`DR_SWAP` probe; kept Sink/Windows solo 100% stock)* | `0xFFD0` | `5af0e7b539d2` | `cd416a9a24fc` | `2.55 s` / `2.96 s` | **FIRST TV VIDEO + AUDIO + CONTROL ON SWITCH 2 `23.6.0`!** Worked once after ~5 s, then failed ~4–5 consecutive replugs (charged only). | **Physically proved** `057E:2062`, `057E+FF01`, `0x02=0003006E`, all 6 VDM stages, and Realtek `"Dp1.4"` work on `23.6.0`! Disassembly revealed `0x18FB` Sink-first DRP race. |
| 4 | **`V7-Dual`** *(0 ms `VID==0x057E` probe + `s2_policy` at `0x18FB`)* | `0x1BDA` | `0d2a7dd7d70d` | `d7b21b26f416` | `2.73 s` / `3.27 s` | **Switch 2 (both chargers):** 0 successes — charged only, console screen never blanked, no TV signal. | Changed 2 variables together (`s2_policy` + 0 ms probe). Triggered binary-search isolation of `s2_policy` alone. |
| 5 | **`V7-Diag-SF`** *(`V7-Diag-SW2` + ONLY `s2_policy` at `0x18FB`, no probe)* | `0x1F3F` | `6adbdd4c3648` | `8cc9ba8a6f4f` | `2.84 s` / `3.09 s` | **6/6 CONSECUTIVE SUCCESSES** (3/3 Baseus 100 W + 3/3 Official Nintendo charger)! Native **4K (`2160p`)**, **HDR10 configured with no visible color wash-out**, Sleep → Wake while docked OK on 1st try! After testing plug-while-locked, subsequent hot replugs blanked Switch 2 screen (authentication OK on every attempt) with no TV signal until locking & unlocking once. | **Double proof:** (a) `s2_policy` removed the DRP race in every attempt observed (6/6); (b) `V7-Dual` failed solely due to the pre-`DR_SWAP` probe; (c) hot replugs missed `DP Attention 0x9A` (HPD High). |
| 6 | **`V7-SF-HPD`** *(`V7-Diag-SF` + `0x23(0)` arming HPD pump on every attach)* | `0xE6C5` | `910fd7b51d2d` | `d319798a59eb` | `2.59 s` / `2.88 s` | **1st cold plug unlocked OK;** hot replug blanked Switch 2 screen but still required lock → unlock to light TV. | **Breakthrough disassembly finding (`0x1451–0x1457`):** `0x3453` clears `XDATA[0x0070].7` on disconnect; `DP Configure` waits **`300 ms`** before `0x19AB` sets it; during those `300 ms`, `0x1457` silently clears `bit 0x1B` and drops `DP Attention 0x9A`! |
| 7 | **`V7-SF-HPD2`** *(active, released here)* | **`0x2076`** | **`e63a41098d48`** | **`6a3f65d15f54`** | `2.61 s` / `3.05 s` | **Scenarios 1, 2, and 3 passed on every attempt in the session** (1st plug, 2–3 consecutive hot replugs, and Sleep → Wake while docked; one unit, small manual sample). Direct 4K@60Hz HDR10 each time. **Scenario 4 (plug while locked):** 1st unlock no signal; 1 lock → unlock cycle while connected recovers immediately. | Fixed all 3 HPD root causes: `dp_status_hook` (`0x0F46 → 0x1A` Low), waiting for `XDATA[0x0070].7 == 1` + `bit 0x25 == 1` in `sw2_wake_hpd_pump`, and `0x1A → ~100 ms → 0x9A` pulse if already High. |

---

## 3. Operational Quirks Discovered During Testing **[Physical Evidence]**

1. **Windows DCI `4096×2160` initial pick:** On the very first Windows boot after flashing `V6-5W`, Windows/NVIDIA defaulted the TV to Cinema `4096×2160 @ 60 Hz YCbCr 4:2:0 8-bit` (HDR off + scaling artifacts). Switching resolution back to UHD `3840×2160` and re-enabling HDR immediately restored `3840×2160 @ 59.94 Hz YCbCr 4:2:2 10-bit HDR10` (`593.41 MHz`).
2. **Transient USB 2.0 descriptor error (`VID_0000&PID_0002`) when moving straight from Switch 2 + 100 W charger to Windows:** After unplugging the hub directly from a powered Switch 2 session and immediately plugging into Windows without discharging, the USB 3.0 branch (`2109:0822` + `0B95:1790`) enumerated while the USB 2.0 branch (`2109:2822` + `2109:8818`) failed descriptor request. **Fix:** Unplug **all cables** (host, PD-IN charger, HDMI) for **~10 seconds**, then plug the hub solo into Windows (flipping the USB-C plug 180° if needed). All 5 devices immediately return `OK`.
3. **Samsung TV *Input Signal Plus*:** Samsung 4K TVs only advertise `600 MHz` HDMI 2.0b and `BT.2020` in EDID when **Input Signal Plus** is enabled on the specific HDMI port. Without it, the TV caps itself to `300 MHz` / no BT.2020.

---

## 4. Current Verified Flash State of the Author's Hub

| SPI Flash Region (`Puya P25Q40H`, 512 KiB) | Content | `SHA-256` / `CRC` | Status |
|---|---|---|---|
| `0x00000–0x1FFFF` (128 KiB) | Stock `VL822 06D4` + header + factory block | Identical to original backup | **100% Untouched** |
| `0x20000–0x27FFF` (`FW1`, 32 KiB) | **`V7-SF-HPD2`** | `e63a4109...82a474d` · `CRC 0x2076` | **Active on Hub** |
| `0x28000–0x2FFFF` (`FW2`, 32 KiB) | Stock `VL103 138.81.2.38` | `fedf2a43...5e8fd56` · `CRC 0x6111` | **Verified Fallback** |
| `0x30000–0x7FFFF` (320 KiB) | Erased tail | `100% 0xFF` | **Verified** |
| Full `512 KiB` SPI image | `JEDEC 85601385`, `SR1=0x00`, `SR2=0x00` | `6a3f65d1...3a7494d` | **`ALL_CHECKS_PASSED = true`** |
