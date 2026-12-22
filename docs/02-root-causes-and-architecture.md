# 02 — Root Causes & `VL103 138.81.2.38` Firmware Architecture

This document explains the three hardware/firmware root causes uncovered in the **Baseus BS-OH102 `VL103` (`138.81.2.38`)** 8051 ROM during the Switch 2 (`23.6.0`) campaign, how `V7-SF-HPD2` resolves them, and why the pre-`DR_SWAP` dual-profile probe failed on physical hardware.

---

## 1. Root Cause #1 — Sink-First DRP Race (`0x18FB–0x1917`) **[Static Analysis + Physical Evidence]**

In stock `138.81.2.38`, the main loop block at `0x18FB–0x1917` configures upstream Port A when external power is present on Port B (`@0x75 == 0x05`):

- Stock sets `bit 0x3A`, `0x41 = 0x08`, `0x44 = 0x04` (Sink-first DRP), and `0x45 = 0x03` (`Unattached.SNK`, presenting `Rd`).
- **Why this broke Switch 2 docking (~80% failure rate in `V7-Diag-SW2`):** Because Nintendo Switch 2 is also Dual-Role Power (DRP), presenting `Rd` caused the Switch 2 to attach as Power Source first (`0x36.0 == 0`), query `Discover Identity` *before* `PR_Swap`, receive stock `2109:0103` (due to our Sink safety guard `jnb 0xe0, id_stock`), and reject TV mode — even after `PR_Swap` switched power direction and began charging the console.
- **Fix (`s2_policy` at `0x18FB → 0x7D60`):** Adapted from `theofficialgman`'s `switch1_power.asm` to Baseus's exact register map (`bit 0x3A`, `@0x75`, `0x2F`/`0x30`, `0x41`/`0x44`/`0x45`/`0x46`). Whenever Port A is unattached (`0x46 ∈ {0x03, 0x06}`) AND Port B has negotiated a PD contract (`@0x75 == 0x05` and `0x2F | 0x30 != 0`), Port A switches to **Source-preferred DRP (`0x44 = 0x05`, `0x45 = 0x06`, `Unattached.SRC`)** — matching the official dock. Removing the charger automatically reverts to stock Sink-first (`0x44 = 0x04`, `0x45 = 0x03`).
- **Measured impact:** Authentication jumped from ~1/5 intermittent (`V7-Diag-SW2`) to **6/6 consecutive successes** in `V7-Diag-SF` (3 per charger) and every attempt observed afterwards in `V7-SF-HPD` and `V7-SF-HPD2` (single unit, small manual sample).

---

## 2. Root Cause #2 — Silent `300 ms` `DP Attention` Drop (`XDATA[0x0070].7`, `0x1451–0x1457`) **[Static Analysis + Physical Evidence]**

Disassembly of Baseus `138.81.2.38` exposed a three-routine interaction controlling DisplayPort HPD reporting:

1. On USB-C disconnect, **`0x3453`** clears `XDATA[0x0070].7 = 0`.
2. On `DP Configure`, **`0x0F5A–0x0F61`** activates DP (`bit 0x38 = 1`) and arms a **`300 ms` timer** (`@0x98 = 0x012C`). Only when that `300 ms` timer expires does **`0x19A7–0x19AD`** set `XDATA[0x0070].7 = 1`.
3. Meanwhile, the `DP Attention` dispatcher at **`0x1451–0x145F`** clears `bit 0x1B` *first*, then tests `XDATA[0x0070].7` (`JNB 0xE7, 0x1460`) — **silently discarding `DP Attention`** if `XDATA[0x0070].7 == 0`!

- **Why this broke hot replugs in `V7-SF-HPD`:** On attach and hot replugs, Switch 2 sends proprietary command `0x23(0)` within ~50 ms (long before `300 ms`). Asserting `bit 0x1B = 1` immediately caused `0x1451–0x1457` to clear `bit 0x1B` without ever queuing `XDATA[0x2BEB] = 0xAF` (`DP Attention 0x9A`). Locking and unlocking later happened at `t > 300 ms` (when `XDATA[0x0070].7 == 1`), which is why lock → unlock always worked!
- **Fix in `V7-SF-HPD2` (`sw2_wake_hpd_pump` @ `0x7630`):** Holds `SLEEP_WAKE_PEND (XDATA[0x2BE2] = 1)` across `Src_Ready` polls (`0x13C3`) until **all five preconditions** hold:
  1. `bit 0x38 == 1` (`DP Configure` completed),
  2. `bit 0x25 == 1` (stock ~100 ms `DP Attention` debounce window open),
  3. `bit 0x1B == 0` (no prior Attention in flight),
  4. **`XDATA[0x0070].7 == 1`** (`t >= 300 ms` — guaranteed to pass `0x1457`!), and
  5. `XDATA[0x2BEB] == 0` (PD TX queue idle).
  Only then does it assert `0x2944 |= 0x80` (`0x9A` HPD High), `0x294A = 2`, `0x2949 = 2`, `setb 0x21`, and `setb 0x1B`.

