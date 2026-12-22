# 09 — Community Testing, Verification & Reproduction Tutorial

This tutorial shows you **exactly what to test, how to verify every layer safely, and how to reproduce every measurement** — whether you are flashing your own Baseus BS-OH102 or investigating another `VL103` hub.

---

## Part A — Pre-Flash Hardware & Revision Verification (Windows, Read-Only)

Never flash anything before confirming all four checks below:

1. **Discharge the hub:** Unplug all cables (host, charger, HDMI, Ethernet, USB) for **~10 seconds**, then connect the hub **solo** to your Windows PC.
2. **Confirm USB topology in PowerShell (read-only):**
   ```powershell
   Get-PnpDevice -PresentOnly -Status OK |
     Where-Object { $_.InstanceId -match 'VID_2109|VID_0B95|VID_1A40' } |
     Format-Table Status, FriendlyName, InstanceId -AutoSize
   ```
   You should see all 5 Baseus BS-OH102 devices (`2109:0822`, `2109:2822`, `2109:8818`, `0B95:1790`, `1A40:0101`).
3. **Double-read 512 KiB backup & inspect:**
   ```powershell
   sw2-oh102 dump --output backups\bs-oh102-stock-512k.bin
   ```
   Verify:
   - `"double_read_verified": true`
   - `"jedec_hex": "85601385"`, `"sr1": "0x00"`, `"sr2": "0x00"`
   - `"vl103_fw1"."identified_firmware": "stock_baseus_138.81.2.38"` (`CRC 0x6111`)
   - `"tail_region"."all_ff": true`
4. **Verify deterministic build:**
   ```powershell
   sw2-oh102 verify backups\bs-oh102-stock-512k.bin
   sw2-oh102 build --input backups\bs-oh102-stock-512k.bin --output build\v7_sf_hpd2.bin
   ```
   Verify `"reproducibility_verified": true`, `"output_crc16_usb": "0x2076"`, and `"output_sha256": "e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d"`.

---

## Part B — Read-Only Video / DPCD / HDR Verification on Linux Live (Optional, Zero Risk)

If you want to verify what DP-to-HDMI bridge is inside your hub (especially useful for **other Baseus batches or other `VL103` hubs**):

1. Boot an **Ubuntu Desktop Live USB** (tested with Ubuntu 26.04.1 LTS) **without `nomodeset`** so the DRM driver exposes `/dev/drm_dp_aux*`.
2. Connect your hub + HDMI cable to your 4K HDR TV/monitor and run:
   ```bash
   # 1. Confirm USB 3.2 Gen 2 (10000M) enumerates alongside 4K@60Hz video
   lsusb -t

   # 2. Identify the DP-to-HDMI bridge via DPCD 0x500 (OUI + ASCII Device ID + HW/FW rev)
   for aux in /dev/drm_dp_aux*; do
     echo "=== $aux ==="
     sudo dd if="$aux" bs=1 skip=$((0x500)) count=16 status=none 2>/dev/null | xxd
   done

   # 3. Check trained DP link rate & lane count (0x100: 0x1E = HBR3 8.1 Gbps, 0x82 = 2 lanes)
   sudo dd if=/dev/drm_dp_aux1 bs=1 skip=$((0x100)) count=4 status=none | xxd

   # 4. Check VSC SDP extended colorimetry (0x2210 bit 3 = 0x08) & HDCP (0x68028 / 0x6921D)
   sudo dd if=/dev/drm_dp_aux1 bs=1 skip=$((0x2210)) count=1 status=none | xxd
   sudo dd if=/dev/drm_dp_aux1 bs=1 skip=$((0x68028)) count=1 status=none | xxd

   # 5. Confirm multichannel LPCM 5.1 audio via ALSA ELD
   grep -H . /proc/asound/card*/eld*
   ```
   - Expected on Baseus BS-OH102: OUI `00 e0 4c` (Realtek), ASCII `"Dp1.4"`, HW `0x30`, FW `2.0`, `1e 82` (`HBR3 × 2 lanes`), `0x2210 = 0x08`, `eld_valid = 1` with `LPCM 6 channels`.

---

## Part C — Switch 2 Structured 4-Scenario Test Protocol

After flashing `V7-SF-HPD2` (and unplugging the hub for ~10 s), disable **VRR** on Switch 2, enable **Input Signal Plus / Enhanced HDMI** on your TV, connect HDMI + PD charger to the hub, and run all 4 scenarios in order:

| Test | Steps | Expected Result on `V7-SF-HPD2` |
|---|---|---|
| **Scenario 1 (Cold attach unlocked)** | Keep Switch 2 unlocked on Home Menu → plug hub into bottom USB-C port. | Console screen blanks in ~3–5 s; TV displays `2160p @ 60 Hz` HDR10 + audio directly. |
| **Scenario 2 (Hot replugs unlocked)** | Unplug hub from Switch 2 while unlocked → wait 3 s → plug back in (repeat 3×). | Direct `2160p @ 60 Hz` HDR10 + audio every single time (no lock/unlock needed). |
| **Scenario 3 (Sleep → Wake docked)** | While docked on TV, press Power to sleep → confirm TV leaves HDMI → wake Switch 2 while still connected. | TV returns directly to `2160p @ 60 Hz` HDR10 + audio. |
| **Scenario 4 (Attach locked → unlock)** | Unplug hub → put Switch 2 to sleep → plug hub in while asleep → press Power to wake. | *Known edge case:* 1st wake may show no TV signal; press Power to sleep and wake once while still connected → TV recovers immediately. |
| **Charger check** | Repeat Scenarios 1–3 with your 2nd PD charger (e.g., official Nintendo adapter + 45 W–100 W GaN). | Consistent behavior across both chargers. |
| **HDR color check** | Open Switch 2 *Display → Adjust HDR* + a colorful game on TV. | TV confirms HDR active; reds/greens look vivid and natural (not washed out / grey). |
| **Optional community tests (pending)** | 1) Plug Gigabit Ethernet + USB-A controller into hub while docked on Switch 2. 2) Test hub on Windows/macOS laptop **with** external PD charger plugged into PD-IN. | Please share your findings in a GitHub Issue! |

---

## Part D — Running Offline `Sim8051` Verification on Your Own Real Dump

Our public `pytest` suite runs on synthetic ROMs so zero vendor bytes exist in the repository. Once you have your own `backups\bs-oh102-stock-512k.bin`, you can also simulate `V7-SF-HPD2` instruction-by-instruction on **your real 32 KiB ROM** offline before flashing:

```python
from pathlib import Path
from oh102_sw2.constants import VL103_FW1_START, VL103_FW1_END
from oh102_sw2.patcher import build_v7_sf_hpd2
from oh102_sw2.sim8051 import Sim8051

backup = Path("backups/bs-oh102-stock-512k.bin").read_bytes()
stock = backup[VL103_FW1_START:VL103_FW1_END]
patched, manifest = build_v7_sf_hpd2(stock)
assert manifest["reproducibility_verified"] is True

# Verify 0x18FB Source-first DRP policy on the real ROM
sim = Sim8051(patched)
sim.iram[0x46] = 0x03; sim.iram[0x75] = 0x05; sim.iram[0x2F] = 0x01
sim.iram[0x44] = 0x04; sim.iram[0x45] = 0x03
sim.pc = 0x18FB
while sim.pc != 0x191A:
    sim.step()
assert sim.iram[0x44] == 0x05 and sim.iram[0x45] == 0x06
print("Real-ROM Sim8051 check PASSED!")
```
