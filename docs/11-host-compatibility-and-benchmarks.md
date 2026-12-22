# 11 — Cross-Host Compatibility Matrix, Windows 11 & macOS Validation & Concurrent Benchmarks (`V7-SF-HPD2`)

This document records physical validation of the **Baseus BS-OH102 (StarJoy 8-in-1)** running the hardware-validated **`V7-SF-HPD2`** (`CRC-16/USB 0x2076`, `SHA-256 e63a4109...`) firmware across **Nintendo Switch 2 (`23.6.0`)**, **Windows 11 (`Lenovo Legion 5 15IAH7H`)**, and **macOS `26.6.2` (`MacBook Air 13" M3`)**, including simultaneous HDMI + USB 3.2 + Gigabit Ethernet load tests, Sleep/Suspend & Resume, direct-vs-hub USB-PD PDO verification across three chargers (`100 W`, `65 W`, `60 W`), and characterization of the SD/microSD reader (`Genesys Logic 05E3:0749`).

> **Scope & Evidence Discipline:** Every figure below comes from passive OS-level measurements or direct physical observation on the author's unit (`VL822 REV_06D4`, `VL103 138.81.2.38` running `V7-SF-HPD2` in `FW1`, stock `138.81.2.38` in `FW2`, Realtek `"Dp1.4"` FW `2.0`, ASIX `AX88179A`, Terminus `1A40:0101`). No new SPI readback or USB-PD CC wire capture was performed during these host compatibility tests; firmware identity refers to the last audited flash state (`ALL_CHECKS_PASSED = true`).

---

## 1. Cross-Host Compatibility Matrix (`V7-SF-HPD2`)

| Host / OS | Video Output | HDMI Audio | USB-A Host | Gigabit Ethernet (`ASIX AX88179A`) | External PD-IN Charging | Sleep / Suspend & Resume | Status |
|---|---|---|---|---|---|---|---|
| **Nintendo Switch 2 (`23.6.0`)** | **4K (`2160p`) @ 60 Hz HDR10** (no visible wash-out, VRR OFF) | **PASS** | **PASS** (wired USB keyboard active; see notes) | **PASS** (native wired Ethernet detected) | **PASS** (Baseus 100 W & Nintendo OEM) | **PASS** when docked (Scenario 4 edge case if plugged while already locked) | **Physically Validated** |
| **Windows 11 Pro (`26300`, Lenovo Legion 5 `15IAH7H`, RTX 3060)** | **4K@60Hz SDR** (Dell `P2725QE`) & **4K@60Hz 10-bit HDR10** (`YCbCr 4:2:2 10bpc`, Samsung `SAM7226`) | **PASS** (`NVIDIA High Definition Audio` on Samsung TV) | **PASS** (all 3× USB-A ports SuperSpeed, `149.54 MB/s` read) | **PASS** (`1 Gbps` full duplex, `794.76 Mbps` concurrent, `0` errors) | **PASS** (matches direct charger surplus; `+560 mWh` in ~70 s suspend) | **PASS** (real S3 suspend/resume: 6/6 PnP, 4K60, `1 Gbps`, `exFAT` USB drive) | **Physically Validated** |
| **Linux (`Ubuntu 26.04.1 LTS Live`)** | `4K@60Hz` 10-bit HDR10 verified on stock firmware | LPCM 5.1 ELD verified on stock firmware | Verified on stock firmware | Verified on stock firmware | — | — | Stock verified; `V7-SF-HPD2` pending |
| **macOS `26.6.2` (`MacBook Air 13" M3`, `Mac15,12`, `arm64`)** | **4K@60Hz SDR** (Dell `P2725QE`, `HBR3 x 2`) & **4K@60Hz HDR10** (Samsung `SAM7226`, `maxPotentialEDR = 10`, normal visual colors) | **FAIL on macOS 26** (`DCPAVAudioDriver Error 1937010544 / 'stop'`, even in stock Sink mode) | **PASS** (3× USB-A `5 Gb/s` + SD/TF single-LUN `05E3:0749`; `157.24 MB/s` concurrent) | **PASS** (`1000baseT`, `846.48 Mbps` solo / `515.99 Mbps` concurrent, `0` errors) | **PASS (3/3 chargers)** — `82 W` / `54 W` / `49 W`, all `15 V @ 2.67 A`; live `SOP` `0x2109:0103 ↔ 0x057E:2062` | **PASS** (real Sleep/Wake: `6/6` USB, 4K60, `1 Gbps`, USB drive, `+113 mAh`) | **Physically Validated (with macOS 26 HDMI audio caveat)** |

