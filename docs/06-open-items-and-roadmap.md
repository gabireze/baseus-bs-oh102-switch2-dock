# 06 — Open Items, Pending Physical Tests & Roadmap

We keep this list fully transparent so users and contributors know exactly what has already been physically proven and what still needs testing or engineering.

---

## 1. Physical Validation Status on `V7-SF-HPD2`

| # | Item | Current Status | Notes / Next Step |
|---:|---|---|---|
| 1 | Windows 11, Legion 5 | Charging observed | Control workload, temperature and battery state before comparing direct and hub power. +560 mWh spans S3 transitions. |
| 2 | **Gigabit Ethernet (`ASIX AX88179A`) & USB-A ports on Switch 2 (`23.6.0`) in TV mode** | **PASS (Physically Validated)** | Verified on Switch 2 `23.6.0` with Baseus 100 W PD-IN: native Wired Ethernet connection + wired USB keyboard active simultaneously with HDMI video & audio. *(Switch OS does not mount generic USB mass storage in UI; wireless mouse dongle did not respond on HOME menu.)* |
| 3 | MacBook Air M3 | 4K60 observed, HDR10 unconfirmed, audio failed | [Host controls](11-host-compatibility-and-benchmarks.md) include another HDMI adapter, another TV, input signal check, both power orders, LAN tests and repeated sleep cycles. |
| 4 | **Additional chargers (45 W), TVs/monitors, Linux `V7` & > 1 h Switch 2 soak** | **Pending / Community welcome** | Physically verified so far on Baseus 100 W GaN (`CCXFK100CE`), Dell 65 W (`LA65NM190`, `65 W → 54 W` / `15 V @ 2.67 A` on macOS), Official Nintendo Switch 2 60 W charger (`60 W → 49 W` / `15 V @ 2.67 A`), Dell `P2725QE`, and Samsung 4K HDR TV (`SAM7226`). Long-session Switch 2 thermal stability, 45 W chargers, and Linux `V7-SF-HPD2` reports are welcome! |

---

## 2. Known Edge Case & Future Firmware Roadmap

### Priority A — Scenario 4 (Plugging Switch 2 While Already Locked → Unlocking)
- **Observed on `V7-SF-HPD2`:** When the Switch 2 is plugged into the hub while already asleep/locked, waking it on the first try does not bring up the TV; putting it back to sleep once and waking it again while connected immediately brings up 4K HDR10.
- **Root-cause finding from official dock capture ([`@sap6` in `sap6/s2dock#2`](https://github.com/sap6/s2dock/discussions/2#discussioncomment-20819715) & LTT Labs CY4500 Test 2):**
  - On attach while asleep, Switch 2 does **not** hold back `0x23(0)` until wake: it sends `0x23(0)` right after attach, then sends `0x23(1)` about **3.9 s** later (dropping HPD Low, `XDATA[0x2944].7 = 0`).
  - On the **first wake only**, Switch 2 reads VDMs `0x01`, `0x02`, `0x06`, and `0x04` during a **~0.70 s** window after `0x23(0)`, and the official dock waits **0.70 s** before emitting `DP Attention 0x9A` (HPD High).
  - In `V7-SF-HPD2` (`baseus_v7_sf_hpd2.asm` line 602), because `XDATA[0x0070].7 == 1` and HPD is already Low from the `0x23(1)` ~3.9 s earlier, `sw2_wake_hpd_pump` fires `0x9A` almost immediately after `0x23(0)` — colliding with the first-wake `0x01`/`0x02`/`0x06`/`0x04` reads. Subsequent wakes skip those reads, which explains why locking and unlocking once recovers immediately.
- **Candidate fix (untested, future iteration):** Add a **~0.7 s** delay after `0x23(0)` before `sw2_wake_hpd_pump` emits `0x9A` when HPD is already Low, verify offline in `Sim8051`, and validate physically on Switch 2 (preserving `V7-SF-HPD2` untouched until physically confirmed).

### Priority B — Optional `V8-Dual` (Laptop-With-Charger Dual-Profile Identity)
- Only needed if Pending Test #1 reveals any laptop/host that dislikes `057E:2062` or `DP Status Update = 0x1A` when an external PD charger is attached.
- **Design lesson from our `V7-Dual` vs `V7-Diag-SF` binary search:** Do **not** reuse our old `ctrl_probe_hook` (which canceled on `DR_SWAP`) or `probe_commit`; instead, port `theofficialgman/switch2-hub-patcher`'s exact `partner_identity.asm` native RX path on top of `V7-SF-HPD2`'s proven `s2_policy` + `300 ms` HPD-gate foundation.

### Priority C — Linux `fwupd` Flashing Guide
- Today, `sw2-oh102 inspect`, `verify`, and `build` run natively on Linux/macOS/Windows, while `dump`/`flash`/`restore` use Windows `winusb.dll`. Adding a verified Linux `fwupd` quirk (`VL822 06D4` + `VL103`) or `libusb` transport is a clean future contribution.
