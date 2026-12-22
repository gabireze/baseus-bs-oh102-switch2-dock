# 11 — Cross-Host Compatibility Matrix, Windows 11 & macOS Validation & Concurrent Benchmarks (`V7-SF-HPD2`)

This document records physical validation of the **Baseus BS-OH102 (StarJoy 8-in-1)** running the hardware-validated **`V7-SF-HPD2`** (`CRC-16/USB 0x2076`, `SHA-256 e63a4109...`) firmware across **Nintendo Switch 2 (`23.6.0`)**, **Windows 11 (`Lenovo Legion 5 15IAH7H`)**, and **macOS `26.6.2` (`MacBook Air 13" M3`)**, including simultaneous HDMI + USB 3.2 + Gigabit Ethernet load tests, Sleep/Suspend & Resume, direct-vs-hub USB-PD PDO verification across three chargers (`100 W`, `65 W`, `60 W`), and characterization of the SD/microSD reader (`Genesys Logic 05E3:0749`).

> **Scope.** One unit, last documented firmware state, no new SPI readback or CC trace. Windows storage tests used reads. The Mac benchmark wrote and removed a temporary file and generated HTTPS traffic.

---

## 1. Cross-Host Compatibility Matrix (`V7-SF-HPD2`)

| Host / OS | Video Output | HDMI Audio | USB-A Host | Gigabit Ethernet (`ASIX AX88179A`) | External PD-IN Charging | Sleep / Suspend & Resume | Status |
|---|---|---|---|---|---|---|---|
| **Nintendo Switch 2 (`23.6.0`)** | **4K (`2160p`) @ 60 Hz HDR10** (no visible wash-out, VRR OFF) | **PASS** | **PASS** (wired USB keyboard active; see notes) | **PASS** (native wired Ethernet detected) | **PASS** (Baseus 100 W & Nintendo OEM) | **PASS** when docked (Scenario 4 edge case if plugged while already locked) | **Physically Validated** |
| **Windows 11 Pro (`26300`, Lenovo Legion 5 `15IAH7H`, RTX 3060)** | **4K@60Hz SDR** (Dell `P2725QE`) & **4K@60Hz 10-bit HDR10** (`YCbCr 4:2:2 10bpc`, Samsung `SAM7226`) | **PASS** (`NVIDIA High Definition Audio` on Samsung TV) | **PASS** (all 3× USB-A ports SuperSpeed, `149.54 MB/s` read) | **PASS** (`1 Gbps` full duplex, `794.76 Mbps` concurrent, `0` errors) | **PASS** (charging observed, +560 mWh across S3 snapshots) | **PASS** (real S3 suspend/resume: 6/6 PnP, 4K60, `1 Gbps`, `exFAT` USB drive) | **Physically Validated** |
| **Linux (`Ubuntu 26.04.1 LTS Live`)** | `4K@60Hz` 10-bit HDR10 verified on stock firmware | LPCM 5.1 ELD verified on stock firmware | Verified on stock firmware | Verified on stock firmware | — | — | Stock verified; `V7-SF-HPD2` pending |
| macOS 26.6.2, MacBook Air M3 | Dell and Samsung 4K60, active HDR10 unconfirmed | Samsung playback failed in six trials | Three 5 Gb/s links | 846.48 Mbps isolated RX | 82/54/49 W available | Six USB nodes after wake | Mixed |

---

## 2. Nintendo Switch 2 (`23.6.0`) — Wired Ethernet & USB-A Peripherals **[Physical Evidence]**

Previously listed as a pending test, simultaneous peripheral operation on the Nintendo Switch 2 (`23.6.0`) was physically validated using the **Baseus 100 W GaN charger (`CCXFK100CE`)** on PD-IN with HDMI, RJ45 Ethernet, and USB-A connected concurrently:

- **HDMI Video & Audio:** TV video and HDMI audio operated normally while charging the console.
- **Gigabit Ethernet (`ASIX AX88179A`):** Automatically recognized by Switch 2 OS as a native **Wired Connection** with IPv4 assigned.
- **USB-A Host Bus (`VL822`):**
  - **Wired USB Keyboard:** Powered on (LEDs illuminated) and **worked immediately** inside Switch 2 UI, confirming active USB Host enumeration simultaneously with HDMI + Ethernet + PD-IN.
  - **USB storage:** No drive appeared in the console UI. Storage support remains inconclusive.
  - **Wireless mouse:** No response in the menu. Test in a compatible application before drawing hardware conclusions.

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