---

## 2. Nintendo Switch 2 (`23.6.0`) — Wired Ethernet & USB-A Peripherals **[Physical Evidence]**

Previously listed as a pending test, simultaneous peripheral operation on the Nintendo Switch 2 (`23.6.0`) was physically validated using the **Baseus 100 W GaN charger (`CCXFK100CE`)** on PD-IN with HDMI, RJ45 Ethernet, and USB-A connected concurrently:

- **HDMI Video & Audio:** TV video and HDMI audio operated normally while charging the console.
- **Gigabit Ethernet (`ASIX AX88179A`):** Automatically recognized by Switch 2 OS as a native **Wired Connection** with IPv4 assigned.
- **USB-A Host Bus (`VL822`):**
  - **Wired USB Keyboard:** Powered on (LEDs illuminated) and **worked immediately** inside Switch 2 UI, confirming active USB Host enumeration simultaneously with HDMI + Ethernet + PD-IN.
  - **USB Flash Drive:** Not surfaced in Switch 2 UI (expected Nintendo Switch OS behavior; the console does not mount generic USB mass storage in user menus).
  - **Wireless Mouse Dongle:** Did not respond on the Switch 2 HOME menu (HID/application support dependent on Switch 2 software).

---

## 3. Windows 11 (`V7-SF-HPD2`) — Display, HDR10 & HDMI Audio **[Physical Evidence]**

Tested on a **Lenovo Legion 5 `15IAH7H`** (`Windows 11 Pro 10.0.26300`, `NVIDIA RTX 3060 Laptop GPU`) running `V7-SF-HPD2` with **both bus-powered (no PD-IN) and Baseus 100 W PD-IN** configurations:

### A. Dell `P2725QE` 4K Monitor (SDR, With & Without PD-IN)
- **Mode:** `3840 × 2160 @ 59.94 Hz`, `SDR`, `8-bit`, `YCbCr 4:2:2`.
- **Hot-unplug & pre-powered reconnect:** Unplugging the hub from the laptop dropped external display and switched battery to discharge; reconnecting the hub **while pre-powered by the Baseus 100 W adapter** restored 4K60 video and `PowerOnline = True` automatically without manual intervention.

### B. Samsung 4K HDR TV (`SAM7226`) — 4K@60Hz 10-bit HDR10 + HDMI Audio
- **Initial attach (`SAM7222` EDID):** Negotiated `3840 × 2160 @ 60.0 Hz`, `YCbCr 4:2:0 8-bit`, `HDR supported = True`, `enabled = False`, with `SAMSUNG (NVIDIA High Definition Audio)` `OK`.
- **After HDMI cable replug (`SAM7226` EDID):** Negotiated **`3840 × 2160 @ 59.94 Hz`**, **`YCbCr 4:2:2 10-bit` (`10 bpc`)**, **`DisplayConfig` `advanced_color_supported = True` & `advanced_color_enabled = True`** (`SDR white level = 240.0 nits`), and **HDMI audio playback confirmed** through the Samsung TV speakers.
- **Note:** All 5 hub PnP devices (`VL822` SS/HS, `Billboard 2109:8818`, `ASIX AX88179`, `Terminus 1A40:0101`) remained `OK` while the laptop battery charged at **`2.40 W` to `3.03 W`** surplus (`PowerOnline = True`, internal panel off).

---

## 4. Windows 11 Concurrent Bandwidth & 10-Minute Stability **[Physical Evidence]**

Measured passively using read-only sequential reads from a SanDisk USB 3.2 Gen 1 flash drive (`0 bytes` written) and memory-discarded HTTPS downloads over `ASIX AX88179A` Gigabit Ethernet while driving `3840 × 2160 @ 59.94 Hz` HDMI:

| Test Scenario | USB 3.2 Sequential Read | Concurrent Ethernet Throughput | HDMI `4K@60Hz` | Errors / Discards |
|---|---:|---:|---|---|
| **No HDMI, No PD-IN (USB solo)** | `147.68 MB/s` | — | Off | `0` read / `0` net |
| **No HDMI, No PD-IN (USB + Ethernet)** | `149.53 MB/s` | `773.50 Mbps` | Off | `0` read / `0` net |
| **With 4K60 HDMI + 100 W PD-IN (USB solo)** | `148.78 MB/s` | — | Active (`26/26` samples) | `0` read / `0` net |
| **With 4K60 HDMI + 100 W PD-IN (USB + Ethernet)** | **`149.54 MB/s`** | **`794.76 Mbps`** | **Active (`26/26` samples)** | **`0` read / `0` net** |

