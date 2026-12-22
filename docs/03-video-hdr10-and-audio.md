# 03 — Video, 4K@60Hz HDR10 & Multichannel Audio

One of the biggest practical advantages of the **Baseus BS-OH102** over other `VL103` hubs is its integrated **Realtek `"Dp1.4"` (FW `2.0`)** DisplayPort-to-HDMI 2.0b bridge.

---

## 1. Realtek `"Dp1.4"` (FW `2.0`) Hardware Capabilities (Linux DPCD)

Measured read-only via `/dev/drm_dp_aux1` on Ubuntu 26.04.1 LTS Live (`kernel 7.0.0-30-generic`):

- **Vendor OUI / ID:** `00:E0:4C` (Realtek), Device ID `"Dp1.4"`, HW `0x30`, FW `2.0` (`0x00510 = 0x28`), SST architecture (not `RTD2142` MST). *The exact part number is **inferred** as `RTD2172`-class from DPCD capabilities; it was not confirmed by reading the chip marking.*
- **DisplayPort Link:** `DP 1.4 HBR3` (`8.1 Gbps/lane`) × `MAX_LANE_COUNT = 2` (`12.96 Gbps` effective payload, Pin Assignment D — leaves 2 high-speed lanes free for `10 Gbps` USB 3.2 Gen 2).
- **HDMI Downstream:** HDMI 2.0b `600 MHz` TMDS, up to `12 bpc`, `VSC_SDP_EXT_FOR_COLORIMETRY = 1` (`0x02210 = 0x08`).
- **HDCP:** **HDCP 1.4 Repeater** (`0x68028 = 0x03`) + **HDCP 2.2/2.3 Repeater** (`0x6921D = 02 00 03`).
- **Not Supported by Silicon:** No MST (`MSTM_CAP = 0`), no DSC, no HDMI 2.1 FRL (`0x03050 = 0x00`), no CEC tunneling (`0x03000 = 0x00`), and **no VRR (`vrr_range = 0`)**.
- **Audio ELD (`/proc/asound/card1/eld#0.0`):** Passes **LPCM 6-channel (5.1) up to `192 kHz / 24-bit`** (Nintendo Switch / Switch 2 native surround format!), plus LPCM 2ch, AC-3, DD+, and Dolby TrueHD.

---

## 2. Why No Video-Chip Patch Is Needed for Switch 2 HDR10 **[Physical Evidence]**

On `RTD2142`-based hubs (e.g., Cable Matters `201031-BLK`), Switch 2's omission of the BT.2020 colorimetry flag in the DP stream causes the converter to output washed-out BT.709 colors until its external 2 MiB SPI flash is patched (`doublegate/switch2-hub-patcher`, `mkopec/switch2-hub-patcher`).

**On the Baseus BS-OH102 (`Realtek "Dp1.4"` FW `2.0`):**
- On **Windows 11 + NVIDIA `621.01`** (`DisplayConfig` / `DXGI` / `NVAPI`): verified `3840×2160 @ 59.94 Hz` (`593.41 MHz`), `YCbCr 4:2:2`, `10 bpc`, **`HDR10 PQ (ST.2084) / BT.2020`** (`11.87 Gbps` within `12.96 Gbps` HBR3 × 2 budget) + `LPCM 5.1 48 kHz` + full-screen 4K60 `AV1 10-bit HLG/BT.2020` with active HDR badge and normal colors.
- On **Nintendo Switch 2 (`23.6.0`)** with **`V7-SF-HPD2`**: Switch 2 automatically detected HDR compatibility on the Samsung 4K TV, completed the built-in HDR calibration screen, and output **4K (`2160p`) @ 60 Hz HDR10 with normal, vivid (non-washed-out) colors** — completely stock on the Realtek chip!

---

## 3. Required TV & Console Settings

1. **Nintendo Switch 2:** Go to *System Settings → Display → TV Output* and ensure **VRR is turned OFF** (the hub advertises official dock identity, so Switch 2 may show the VRR toggle even though Realtek `"Dp1.4"` has `vrr_range = 0`).
2. **4K HDR TVs (especially Samsung):** Enable **Input Signal Plus** / **HDMI UHD Color** / **Enhanced HDMI Format** on the HDMI port connected to the Baseus hub. Without it, the TV strips `600 MHz` and `BT.2020` from its EDID.
3. **HDMI Cable:** Use a certified High-Speed / Ultra High-Speed HDMI cable rated for at least `18 Gbps` (`4K@60Hz 10-bit HDR`).