---

## 3. Root Cause #3 — Stale HPD High in `DP Status Update` (`0x0F46 → 0x7DC0`) **[Static Analysis + Physical Evidence]**

As measured on the official Nintendo Switch 2 dock (`sap6/s2dock`), the official dock responds to `DP Status Update` with **`0x1A` (DP Connected, HPD Low)**, receives `DP Configure`, and only *afterward* emits `DP Attention 0x9A` (HPD High).

- On Baseus `138.81.2.38`, `dp_status_hook` (`0x0F46 → 0x7DC0`) enforces `0x1A` (HPD Low) in `Source + PD 3.0` before calling stock `0x342B`, eliminating stale HPD High across rapid replugs.
- In bus-powered **Sink mode** (no PD charger) or **PD 2.0**, `dp_status_hook` passes straight through to stock `0x342B`.
- Combined with `sw2_cmd23_wake` (which emits `0x1A` Low first if `0x0070.7 == 1` and HPD is already High, letting stock `bit 0x25` debounce space ~100 ms before `0x9A`), Scenarios 1, 2, and 3 worked directly on every attempt observed on the author's unit.

---

## 4. Nintendo Switch 2 6-Stage VDM Handshake Implemented in `V7-SF-HPD2`

| Stage | Trigger / Message | `V7-SF-HPD2` Reply (`Source + PD 3.0`) |
|---|---|---|
| 1 | `Discover Identity` (`0x0C99`) | 6 VDOs: `IDHeader=0x5460057E`, `Cert=0`, `Product=0x20620000`, `UFP=0x65000031`, `Trailing=0` |
| 2 | `Discover SVIDs` (`0x0D19`) | `0x057E` (Nintendo) + `0xFF01` (DisplayPort) + terminator |
| 3 | `Discover Modes` / `Enter Mode` / `Exit Mode` (`0x057E`, pos 1) | Structured VDM ACK; sets/clears `NINTENDO_MODE` (`IRAM 0x5C` bit 1) |
| 4 | Unstructured VDM `0x057E0001` cmd `0x01`, `0x20`, `0x29`, `0x41`, `0x44`, `0x49`, `0x51`, `0x131` | Exact official-dock ACK/echo formats (`0x01 → 03 05 01 03`) |
| 5 | Unstructured VDM `0x057E0001` cmd `0x02` | `6E 00 03 00` (`0x0003006E`, required for Switch 2 OS 23.0+) |
| 6 | Unstructured VDM `0x057E0001` cmd `0x04` & `0x06` | 16-byte version tables (`0x7D40` / `0x7D50`) |
| Sleep/Wake | Unstructured VDM `0x057E0001` cmd `0x23(1)` / `0x23(0)` / 3rd `0x20` | `0x23(1)` → immediate `DP Attention 0x1A` (HPD Low); `0x23(0)` or 3rd `0x20` → `DP Attention 0x9A` (HPD High) gated safely by `XDATA[0x0070].7` |

---

## 5. Why the Pre-`DR_SWAP` Dual-Profile Probe Failed (`V6` / `V7-Dual`) **[Physical Evidence + Hypothesis]**

Direct binary-search comparison between **`V7-Dual`** (0/N successes) and **`V7-Diag-SF`** (6/6 consecutive successes) — whose **only** difference was enabling/disabling the pre-`DR_SWAP` `Discover Identity` probe — proved that our custom pre-`DR_SWAP` probe was preventing `SW2_CONFIRMED` on Switch 2 `23.6.0`.

Likely factors **[Hypothesis — no USB-PD analyzer capture yet]**:
1. In `V6-5W` / `V6-5W-PlanB`, `lcall 0x691F` stalled `18 ms` before sending `Discover Identity`, and `arb_check` aborted permanently if any packet arrived during that window.
2. In `V7-Dual`, `ctrl_probe_hook` (`0x1376`) permanently canceled the probe (`PROBE_DONE = 1, SW2_CONFIRMED = 0`) if the Switch 2 sent `DR_SWAP (0x09)` or `Get_Source_Cap (0x07)` before replying to `Discover Identity`, and used a custom TX strobe (`probe_commit`) instead of the native RX path used by `theofficialgman`'s `partner_identity.asm`.

If a future `V8-Dual` build is needed for laptops *with* an external PD charger plugged into PD-IN, porting `partner_identity.asm`'s exact RX path on top of `V7-SF-HPD2` is the recommended starting point (see [docs/06-open-items-and-roadmap.md](06-open-items-and-roadmap.md)).