Measured using read-only sequential reads from a SanDisk USB 3.2 Gen 1 flash drive (`0 bytes` written) and memory-discarded HTTPS downloads over `ASIX AX88179A` Gigabit Ethernet while driving `3840 × 2160 @ 59.94 Hz` HDMI:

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

## 6. Direct and hub battery charging observations

During the initial 10-minute stability soak on the Lenovo Legion 5 `15IAH7H`, Windows reported `PowerOnline = True` and `Charging = True`, yet battery capacity stayed at `81%` (`45,450 mWh`) with a mean battery charge rate of only `0.338 W`. Because OS battery `ChargeRate` measures **net battery surplus** (not total USB-PD wattage entering the laptop), we ran a comparison on the same laptop and Baseus 100 W charger (`CCXFK100CE`):

| Condition (Baseus 100 W Charger, 15 samples / 30 s unless noted) | Lenovo Thermal Mode | `PowerOnline` / `Charging` | Battery `ChargeRate` (Mean / Min–Max) | Net Capacity Delta |
|---|---|---|---|---|
| **Baseline on battery only** | Performance (`SmartFanMode = 3`) | `False` / `False` | Discharging at **`-62.71 W`** | Discharging |
| **A: Direct to Legion rear USB-C (no hub)** | Performance (`SmartFanMode = 3`) | `15/15` / `15/15` | **`+1.20 W`** (`0–1.92 W`) | `0 mWh` (30 s) |
| **B: Via Baseus BS-OH102 (`V7-SF-HPD2`)** | Performance (`SmartFanMode = 3`) | `15/15` / `15/15` | **`+0.37 W`** (`0–1.79 W`) | `0 mWh` (30 s) |
| **C: Via Baseus BS-OH102 (`V7-SF-HPD2`)** | Quiet (`Fn+Q` blue LED) | `15/15` / `15/15` | **`+1.24 W`** (`1.23–1.33 W`, steady) | `0 mWh` (30 s) |
| **D: Via hub + Samsung 4K60 HDR TV (internal panel off)** | Quiet | `True` / `True` | **`+2.40 W` to `+3.03 W`** | Charging |
| **E: Via hub across S3 snapshots (~70 s sleep)** | Suspended | `True` / `True` | Net change between snapshots during sleep | **`+560 mWh` (`68% → 69%`)** |

**Measured on Windows 11.** The Legion 5 battery averaged 1.20 W direct and 0.37 W via the hub in performance mode. Quiet mode via the hub averaged 1.24 W. The 560 mWh gain spans the snapshots around S3, including transitions. Different modes and system loads prevent an equivalence or throttling verdict. A controlled comparison needs matched state of charge, load and temperature plus a power trace.

## 7. MacBook Air M3 and cross-host evidence

The following results apply to one BS-OH102 with `V7-SF-HPD2` (CRC `0x2076`). The Mac ran macOS 26.6.2. Direct connections bypassed the hub. [Published captures](../evidence/README.md) contain host observations. Each row lists what was checked, the outcome and the remaining limit.

### USB-PD profiles reported by the Mac

[AppleSmartBattery menus](../evidence/macos_01_usb_pd_pdo_ab_matrix.json) list maximum current in **mA** at each voltage. A dash means the profile was absent. The host selected 20 V in all seven snapshots.

| ID | Supply and connection | 5 V | 9 V | 12 V | 15 V | 20 V | Available at 20 V |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| P1 | Baseus 100 W direct | 3000 | 3000 | 3000 | 3000 | 5000 | 100 W |
| P2 | Baseus added after hub attachment | 100 | 1000 | 1500 | 2670 | 4100 | 82 W |
| P3 | Baseus powering hub before replug | 100 | 1000 | 1500 | 2670 | 4100 | 82 W |
| P4 | Dell 65 W direct | 3000 | 3000 | — | 3000 | 3250 | 65 W |
| P5 | Dell via hub, settled | 800 | 1780 | — | 2670 | 2700 | 54 W |
| P6 | Nintendo 60 W direct | 3000 | 3000 | — | 3000 | 3000 | 60 W |
| P7 | Nintendo via hub | 800 | 1780 | — | 2670 | 2450 | 49 W |

**Measured.** P2 and P3 show 82 W available, with system input of 41.083 W and 40.776 W respectively and charging active. P7 shows 49 W available with charging inactive at that instant. Battery charge rate, system input and profile maximum are separate quantities.

**Derived.** At 15 V the change from 3.00 to 2.67 A corresponds to 45.00 → 40.05 W, consistent with a nominal 5 W reserve. The 20 V differences of 18, 11 and 11 W describe available power. Actual hub dissipation and the console's selected contract remain unknown.

