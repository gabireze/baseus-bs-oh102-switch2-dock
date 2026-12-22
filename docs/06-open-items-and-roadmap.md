# 06 — Open Items, Pending Physical Tests & Roadmap

We keep this list fully transparent so users and contributors know exactly what has already been physically proven and what still needs testing or engineering.

---

## 1. Physical Validation Status on `V7-SF-HPD2`

| # | Item | Current Status | Notes / Next Step |
|---:|---|---|---|
| 1 | **Windows 11 laptop WITH and WITHOUT external 100 W PD charger on `V7-SF-HPD2`** | **PASS (Physically Validated)** | Verified on Lenovo Legion 5 `15IAH7H` (Windows 11 `26300`, RTX 3060): Dell `4K@60Hz SDR`, Samsung `4K@60Hz 10-bit HDR10` (`YCbCr 4:2:2 10bpc`) + HDMI audio, all 3× USB-A SuperSpeed (`149.54 MB/s`), `1 Gbps` Ethernet (`794.76 Mbps` concurrent with 4K60 HDMI), 10-minute soak (`121/121`), real S3 suspend/resume, and direct-vs-hub PD charging A/B proof (`+560 mWh` gained in ~70 s suspend). See [docs/11-host-compatibility-and-benchmarks.md](11-host-compatibility-and-benchmarks.md). |
| 2 | **Gigabit Ethernet (`ASIX AX88179A`) & USB-A ports on Switch 2 (`23.6.0`) in TV mode** | **PASS (Physically Validated)** | Verified on Switch 2 `23.6.0` with Baseus 100 W PD-IN: native Wired Ethernet connection + wired USB keyboard active simultaneously with HDMI video & audio. *(Switch OS does not mount generic USB mass storage in UI; wireless mouse dongle did not respond on HOME menu.)* |
| 3 | **macOS laptops (with & without external PD charger)** | **Pending** | Bus-powered Sink mode stays 100% stock (`2109:0103` + `FF01`); needs live macOS check with external PD-IN attached (`Source + PD3`). |
| 4 | **Additional chargers (45 W / 65 W), TVs/monitors & > 1 h Switch 2 soak** | **Pending / Community welcome** | Physically verified so far on Baseus 100 W GaN (`CCXFK100CE`), Official Nintendo Switch 2 charger, Dell `P2725QE`, and Samsung 4K HDR TV (`SAM7226`). Long-session Switch 2 thermal stability and 45 W / 65 W charger reports are welcome! |

---

## 2. Known Edge Case & Future Firmware Roadmap

### Priority A — Scenario 4 (Plugging Switch 2 While Already Locked → Unlocking)
- **Observed on `V7-SF-HPD2`:** When the Switch 2 is plugged into the hub while already asleep/locked, waking it on the first try does not bring up the TV; putting it back to sleep once and waking it again while connected immediately brings up 4K HDR10.
- **Likely cause [Hypothesis]:** While asleep on initial attach, Switch 2 either delays `0x23(0)` until wake (at which point `XDATA[0x0070].7 == 1`, triggering `sw2_cmd23_wake`'s `0x1A -> ~100 ms -> 0x9A` pulse) or skips a re-training step if `DP Status Update` / `DP Configure` ran before unlock.
- **Best diagnostic:** A USB-PD CC capture (`CY4500` / `KM003C` / `FNB58`) comparing Scenario 3 (sleep while docked → wake, which passed on every attempt observed) vs. Scenario 4 (plug while locked → wake) will pinpoint the exact VDM/HPD timing delta.

### Priority B — Optional `V8-Dual` (Laptop-With-Charger Dual-Profile Identity)
- Only needed if Pending Test #1 reveals any laptop/host that dislikes `057E:2062` or `DP Status Update = 0x1A` when an external PD charger is attached.
- **Design lesson from our `V7-Dual` vs `V7-Diag-SF` binary search:** Do **not** reuse our old `ctrl_probe_hook` (which canceled on `DR_SWAP`) or `probe_commit`; instead, port `theofficialgman/switch2-hub-patcher`'s exact `partner_identity.asm` native RX path on top of `V7-SF-HPD2`'s proven `s2_policy` + `300 ms` HPD-gate foundation.

### Priority C — Linux `fwupd` Flashing Guide
- Today, `sw2-oh102 inspect`, `verify`, and `build` run natively on Linux/macOS/Windows, while `dump`/`flash`/`restore` use Windows `winusb.dll`. Adding a verified Linux `fwupd` quirk (`VL822 06D4` + `VL103`) or `libusb` transport is a clean future contribution.