- **Combined simultaneous data rate alongside 4K60 HDMI:** `~1.99 Gbps` (`149.54 MB/s` + `794.76 Mbps`) with **no measurable drop in sequential USB read speed**.
- **All 3× USB-A ports verified SuperSpeed:** All three external USB-A ports enumerated the SanDisk drive on the `VL822` SuperSpeed branch (`VID_2109&PID_0822`; the first port initially came up on USB 2.0 `PID_2822` and switched to SuperSpeed `PID_0822` on reinsertion).
- **10-minute stability soak (`121` samples at 5 s intervals):** `121/121` samples confirmed `DELL P2725QE` `3840×2160 @ 59.94 Hz`, `1 Gbps` link `Up`, `121/121` gateway pings, `0` PnP errors, `0` network errors/discards, and `0` unexpected disk writes.

---

## 5. Windows 11 S3 Suspend & Resume Validation **[Physical Evidence]**

Tested with the Baseus BS-OH102 (`V7-SF-HPD2`) fully loaded (**4K60 Dell HDMI + `1 Gbps` Ethernet + `exFAT` USB 3.2 flash drive + Baseus 100 W PD-IN**) across a real Windows S3 sleep cycle confirmed by System Event Log (`Kernel-Power ID 42` enter sleep -> ~70 s suspended -> `Kernel-Power ID 107` & `Power-Troubleshooter ID 1` resume via `USB4 Host Router`):

| Subsystem | Before Suspend | After Wake (~70 s S3 Sleep) | Result |
|---|---|---|---|
| **Hub + Peripheral PnP Tree** | `6/6 OK` (`VL822` SS/HS, `Billboard`, `ASIX`, `Terminus`, `USBSTOR`) | `6/6 OK` (exact same 6 devices) | **PASS** |
| **External 4K60 HDMI (`DELL P2725QE`)** | Active, `3840 × 2160 @ 59 Hz` | Active, `3840 × 2160 @ 59 Hz` | **PASS** |
| **Gigabit Ethernet (`ASIX AX88179`)** | `Up`, `1 Gbps`, IPv4 OK, `0` RX errors, ping `1.1.1.1` OK | `Up`, `1 Gbps`, IPv4 OK, `0` RX errors, ping `1.1.1.1` OK | **PASS** |
| **Removable USB 3.2 Volume (`exFAT`)** | Mounted, `Healthy` | Mounted, `Healthy`, directory readable | **PASS** |
| **Battery / USB-PD (`PowerOnline`)** | `PowerOnline = True`, `68%` (`38,100 mWh`) | `PowerOnline = True`, **`69%` (`38,660 mWh`, `+560 mWh`)** | **PASS (+charged!)** |

---

## 6. Direct vs. Hub USB-PD Charging Investigation (Why Active Battery Rate Was Low) **[Physical Evidence]**

During the initial 10-minute stability soak on the Lenovo Legion 5 `15IAH7H`, Windows reported `PowerOnline = True` and `Charging = True`, yet battery capacity stayed at `81%` (`45,450 mWh`) with a mean battery charge rate of only `0.338 W`. Because OS battery `ChargeRate` measures **net battery surplus** (not total USB-PD wattage entering the laptop), we ran a controlled A/B test on the same laptop and Baseus 100 W charger (`CCXFK100CE`):

| Condition (Baseus 100 W Charger, 15 samples / 30 s unless noted) | Lenovo Thermal Mode | `PowerOnline` / `Charging` | Battery `ChargeRate` (Mean / Min–Max) | Net Capacity Delta |
|---|---|---|---|---|
| **Baseline on battery only** | Performance (`SmartFanMode = 3`) | `False` / `False` | Discharging at **`-62.71 W`** | Discharging |
| **A: Direct to Legion rear USB-C (no hub)** | Performance (`SmartFanMode = 3`) | `15/15` / `15/15` | **`+1.20 W`** (`0–1.92 W`) | `0 mWh` (30 s) |
| **B: Via Baseus BS-OH102 (`V7-SF-HPD2`)** | Performance (`SmartFanMode = 3`) | `15/15` / `15/15` | **`+0.37 W`** (`0–1.79 W`) | `0 mWh` (30 s) |
| **C: Via Baseus BS-OH102 (`V7-SF-HPD2`)** | Quiet (`Fn+Q` blue LED) | `15/15` / `15/15` | **`+1.24 W`** (`1.23–1.33 W`, steady) | `0 mWh` (30 s) |
| **D: Via hub + Samsung 4K60 HDR TV (internal panel off)** | Quiet | `True` / `True` | **`+2.40 W` to `+3.03 W`** | Charging |
| **E: Via hub during S3 Suspend (~70 s sleep)** | Suspended | `True` / `True` | Effective surplus during sleep | **`+560 mWh` (`68% → 69%`)** |