**Hypothesis.** The higher-rated supply yielded lower limits at 5 and 9 V. A source-dependent reserve policy could explain this. Testing other supplies with matching menus would help isolate the cause.

### Evidence matrix and limits

| Host and condition | Check | Outcome and evidence | Confidence and follow-up |
| --- | --- | --- | --- |
| M3, no PD-IN, with and without HDMI | SOP and display detection | [VIA 2109:0103](../evidence/macos_01_usb_pd_pdo_ab_matrix.json), DP active only with HDMI | Observed in host snapshots |
| M3, Baseus before attach | 4K60 under dock identity | [057E:2062 and active DP](../evidence/macos_01_usb_pd_pdo_ab_matrix.json) | Observed. The public P2 power record lacks a paired SOP field. Repeat both orders to compare identities |
| M3, Nintendo PD-IN without HDMI | Phantom display | [2109:0103, DP inactive](../evidence/macos_01_usb_pd_pdo_ab_matrix.json) | Observed. Presence of PD-IN alone does not predict identity |
| M3, individual USB-A ports and alternating cards | Link speed and card selection | [Three 5 Gb/s links, Genesys 05E3:0749 at 480 Mb/s](../evidence/macos_02_usb_topology_and_sd_reader.json) | Observed. The first card remained available in both orders tested |
| M3, Baseus 100 W and Dell 4K60 | Concurrent I/O | [157.24 MB/s USB, 515.99 Mbps interface RX, 478.33 Mbps HTTP](../evidence/macos_03_benchmark_concurrent_4k60_usb_ethernet.json) | Observed. Internet variance leaves contention unresolved |
| M3, same load across sleep | Device recovery | [Six USB nodes before and after, 2995 → 3108 mAh](../evidence/macos_04_sleep_wake.json) | Observed over 197 s including transitions. Counts alone cannot establish identical devices |
| M3, Samsung with Baseus 100 W | Active HDR10 | [4K60, SAM7222 → SAM7226, EDR current 1, potential 10](../evidence/macos_05_samsung_hdr10_and_dcpav_audio.json) | Inconclusive. Colors looked normal. Confirm the input signal at the TV during HDR playback |
| M3, Samsung, power order per trial unavailable | HDMI playback | [Six failures, error 1937010544](../evidence/macos_05_samsung_hdr10_and_dcpav_audio.json) | Observed failure. Cause unresolved |
| Legion 5, Windows 11, Baseus 100 W | Battery and resume | [Direct and hub samples](../evidence/README.md), [S3 events](../evidence/s3_suspend_03_power_events.json) | Charging observed. No on-wire PD measurement |
| Legion 5, Samsung after HDMI replug | HDR and audio | [10-bit HDR enabled](../evidence/samsung_tv_02_hdr10_edid_7226.json) and audible playback reported | Observed after replug. First connection was SDR |

### Interpretation and next controls

- **Windows.** The [combined run](../evidence/benchmark_concurrent_4k60_usb_ethernet.json) recorded 149.54 MB/s storage reads and 794.76 Mbps network traffic with 4K60. Repeat the battery comparison separately from the throughput benchmark.

- **Throughput.** The benchmark wrote and removed a 512 MiB temporary file. Isolated write/read rates were 71.35/153.19 MB/s. Interface RX fell from 846.48 to 515.99 Mbps with concurrent reads. The approximate 1.774 Gbps combines averages over overlapping 10.243 s USB and 10.035 s network windows. The report summarizes ten good HBR3 × 2 samples and zero interface errors. Repeat five times per condition against a local server with the same display mode.
- **Resume.** The battery gained 113 mAh between snapshots. Repeat ten cycles and compare device identity, ports, link speeds, mounts, display and network after each wake.
- **Audio.** CoreAudio enumerated Samsung, but all six playback attempts failed at `AudioQueueStart` (including stereo at 48 kHz at both 60 and 30 Hz). Working audio on Windows and Switch 2 narrows the investigation. A driver, TV, converter or firmware interaction remains possible. Compare another adapter with the same Mac, TV and cable, then another TV with this hub. Record audible output, format, power order and SOP together. The forum reference is context only.
- **Identity.** A host snapshot cannot distinguish cached values from fresh negotiation. Capture CC traffic before attributing timing or message order to firmware.

Run `python -m pytest -q tests/test_host_evidence.py` to check the published profiles, rates, sleep interval and diagnostics offline.
