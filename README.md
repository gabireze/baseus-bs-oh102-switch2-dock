<div align="center">

# Baseus BS-OH102 — Nintendo Switch 2 4K@60Hz HDR10 Dock Patcher & Research

**Hardware-validated `VL103` (`138.81.2.38`) 8051 firmware patcher (`V7-SF-HPD2`), full 7-iteration Switch 2 (`23.6.0`) test campaign, and guarded dual-bank WinUSB SPI toolkit that turns the Baseus BS-OH102 (StarJoy 8-in-1 USB-C Hub) into a working Nintendo Switch 2 4K@60Hz HDR10 TV dock — with NO video-chip SPI patch required.**

[![CI](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/actions/workflows/ci.yml/badge.svg)](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/gabireze/baseus-bs-oh102-switch2-dock?display_name=tag&sort=semver)](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/releases)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Zero Dependencies](https://img.shields.io/badge/runtime%20deps-0%20(no%20SDCC%20needed)-brightgreen)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/18636/badge)](https://www.bestpractices.dev/projects/18636)

[Validated Results](#validated-switch-2-2360-results) · [Supported Hardware](#supported-hardware-exact-revision-required) · [Quickstart](#quickstart-windows--offline-any-os) · [FAQ](#frequently-asked-questions-faq) · [Known Limits](#known-limitations--pending-tests) · [Other VL103 Hubs](docs/05-porting-to-other-vl103-hubs.md) · [Documentation](#documentation)

[![Sponsored by GitAds](https://gitads.dev/v1/ad-serve?source=gabireze%2Fbaseus-bs-oh102-switch2-dock%40github&report=1)](https://gitads.dev/v1/ad-track?source=gabireze%2Fbaseus-bs-oh102-switch2-dock%40github)

[![Report](https://gitads.dev/report-ad-flag.svg)](https://gitads.dev/report-ad?source=gabireze%2Fbaseus-bs-oh102-switch2-dock%40github "Report this sponsored post")

</div>

---

> [!IMPORTANT]
> **Independent Project · No Affiliation:** This is an independent, non-commercial interoperability research project. It is **not affiliated with, authorized, endorsed, or certified by** Nintendo, Baseus, VIA Labs, Realtek, ASIX, Puya, or Terminus. Product and company names are used only to identify compatible hardware. Nintendo Switch is a trademark of Nintendo.

> [!IMPORTANT]
> **Zero Proprietary Binaries & Companion Hardware Repo:** This repository contains **zero vendor firmware binaries** (`.bin`/`.rom`/`.cab`) and **zero vendor PDFs**. It builds the exact hardware-validated `V7-SF-HPD2` image (`CRC 0x2076`) deterministically from **a dump of your own hub** using our built-in zero-dependency 8051 assembler (no SDCC needed).
> For the hub-only hardware teardown, SPI flash map, and standalone non-console USB-PD/DP research, see our companion repository: **[gabireze/baseus-bs-oh102-research](https://github.com/gabireze/baseus-bs-oh102-research)**.

> [!WARNING]
> **Use Strictly at Your Own Risk:** Flashing modified firmware onto SPI NOR flash can **permanently brick your hub** if power is interrupted, USB disconnects mid-write, or your unit uses a different PCB revision, SPI IC, or firmware version. This project was physically validated on the **author's own Baseus BS-OH102 unit** (`VL822 06D4` + `VL103 138.81.2.38` + `Puya P25Q40H` + Realtek `"Dp1.4"` FW `2.0`) on **Nintendo Switch 2 system `23.6.0`**. **No warranty or guarantee is provided for any other unit or future console updates.** Read [SECURITY.md](SECURITY.md) before proceeding.

---

## Share an offline compatibility report

Available since v0.1.7. With an existing private image, run locally without a connected hub.

```sh
sw2-oh102 report backup.bin --output report.json
```

Omit `--output` for JSON on stdout. The destination must be a new `.json` file. A 32 KiB image produces one `standalone` result. A 512 KiB image produces separate `fw1` and `fw2` results. Review the JSON before sharing. Keep the backup, full `inspect` output, logs and terminal errors private.

| Identity | Interpretation |
| --- | --- |
| `stock_138.81.2.38` | Exact reference firmware match |
| `v7-sf-hpd2` | Known patched bank in this project |
| `erased` | All bytes are 0xFF, CRC unavailable |
| `invalid_crc` | Integrity check failed. Stop and check your source |
| `unrecognized` | Valid CRC but no known match in this project |

`cave_erased` describes the reserved code area. A match identifies firmware bytes only. Hardware compatibility stays `not_assessed` even on a stock match. Never use this report to authorize a write.

## Help verify the results

The Dock and Research projects share **one physical BS-OH102**. We welcome independent reports, including failures and different revisions. You can participate without writing to a device. Keep backups, logs and identifiers private.

[Report a finding](https://github.com/gabireze/baseus-bs-oh102-switch2-dock/issues/new/choose) · [Compatibility register](COMPATIBILITY.md) · [AI-assisted methodology](docs/AI-ASSISTED-RESEARCH.md) · [Press kit](PRESS.md) · [Illustrated timeline](https://gabireze.com.br/baseus-bs-oh102-switch2-dock/press/#figures)

## Press coverage

Featured on **Tom's Hardware** (2026-12-31): [Software engineer cracks Nintendo Switch 2 dock check with GPT-6.3 Astra and Gemini Neon: 1,907-byte patch turns Baseus USB-C hub into a 4K 60Hz HDR dock](https://www.tomshardware.com/video-games/nintendo/software-engineer-cracks-nintendo-switch-2-dock-check-with-gpt-6-3-astra-and-gemini-neon-1-907-byte-patch-turns-baseus-usb-c-hub-into-a-4k-60hz-hdr-dock). See [PRESS.md](PRESS.md#press-coverage) for the press kit and full coverage list.

## Why Your Baseus Hub Charges Switch 2 Without HDMI Video (And Why This Hub Is Special)

If you plug an off-the-shelf **Baseus StarJoy 8-in-1 (BS-OH102)** USB-C hub into a **Nintendo Switch 2**, the console charges normally but your TV shows **no HDMI signal**. That happens because the Switch 2 requires a proprietary USB Power Delivery (USB-PD) handshake before enabling DisplayPort Alt Mode TV output.

Unlike `RTD2142`-based hubs (such as the Cable Matters `201031-BLK`, which output washed-out BT.709 HDR on Switch 2 until their 2 MiB DisplayPort bridge SPI flash is also patched), the **Baseus BS-OH102 (StarJoy 8-in-1)** contains a **Realtek `"Dp1.4"` (FW `2.0`) SST bridge** that outputs **4K (`2160p`) @ 60 Hz HDR10 with normal, vivid colors on Switch 2 (`23.6.0`) completely stock!**

That means **only the 32 KiB `VIA Labs VL103` (`138.81.2.38`) USB-PD firmware** needs to be patched, directly over USB via the hub's internal Billboard interface (`2109:8818`), with automatic dual-bank **`FW2` factory contingency** and **1-command restoration** back to stock.

---

## Validated Switch 2 (`23.6.0`) Results

Physically validated on **Nintendo Switch 2 (system `23.6.0`, bottom USB-C port, VRR OFF)** + **Samsung 4K HDR TV (`Input Signal Plus` ON)** using both a **Baseus 100 W GaN charger (`CCXFK100CE` + 240 W cable)** and the **official Nintendo Switch 2 AC adapter**, running **`V7-SF-HPD2` (`CRC-16/USB 0x2076`)**:

| Scenario / Feature | Status (`V7-SF-HPD2`) | Physical Observation |
|---|---|---|
| **Resolution & Frame Rate** | **PASS (4K@60Hz)** | Native `2160p @ 60 Hz` on TV |
| **HDR10 Color Accuracy** | **PASS (visual)** | Switch 2 detects TV HDR and HDR calibration works; no washed-out colors were visually observed on stock Realtek `"Dp1.4"` FW `2.0` *(visual inspection only, not instrument-measured)* |
| **HDMI Audio & Controllers** | **PASS** | Audio and controller input work immediately |
| **Gigabit Ethernet (`ASIX AX88179A`)** | **PASS** | Recognized natively as a **Wired Connection** (IPv4 assigned) alongside 4K HDR10 + audio on Baseus 100 W PD-IN |
| **USB-A Host Ports (`VL822`)** | **PASS** | Wired USB keyboard powered and working in Switch 2 UI simultaneously with HDMI + Ethernet + PD-IN *(note: Switch OS does not expose USB mass storage in UI; wireless mouse dongle did not respond on HOME menu)* |
| **Chargers Tested** | **PASS (2/2)** | Baseus 100 W GaN (`CCXFK100CE`) **and** Official Nintendo Switch 2 charger |
| **Scenario 1: First plug (console unlocked)** | **PASS (all attempts in session)** | Direct 4K HDR10 + audio to TV |
| **Scenario 2: Consecutive hot replugs (unlocked, 2–3×)** | **PASS (2–3 of 2–3 attempts)** | Direct 4K HDR10 every time, no lock/unlock workaround needed |
| **Scenario 3: Sleep → Wake while docked** | **PASS (all attempts in session)** | TV leaves HDMI on sleep; returns directly to 4K HDR10 on wake |
| **Scenario 4: Plug while already locked → unlock** | **Known Edge Case** | 1st unlock gives no TV signal; **1 lock → unlock cycle while connected** recovers immediately without unplugging |
| **VRR (Variable Refresh Rate)** | **Not Supported** | Realtek `"Dp1.4"` FW `2.0` has `vrr_range = 0` — **turn VRR OFF** in Switch 2 settings |
| **SPI Flash Safety (7 physical cycles)** | **PASS (7/7 attempt #1)** | Every 4 KiB sector verified on attempt #1; `VL822` untouched; stock `138.81.2.38` mirrored in `FW2` (`0x28000–0x2FFFF`) |

> [!NOTE]
> **Sample size:** every physical result in this README comes from **one hub unit** (the author's) and **one console** over a small number of manual attempts per scenario (exact counts are listed in [docs/01](docs/01-physical-validation-campaign.md); the strongest repeated run is `V7-Diag-SF` with **6/6** consecutive authentications). These results demonstrate functional feasibility on this unit, **not** population-level reliability across production batches.

Full chronology of all **7 physical flash iterations** (including what failed in `V6-5W`, `V6-5W-PlanB`, `V7-Diag-SW2`, `V7-Dual`, `V7-Diag-SF`, and `V7-SF-HPD`, and how each root cause was solved) is documented in **[docs/01-physical-validation-campaign.md](docs/01-physical-validation-campaign.md)**.

### Cross-Host Validation Summary (`V7-SF-HPD2`)

You can use the same modified hub on both your Switch 2 and a Windows 11 laptop without reflashing. Full measurements, S3 suspend logs, and direct-vs-hub USB-PD A/B power tests are in **[docs/11-host-compatibility-and-benchmarks.md](docs/11-host-compatibility-and-benchmarks.md)**:

| Host | Video & Audio | USB-A & Ethernet | External PD-IN | Sleep / Suspend |
|---|---|---|---|---|
| **Nintendo Switch 2 (`23.6.0`)** | **PASS** — `4K@60Hz HDR10` + HDMI audio | **PASS** — Wired Gigabit Ethernet + USB keyboard active simultaneously | **PASS** — Baseus 100 W & Nintendo OEM | **PASS** while docked *(Scenario 4 edge case if plugged while locked)* |
| **Windows 11 (`Lenovo Legion 5 15IAH7H`)** | **PASS** — Dell `4K@60Hz SDR` & Samsung `4K@60Hz 10-bit HDR10` (`YCbCr 4:2:2 10bpc`) + HDMI audio | **PASS** — All 3× USB-A SuperSpeed (`149.54 MB/s`) + `1 Gbps` Ethernet (`794.76 Mbps`) **simultaneously** with 4K60 HDMI (`0` errors, 10-min soak `121/121`) | Charging observed. Performance mode battery rates were 1.20 W direct and 0.37 W via hub | **PASS** — Real S3 suspend/resume: 6/6 PnP, 4K60, `1 Gbps`, `exFAT` USB drive |
| **macOS 26.6.2 (MacBook Air M3)** | 4K60. Active HDR10 unconfirmed. Samsung audio failed 6/6 | 3 × 5 Gb/s ports, 157.24 MB/s read with 515.99 Mbps RX | 82/54/49 W available with 100/65/60 W sources | Six USB nodes after wake, +113 mAh between snapshots |

---

## Supported Hardware (Exact Revision Required)

Baseus and other hub makers sometimes change internal chips or firmware across production batches under the same model name. `sw2-oh102` **refuses to patch or flash** any hub that does not match **every single requirement** below:

| Component | Required Value | Verified By |
|---|---|---|
| **Hub Model** | Baseus **BS-OH102** (StarJoy 8-in-1 USB-C Hub) | Physical inspection |
| **USB Hub Controller** | VIA Labs **`VL822`** (`VID_2109&PID_2822&REV_06D4`) + Billboard `2109:8818` (`WINUSB`) | Automatic check in `sw2-oh102 dump` / `flash` |
| **Shared SPI Flash** | Puya **`P25Q40H`** (`512 KiB`, `JEDEC 85 60 13`, `SR1=0x00`, `SR2=0x00`) | Automatic check in `sw2-oh102 dump` / `flash` |
| **DP → HDMI Bridge** | Realtek OUI `00:E0:4C`, `"Dp1.4"`, HW `0x30`, FW `2.0` | Measured via Linux DPCD |
| **Stock `VL103` Firmware** | **`138.81.2.38`** (`32 KiB`, `CRC-16/USB = 0x6111`) | Automatic `SHA-256` lock |

| Image | Size | Exact `SHA-256` | `CRC-16/USB` |
|---|---|---|---|
| Stock `VL103 138.81.2.38` (required input) | `32 KiB` | `fedf2a43c9cf8b8dfbad6e773d9af59e6a5ff7417d53ce0b260d94f615e8fd56` | `0x6111` |
| **`V7-SF-HPD2`** (deterministic output) | `32 KiB` | `e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d` | `0x2076` |

> Have a **different `VL103` hub** (or a different Baseus BS-OH102 revision)? See **[docs/05-porting-to-other-vl103-hubs.md](docs/05-porting-to-other-vl103-hubs.md)** for the exact disassembly signatures (`0x18FB` DRP race, `0x1451` `300 ms` HPD gate, `0x0F46` `DP Status Update`, HPD bits) so you can port these fixes to your firmware!

---

## Architecture & What `V7-SF-HPD2` Changes

```mermaid
flowchart LR
    SW2["Nintendo Switch 2 (23.6.0)<br/>Bottom USB-C Port · VRR OFF"]
    PSU["USB-C PD Charger<br/>(Baseus 100W or Nintendo OEM)"]

    subgraph Hub["Baseus BS-OH102 (StarJoy 8-in-1)"]
        VL103["VIA Labs VL103 (8051)<br/>FW1: V7-SF-HPD2 (0x2076)<br/>FW2: Stock 138.81.2.38 (0x6111)"]
        VL822["VIA Labs VL822 (06D4)<br/>Untouched Stock (0x00000..0x1FFFF)<br/>Billboard 2109:8818 (WinUSB SPI)"]
        RTK["Realtek 'Dp1.4' FW 2.0<br/>Stock (No Patch Needed)<br/>4K@60Hz HDR10"]
    end

    TV["4K HDR TV (HDMI 2.0b)<br/>Input Signal Plus ON"]

    SW2 <-->|"CC / PD 3.0 + Nintendo 057E VDM"| VL103
    PSU <-->|"Port B PD-IN"| VL103
    SW2 -->|"DP 1.4 HBR3 (2 Lanes)"| RTK --> TV
    SW2 <-->|"USB 3.2 / 2.0"| VL822
```

Inside the `VL103 138.81.2.38` 8051 firmware, `V7-SF-HPD2` installs **11 guarded hooks** and **1,907 bytes** in the erased `0x7000–0x7FFE` code cave:

1. **Source-First Port A DRP Policy (`0x18FB → 0x7D60`, `s2_policy`):** Fixes the stock Sink-first DRP race so the hub advertises `Unattached.SRC` (`0x44=0x05, 0x45=0x06`) whenever external PD power is active, taking authentication from ~1 in 5 attempts (`V7-Diag-SW2`) to **6/6 consecutive attempts** (`V7-Diag-SF`, 3 per charger) and every attempt observed afterwards on this unit.
2. **Official Switch 2 Dock Identity & 6-Stage VDM Responder (`0x0C99`, `0x0D19`, `0x5B3A`):** Advertises `057E:2062`, SVIDs `(057E, FF01)`, and responds to Nintendo `057E` Structured & Unstructured VDMs (including `0x02 = 0003006E`, `0x04`/`0x06`, and `0x23(1)`/`0x23(0)`/`0x20` Sleep/Wake). In **bus-powered Sink mode** (no charger attached, e.g. Windows/Mac solo), stays **100% stock `2109:0103` + `FF01`**.
3. **Clean `DP Status Update` (`0x0F46 → 0x7DC0`) + `300 ms` HPD-Gate Safe Pump (`0x13C3 → 0x7700 / 0x7630`):** Solves our key Baseus `138.81.2.38` discovery — stock `0x1451–0x1457` silently discards `DP Attention` (`CLR 0x1B`) while `XDATA[0x0070].7 == 0` during the first `300 ms` after `DP Configure`. Holding `SLEEP_WAKE_PEND` until `XDATA[0x0070].7 == 1` and `bit 0x25 == 1` fixed hot replugs cleanly.
4. **15.0 V `>= 2.60 A` 5.0 W Hub Power Reserve (`0x2FCC`/`0x2FD3 → 0x7B40`):** Advertises `15.0 V / 2.67 A` (~40 W) on 45 W+ chargers and preserves `>= 15.0 V / 2.60 A` on 39 W chargers, while leaving `5 V`, `9 V`, `20 V`, and `< 2.60 A` `15 V` PDOs 100% stock.

---

## Quickstart (Windows + Offline Any OS)

Requires **Python 3.10+** (zero third-party runtime dependencies; no SDCC compiler needed).

> [!NOTE]
> **Tooling OS support vs. physical compatibility:** the offline commands (`verify`, `build`, `inspect`, `pytest`) run on Windows, Linux, and macOS (verified in CI and locally on Apple Silicon macOS `26.6.2` with Python 3.13 + SDCC/uCsim). The hardware commands (`dump`, `flash`, `restore`) are **Windows-only** (`winusb.dll`). For physical hub compatibility on `V7-SF-HPD2`, Switch 2 (`23.6.0`), Windows 11, and macOS (`26.6.2` M3) are now physically validated (see cross-host table above); Linux physical testing on `V7-SF-HPD2` remains pending.

```bash
git clone https://github.com/gabireze/baseus-bs-oh102-switch2-dock.git
cd baseus-bs-oh102-switch2-dock
pip install -e ".[dev]"
pytest -v
```

### 1. Create a Double-Verified 512 KiB Factory Backup (Windows, Read-Only)

> Plug the Baseus BS-OH102 **by itself** (no charger, no HDMI, no peripherals) directly into your Windows PC after leaving it fully unplugged for ~10 seconds.

```bash
sw2-oh102 dump --output backups/bs-oh102-stock-512k.bin
```

Keep `backups/bs-oh102-stock-512k.bin` safe forever — it is your exact factory image.

### 2. Verify Revision & Deterministically Build `V7-SF-HPD2` (Any OS, Offline)

```bash
sw2-oh102 verify backups/bs-oh102-stock-512k.bin
sw2-oh102 build --input backups/bs-oh102-stock-512k.bin \
    --output build/v7_sf_hpd2.bin \
    --manifest build/v7_sf_hpd2_manifest.json
```

Confirm `"reproducibility_verified": true` and `"output_crc16_usb": "0x2076"`.

### 3. Guarded Dual-Bank Flash (Windows — USE AT YOUR OWN RISK)

Read **[docs/04-step-by-step-guide.md](docs/04-step-by-step-guide.md)** first. This command verifies `JEDEC 856013`, `SR1/SR2=0x00`, and your `VL822` region, mirrors stock `138.81.2.38` into **`FW2` (`0x28000–0x2FFFF`)** first, flashes `V7-SF-HPD2` into **`FW1` (`0x20000–0x27FFF`)**, and reads back all `524,288` bytes (`ALL_CHECKS_PASSED: true`):

```bash
sw2-oh102 flash --backup backups/bs-oh102-stock-512k.bin \
    --image build/v7_sf_hpd2.bin \
    --log flash_logs/v7_sf_hpd2_flash.json \
    --i-understand-brick-risk
```

After `"ALL_CHECKS_PASSED": true`, unplug the hub for ~10 seconds. On your Switch 2, disable **VRR**, connect HDMI (TV *Input Signal Plus* ON) + PD charger to the hub, and plug the hub into the Switch 2's **bottom USB-C port**.

### 4. Restore Factory Stock Over WinUSB (Windows, While `2109:8818` Is Active)

```bash
sw2-oh102 restore --backup backups/bs-oh102-stock-512k.bin \
    --clear-fw2 \
    --log flash_logs/restore_stock.json \
    --i-understand-brick-risk
```

---

## Known Limitations & Pending Tests

We document every known edge case and untested combination openly (full details in [docs/06-open-items-and-roadmap.md](docs/06-open-items-and-roadmap.md)):

- **Known Edge Case — Scenario 4 (plugging Switch 2 while already locked):** Unlocking on the 1st try after plugging while asleep produces no TV signal; pressing power once to sleep and waking again while connected brings up 4K HDR10 immediately.
- **VRR Not Supported:** The Realtek `"Dp1.4"` FW `2.0` converter does not support Adaptive-Sync/VRR (`vrr_range = 0`); keep VRR disabled on Switch 2.
- **Mac HDMI audio.** MacBook Air M3 (macOS 26.6.2) delivered 4K60. Active HDR10 remains unconfirmed. Samsung HDMI playback failed in six trials (1937010544). The cause remains open. [Host evidence and test limits](docs/11-host-compatibility-and-benchmarks.md).
- **Pending Physical Tests — Long-duration (> 1 h) Switch 2 soak & Linux with `V7-SF-HPD2`:** Windows 11 (`Lenovo Legion 5 15IAH7H`), macOS `26.6.2` (`MacBook Air M3`), and Switch 2 (`23.6.0`) Ethernet + USB-A operation are now **physically validated** (including Dell 65 W `LA65NM190` PDO verification `65 W → 54 W` / `15 V @ 2.67 A` on macOS). Multi-hour Switch 2 thermal stability and Linux `V7-SF-HPD2` re-testing remain open.
- **Hardware Recovery Limit:** Dual-bank `FW2` protects against interrupted writes or corrupted CRC in `FW1`, **not** against a CRC-valid firmware hang, power loss during rollback, or loss of Billboard (`2109:8818`) enumeration. An external 3.3 V SPI programmer (`CH341A` verified for 3.3 V logic + SOIC-8 clip) is a USB-independent recovery path, still subject to the electrical integrity of the PCB and SPI flash IC. Neither WinUSB rollback nor external SPI programming is an unconditional guarantee of recovery.

---

## Frequently Asked Questions (FAQ)

### Does the Baseus StarJoy 8-in-1 (BS-OH102) work with Nintendo Switch 2 out of the box?
No. Out of the box, the Baseus BS-OH102 charges the Nintendo Switch 2 but shows no HDMI signal on the TV. After flashing the open-source `V7-SF-HPD2` patch onto the hub's `VL103` (`138.81.2.38`) controller, it works as a **4K@60Hz HDR10 TV dock** on Switch 2 OS `23.6.0` (physically validated on the author's unit).

### Why does my Baseus USB-C hub have no HDMI signal on Switch 2?
The Nintendo Switch 2 checks for official dock Vendor-Defined Messages (VDMs) over USB-C Power Delivery before enabling DisplayPort Alt Mode video output. Standard laptop hubs do not answer those queries, so they fall back to charge-only mode.

### Does the Baseus BS-OH102 support 4K@60Hz HDR10 on Switch 2 without washed-out colors?
On the author's unit, yes. On Switch 2 (`23.6.0`) connected to a Samsung 4K HDR TV (with *Input Signal Plus* enabled), the BS-OH102's stock Realtek `"Dp1.4"` (FW `2.0`) video bridge output **4K (`2160p`) @ 60 Hz HDR10** with no washed-out colors visible to the eye, without any firmware patch on the video chip. Color accuracy was judged visually (not with an HDMI analyzer or colorimeter).

### Does VRR (Variable Refresh Rate) work through this hub?
No. The Realtek `"Dp1.4"` (FW `2.0`) converter reports `vrr_range = 0`. You must turn **VRR OFF** in Nintendo Switch 2 display settings.

### Does the modified hub still work with Windows, macOS, and Linux laptops?
Windows 11 on the Legion 5 delivered 4K60 HDR10 and audio after HDMI reconnection. Charging worked, but equivalent battery rates remain unproven. MacBook Air M3 (macOS 26.6.2) delivered 4K60. Active HDR10 remains unconfirmed. Samsung HDMI playback failed in six trials (1937010544). The cause remains open. Linux testing with V7-SF-HPD2 remains pending. [Host evidence and test limits](docs/11-host-compatibility-and-benchmarks.md).

### Which Baseus USB-C hubs are compatible, and can flashing brick my hub?
Only **Baseus BS-OH102 (StarJoy 8-in-1)** units with exact `VL822 REV_06D4`, `Puya P25Q40H` (`JEDEC 856013`), and stock `VL103 138.81.2.38` (`SHA-256 fedf2a43...`, `CRC 0x6111`) are accepted. `sw2-oh102` refuses any other revision automatically. Flashing SPI flash always carries brick risk if power is lost or hardware differs; use strictly at your own risk.

### Can I revert my Baseus BS-OH102 back to factory stock firmware?
Yes, as long as the hub remains electrically intact and enumerates Billboard `2109:8818`. `sw2-oh102 flash` strictly verifies the target image matches the deterministically rebuilt `V7-SF-HPD2` SHA-256 (`e63a4109...`) before writing, mirrors your verified stock `138.81.2.38` image into fallback bank `FW2` (`0x28000-0x2FFFF`) before touching `FW1`, persists failure/rollback telemetry to `--log` even on write errors, and `sw2-oh102 restore --clear-fw2` restores the hub to factory stock from your `512 KiB` backup.

---

## Documentation

[Trust boundaries and recovery limits](docs/THREAT_MODEL.md) |
[Contributions and coverage](CONTRIBUTING.md) |
[OpenSSF assessment](docs/OPENSSF.md) |
[Verify a release](SECURITY.md#verifying-releases-from-v016)

1. [01 — Complete 7-Iteration Physical Validation Campaign (Successes, Failures & Logs)](docs/01-physical-validation-campaign.md)
2. [02 — Root Causes & `VL103 138.81.2.38` Architecture (`0x18FB`, `300 ms` HPD Gate, `0x0F46`, VDM Stages)](docs/02-root-causes-and-architecture.md)
3. [03 — Video, 4K@60Hz HDR10 & Multichannel Audio (Linux, Windows & Switch 2)](docs/03-video-hdr10-and-audio.md)
4. [04 — Beginner-Safe Step-by-Step Guide, Restoration & Troubleshooting](docs/04-step-by-step-guide.md)
5. [05 — Porting Guide for Other `VL103` / `VL822` / `VL817` USB-C Hubs](docs/05-porting-to-other-vl103-hubs.md)
6. [06 — Open Items, Pending Tests & Future Roadmap (`V8-Dual` & Scenario 4)](docs/06-open-items-and-roadmap.md)
7. [07 — Master References, Datasheets, Community Repos & Credits](docs/07-references-and-credits.md)
8. [08 — The Complete Research Journey (56 Milestones, Dead Ends & Prototype Evolution `V1`→`V7`)](docs/08-full-research-journey.md)
9. [09 — Community Testing, Verification & Reproduction Tutorial (Windows, Linux Live, Switch 2 & `Sim8051`)](docs/09-testing-and-verification-tutorial.md)
10. [10 — Shared SPI WinUSB Protocol, Canary `0x07F000` Proof & `CH341A` Hardware Recovery](docs/10-spi-canary-and-recovery.md)
11. [11 — Cross-Host Compatibility Matrix, Windows 11 & macOS Validation & Concurrent Benchmarks (`V7-SF-HPD2`)](docs/11-host-compatibility-and-benchmarks.md)
12. [Sanitized Primary Evidence Bundle (`evidence/`: Flash Log, DPCD, EDID, ELD, Windows & macOS Benchmarks, PDOs, Sleep/Wake)](evidence/README.md)
13. [V7-SF-HPD2 8051 Assembly Hook Map](firmware/vl103_138_81_2_38/README.md)

---

## Credits & Companion Projects

All Baseus BS-OH102 hardware characterization, `VL822 06D4` / `VL103 138.81.2.38` reverse engineering (including `0x18FB`, the `300 ms` `XDATA[0x0070].7` gate at `0x1451–0x1457`, `dp_status_hook` at `0x0F46`, native HPD bits `0x1B`/`0x21`/`0x25`, Realtek `"Dp1.4"` HDR10 validation, guarded WinUSB dual-bank flasher, custom 8051 assembler/simulator, and 7-iteration physical campaign) were led by **Gabriel de Rezende Gonçalves** with [AI assistance](docs/AI-ASSISTED-RESEARCH.md).

This project builds on and gratefully credits the broader Switch 2 USB-PD open-source ecosystem — especially [`mkopec/switch2-hub-patcher`](https://github.com/mkopec/switch2-hub-patcher), [`theofficialgman/switch2-hub-patcher` PR #2](https://github.com/mkopec/switch2-hub-patcher/pull/2), [`sap6/s2dock`](https://github.com/sap6/s2dock), [`doublegate/switch2-hub-patcher`](https://github.com/doublegate/switch2-hub-patcher), [`8796n/nyan-real-firmware-kit`](https://github.com/8796n/nyan-real-firmware-kit), LTT Labs CY4500 USB-PD captures, and [`fwupd/fwupd#2940`](https://github.com/fwupd/fwupd/issues/2940). See **[docs/07-references-and-credits.md](docs/07-references-and-credits.md)** for full citations.

## License

Released under the [MIT License](LICENSE) (`Copyright (c) 2026 Gabriel de Rezende Gonçalves`).

> This license covers **only the original Python scripts, 8051 assembly patches, test suites, and documentation** in this repository. Original vendor firmware images remain the intellectual property of their respective owners and are **not** included or distributed here.

<!-- GitAds-Verify: 6B018BFF24D3EF1F572C644C9268C12D -->