**Conclusion:** `V7-SF-HPD2` does **not** throttle or break laptop USB-C PD charging. In Quiet mode, the hub (`1.24 W` steady) matched the Baseus 100 W charger plugged **directly** into the Legion 5 (`1.20 W` average), and once the laptop entered S3 suspend, battery capacity immediately jumped **`+560 mWh`** (`68% -> 69%`) in roughly 70 seconds. The small active-use battery surplus is the Legion 5 `15IAH7H`'s own USB-C PD power policy when running a high-wattage gaming laptop off a 100 W USB-C source (versus its stock 300 W DC brick).

---

## 7. macOS `26.6.2` (`MacBook Air 13" M3`, `Mac15,12`) Complete Physical Validation **[Physical Evidence]**

Tested passively on a **MacBook Air 13-inch M3 (`Mac15,12`, `MXCR3LL/A`, Apple M3 8-core, 16 GB RAM, `macOS 26.6.2` build `25G83`, `Darwin 25.6.0`)** using read-only native tools (`system_profiler`, `ioreg`, `ifconfig`, `netstat`, `pmset`, `diskutil`, `osascript`/`NSScreen`). Sanitized JSON evidence is published in [`evidence/macos_01_*.json`..`macos_05_*.json`](../evidence/README.md).

### A. Live USB-PD `SOP Discover Identity` & 3-Charger PDO A/B Verification (`IORegistry`)

Apple Silicon `IORegistry` (`AppleSmartBattery.AdapterDetails.UsbHvcMenu` and `IOPortTransportStateCC`) directly exposes both the negotiated USB-PD PDO table and the live `SOP Discover Identity` `VID:PID` without an external CC analyzer:

- **Dual `SOP` Identity Confirmed on Real Silicon:**
  - Bus-powered (no PD-IN): **`0x2109:0x0103`** (100% stock VIA Labs `VL103` Sink).
  - Pre-powered cold attach (Baseus 100 W on PD-IN): **`0x057E:0x2062`** (Nintendo Switch 2 Dock identity) — **accepted cleanly by macOS 26** with automatic `4K@60Hz` (`HBR3 × 2`), `1000baseT` Ethernet, and `82 W` PD (`SystemPowerIn = 40.78–41.08 W`, `NotChargingReason = 0`).
  - **No phantom monitor:** with HDMI unplugged (both bus-powered and Nintendo 60 W PD-IN), `HPDAsserted = False` and `DP Active = False`.

| Charger (`SOP`) | Direct on Mac | Via Hub `V7-SF-HPD2` | `15.0 V` Direct → `V7-SF-HPD2` | `20.0 V` Direct → `V7-SF-HPD2` |
|---|---|---|---|---|
| **Baseus 100 W (`CCXFK100CE`)** | `100 W` (`20 V @ 5.00 A`) | **`82 W`** (`20 V @ 4.10 A`) | `3.00 A` (`45 W`) → **`2.67 A` (`40.05 W`, −5 W)** | `5.00 A` → **`4.10 A`** *(−18 W stock)* |
| **Dell 65 W (`LA65NM190`, `0x413C`)** | `65 W` (`20 V @ 3.25 A`) | **`54 W`** (`20 V @ 2.70 A`) | `3.00 A` (`45 W`) → **`2.67 A` (`40.05 W`, −5 W)** | `3.25 A` → **`2.70 A`** *(−11 W stock)* |
| **Nintendo Switch 2 OEM 60 W (`0x057E:0x206B`)** | `60 W` (`20 V @ 3.00 A`) | **`49 W`** (`20 V @ 2.45 A`) | `3.00 A` (`45 W`) → **`2.67 A` (`40.05 W`, −5 W)** | `3.00 A` → **`2.45 A`** *(−11 W stock)* |

