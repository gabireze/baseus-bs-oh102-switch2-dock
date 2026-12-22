# 06 — Open Items, Pending Physical Tests & Roadmap

We keep this list 100% transparent so users and contributors know exactly what has already been physically proven and what still needs testing or engineering.

---

## 1. Pending Physical Validations on `V7-SF-HPD2`

| # | Item | Current Status | What Needs Checking |
|---:|---|---|---|
| 1 | **Windows 11 / macOS laptop WITH external PD charger plugged into PD-IN** | **Pending** | Bus-powered Sink mode (no charger) stays 100% stock (`2109:0103` + `FF01` + stock `DP Status Update`). With an external PD charger plugged into PD-IN (`Source + PD3`), `V7-SF-HPD2` advertises `057E:2062` + `(057E, FF01)` + `DP Status Update = 0x1A`; needs live check that Windows/NVIDIA 4K@60Hz HDR10, USB 3.2, Ethernet, and PD laptop charging all behave smoothly. |
| 2 | **Gigabit Ethernet (`ASIX AX88179A`) & USB-A ports on Switch 2 in TV mode** | **Pending** | Confirmed working on Windows & Linux (`CDC-NCM`, ~`0.92 W`); needs live check on Switch 2 `23.6.0` in TV mode (both link speed and power budget stability with the `5.0 W` reserve). |
| 3 | **Additional chargers & TVs/monitors** | **Community welcome** | Physically verified so far on Baseus 100 W GaN (`CCXFK100CE`) + Official Nintendo Switch 2 charger + Samsung 4K HDR TV (`SAM7226`). Reports with 45 W / 65 W chargers and LG/Sony/monitor setups are welcome! |

---

## 2. Known Edge Case & Future Firmware Roadmap

### Priority A — Scenario 4 (Plugging Switch 2 While Already Locked → Unlocking)
- **Observed on `V7-SF-HPD2`:** When the Switch 2 is plugged into the hub while already asleep/locked, waking it on the first try does not bring up the TV; putting it back to sleep once and waking it again while connected immediately brings up 4K HDR10.
- **Likely cause [Hypothesis]:** While asleep on initial attach, Switch 2 either delays `0x23(0)` until wake (at which point `XDATA[0x0070].7 == 1`, triggering `sw2_cmd23_wake`'s `0x1A -> ~100 ms -> 0x9A` pulse) or skips a re-training step if `DP Status Update` / `DP Configure` ran before unlock.
- **Best diagnostic:** A USB-PD CC capture (`CY4500` / `KM003C` / `FNB58`) comparing Scenario 3 (sleep while docked → wake, which passes 100%) vs. Scenario 4 (plug while locked → wake) will pinpoint the exact VDM/HPD timing delta.

### Priority B — Optional `V8-Dual` (Laptop-With-Charger Dual-Profile Identity)
- Only needed if Pending Test #1 reveals any laptop/host that dislikes `057E:2062` or `DP Status Update = 0x1A` when an external PD charger is attached.
- **Design lesson from our `V7-Dual` vs `V7-Diag-SF` binary search:** Do **not** reuse our old `ctrl_probe_hook` (which canceled on `DR_SWAP`) or `probe_commit`; instead, port `theofficialgman/switch2-hub-patcher`'s exact `partner_identity.asm` native RX path on top of `V7-SF-HPD2`'s proven `s2_policy` + `300 ms` HPD-gate foundation.

### Priority C — Linux `fwupd` Flashing Guide
- Today, `sw2-oh102 inspect`, `verify`, and `build` run natively on Linux/macOS/Windows, while `dump`/`flash`/`restore` use Windows `winusb.dll`. Adding a verified Linux `fwupd` quirk (`VL822 06D4` + `VL103`) or `libusb` transport is a clean future contribution.
