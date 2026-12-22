# 04 — Beginner-Safe Step-by-Step Guide, Restoration & Troubleshooting

> **STOP & READ FIRST:** Flashing live SPI flash carries a real risk of bricking your hub if power is lost or your hardware differs. Proceed **only** if you accept full responsibility and keep your verified 512 KiB backup safe.

---

## Prerequisites

- **Hardware:** Baseus **BS-OH102 (StarJoy 8-in-1)** USB-C hub matching `VL822 REV_06D4` + `Puya P25Q40H` (`JEDEC 856013`) + `VL103 138.81.2.38` (`SHA-256 fedf2a43...`).
- **OS for dumping/flashing:** Windows 10 or Windows 11 (uses inbox `WINUSB` driver — **do NOT install Zadig or custom drivers**).
- **OS for inspecting/building offline:** Windows, Linux, or macOS with **Python 3.10+**.
- **Optional hardware safety net (recommended for any SPI hacking):** A 3.3 V-verified `CH341A` SPI programmer + SOIC-8 test clip.

---

## Step 1 — Install `sw2-oh102` and Run the Offline Self-Test

```powershell
git clone https://github.com/gabireze/baseus-bs-oh102-switch2-dock.git
cd baseus-bs-oh102-switch2-dock
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest -v
```

Confirm all tests pass (`0` failures).

---

## Step 2 — Connect Hub Solo & Dump Your 512 KiB Factory Backup (Read-Only)

1. Unplug **everything** from the Baseus BS-OH102 (no charger, no HDMI, no Ethernet, no USB drives) and let it sit unpowered for **~10 seconds**.
2. Plug the Baseus BS-OH102 directly into a reliable USB-C port on your Windows PC.
3. Run the read-only double-verified dump:

```powershell
sw2-oh102 dump --output backups\bs-oh102-stock-512k.bin
```

4. Check the printed JSON output:
   - `"double_read_verified": true`
   - `"jedec_hex": "85601385"`, `"sr1": "0x00"`, `"sr2": "0x00"`
   - `"vl103_fw1"."identified_firmware": "stock_baseus_138.81.2.38"`
   - `"vl103_fw1"."stored_crc16_usb": "0x6111"`

> **If `"identified_firmware"` is `"unknown_or_other_revision"`, STOP!** Your hub has a different `VL103` firmware revision. Do **not** force-flash `V7-SF-HPD2`. Please open a GitHub issue with the JSON metadata (never upload the `.bin` file!) and see [docs/05-porting-to-other-vl103-hubs.md](05-porting-to-other-vl103-hubs.md).

Make a second copy of `backups\bs-oh102-stock-512k.bin` on another drive/cloud folder!

---

## Step 3 — Verify & Build `V7-SF-HPD2` Offline

```powershell
sw2-oh102 verify backups\bs-oh102-stock-512k.bin
sw2-oh102 build --input backups\bs-oh102-stock-512k.bin --output build\v7_sf_hpd2.bin --manifest build\manifest.json
```

Verify the manifest shows:
- `"reproducibility_verified": true`
- `"output_crc16_usb": "0x2076"`
- `"output_sha256": "e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d"`

---

## Step 4 — Guarded Dual-Bank Flash (~8 seconds total)

Keep the hub **completely still** on a stable USB-C port (on a laptop, plug your laptop into AC power):

```powershell
sw2-oh102 flash --backup backups\bs-oh102-stock-512k.bin --image build\v7_sf_hpd2.bin --log flash_logs\flash_v7_sf_hpd2.json --i-understand-brick-risk
```

What happens automatically:
1. **Stage 1 (Preflight):** Checks `JEDEC 856013`, `SR1/SR2 == 0x00`, live `VL822` == backup, and tail `0x30000–0x7FFFF` == `0xFF`.
2. **Stage 2 (`FW2` Stock Contingency):** Mirrors your stock `138.81.2.38` image into **`FW2` (`0x28000–0x2FFFF`)** and verifies 100% readback **before** erasing `FW1`.
3. **Stage 3 (`FW1` Write):** Writes `V7-SF-HPD2` into `FW1` (`0x20000–0x27FFF`), verifying every `4 KiB` sector immediately (auto-rolls back to stock if any sector fails).
4. **Stage 4 (Full `512 KiB` Audit):** Reads back all `524,288` bytes and confirms **`"ALL_CHECKS_PASSED": true`**.

**Only unplug the hub after `"ALL_CHECKS_PASSED": true` appears.** Let it sit unplugged for **~10 seconds** so the `VL103` cold-boots cleanly from `FW1`.

---

## Step 5 — Connecting to Nintendo Switch 2 (`23.6.0`)

1. On Switch 2, open *System Settings → Display* and make sure **VRR is OFF**.
2. On your 4K TV (especially Samsung), enable **Input Signal Plus** / **HDMI UHD Color** on the target HDMI port.
3. Connect the **HDMI cable** (TV ↔ Hub) and your **USB-C PD charger** (official Nintendo Switch 2 adapter or 45 W–100 W USB-C PD charger → Hub PD-IN port).
4. With the Switch 2 **unlocked**, plug the Baseus BS-OH102 into the **bottom USB-C port** of the Switch 2.
5. After ~3–5 seconds, the Switch 2 screen blanks and **4K@60Hz HDR10 + audio** appears on your TV!

*(If you ever plug the hub in while the Switch 2 is already locked/asleep and unlocking doesn't trigger TV output on the first try — Scenario 4 — simply press Power once to put it back to sleep while still connected, wait 2 seconds, and wake it again.)*

---

## Step 6 — Restoring Factory Stock Firmware (While WinUSB Billboard Is Active)

To revert your hub back to 100% factory stock (including erasing `FW2` back to `0xFF`):

```powershell
sw2-oh102 restore --backup backups\bs-oh102-stock-512k.bin --clear-fw2 --log flash_logs\restore_stock.json --i-understand-brick-risk
```

Unplug the hub for ~10 seconds afterward.

---

## Troubleshooting

| Symptom | Cause & Fix |
|---|---|
| `No active USB\VID_2109&PID_8818 device found` after moving hub from Switch 2 to Windows | Transient USB 2.0 descriptor lock (`VID_0000&PID_0002`) after powered session. Unplug **all** cables from the hub for **~10 seconds**, then reconnect solo to Windows (flip USB-C plug 180° if needed). |
| TV shows washed-out SDR or 1080p instead of 4K HDR | Enable **Input Signal Plus** / **Enhanced HDMI** on the TV's HDMI input and verify your HDMI cable is rated `18 Gbps`+. |
| Artifacts or blank screen when VRR is enabled on Switch 2 | Turn **VRR OFF** in Switch 2 settings (Realtek `"Dp1.4"` FW `2.0` has `vrr_range = 0`). |
| Console charges, screen blanks, no TV image after plugging while locked | Known Scenario 4 edge case: press Power to sleep and wake once while still plugged in. |
| Worst-case recovery (CRC-valid firmware hang or lost `2109:8818` enumeration) | Open enclosure, connect a **3.3 V-verified** `CH341A` + SOIC-8 clip to the `Puya P25Q40H` chip, and flash your saved `bs-oh102-stock-512k.bin` back via `flashrom` (USB-independent path, still subject to PCB and flash electrical integrity). |