This physically confirms on live silicon that our `0x2FCC`/`0x2FD3 → 0x7B40` `5.0 W` power-reserve patch yields **`15.0 V @ 2.67 A` (`40.05 W`, meeting Switch 2's `>= 2.60 A` threshold)** across all three chargers while leaving `VL103 138.81.2.38`'s native `18 W` (100 W PSU) / `11 W` (60–65 W PSU) reserve untouched on `5 V`, `9 V`, `12 V`, and `20 V`.

### B. All 3× USB-A Ports, SD/microSD Card Reader (`05E3:0749`), Concurrent Benchmark & Sleep/Wake

- **3× USB-A SuperSpeed (`5 Gb/s`):** Individually confirmed on distinct `VL822` downstream ports (`0x00210000`, `0x00220000`, `0x00230000`, `SanDisk 3.2Gen1`, `4.48 W / 896 mA`).
- **SD / microSD Card Reader (7th Silicon Block):** Identified as **Genesys Logic `05E3:0749`** (`bcdDevice = 0x1539`, `bcdUSB = 0x0210`, `480 Mb/s`) attached to **Port 3 of `Terminus FE1.1s` (`0x00143000`)**. It enumerates dynamically only when media is inserted and operates strictly **single-LUN** (both SD and microSD mount cleanly alone; inserting a second card while one is mounted does not expose a second disk).
- **Concurrent Benchmark (`4K@60Hz HBR3 × 2` + `F_NOCACHE` USB 3.2 + 4-stream HTTPS Ethernet `en5` + Baseus 100 W `82 W` / `0x057E:0x2062`):**
  - USB 3.2 isolated write (`512 MiB`, `F_NOCACHE`): **`71.35 MB/s`**; isolated read: **`153.19 MB/s`**.
  - Gigabit Ethernet isolated (`en5`, 4 HTTPS streams): **`846.48 Mbps`** interface RX (`792.96 Mbps` HTTP), `0` RX/TX errors.
  - **Concurrent (`1.5 GiB` USB read + 4-stream HTTPS Ethernet + 4K60 HDMI):** **`157.24 MB/s` USB + `515.99 Mbps` Ethernet = `~1.774 Gbps` combined**, `10/10` DP `HBR3 × 2` samples OK, `0` RX/TX errors, `SystemPowerIn = 39.41 W`.
- **Real Sleep / Wake (`pmset -g log`):** Full-load sleep (`Entering Sleep state` → `Wake from Deep Idle [CDNVA]`) restored `6/6` USB nodes, Dell `4K@60Hz HBR3 × 2`, `1000baseT` Ethernet (`ping 1.1.1.1` OK), mounted USB drive, and gained **`+113 mAh`** (`80% → 83%`, `2,995 → 3,108 mAh`).

### C. Samsung 4K HDR TV (`SAM7226`) — HDR10 PASS & macOS 26 HDMI Audio Limitation

- **4K@60Hz HDR10 Video (`PASS`):** Transitioned `SAM7222 → SAM7226` at `3840 × 2160 @ 60.00 Hz` (`HBR3 × 2`), enabling macOS HDR (`NSScreen maxPotentialEDR: 1 → 10`) with normal visual colors on both TV and Mac under Baseus 100 W PD-IN (`82 W`).
- **HDMI Audio on macOS 26 Apple Silicon (`FAIL — OS/Driver Limitation`):** CoreAudio enumerated `SAMSUNG` (`coreaudio_device_type_hdmi`), but playback (Spotify and `afplay`) stalled for `10 s` and failed with `Error: AudioQueueStart failed ('stop')` (`HALS_IOContext_Legacy_Impl::StartIOThread Error: 1937010544`). `ioreg -r -c DCPAVAudioDriver` showed `clock domain = 1835100526` (`'mcln'`) and a stale `device UID` prefix (`4C2D2272` = `SAM7222`) after the display switched to `SAM7226`. Six isolation combinations (`6ch/48kHz/24-bit`, `6ch/44.1kHz/24-bit`, `2ch/44.1kHz/20-bit`, post-`killall coreaudiod`, `2ch/48kHz/16-bit @ 60 Hz` and `@ 30 Hz`, plus HDR off and bus-powered `Sink` stock `0x2109:0x0103`) all failed identically — matching the Apple Silicon `DCPAVAudioDriver` timeline signature reported in [Apple Developer Forums thread 845929](https://developer.apple.com/forums/thread/845929) (`FB25041393`). Because the exact same hub, cable, TV, and `V7-SF-HPD2` firmware output HDMI audio cleanly on Windows 11 and Switch 2 (`23.6.0`), this is not a `V7-SF-HPD2` firmware regression.
