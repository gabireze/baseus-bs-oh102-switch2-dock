# 05 — Porting Guide for Other `VL103` / `VL822` / `VL817` USB-C Hubs

Many USB-C hubs from Baseus, Anker, UGREEN, Cable Matters, Lenovo, SSK, and generic OEMs use the same **VIA Labs `VL103` (8051)** USB-C PD controller paired with a **`VL817` or `VL822`** USB hub and a shared 512 KiB SPI flash.

If your hub has a **different `VL103` firmware revision** (for example, `10.48.x.x` or another `138.81.x.x` build), **do NOT flash `V7-SF-HPD2` directly**. Instead, use the methodology and ROM signature comparison below to port the fixes safely to your exact dump!

---

## 1. Cross-Revision Anchor Comparison (`Cable Matters 10.48.3.22` vs `Baseus 138.81.2.38`)

Notice how VIA Labs' `VL103` SDK keeps almost identical 8051 logic across firmware families, shifting only code offsets and a handful of bit/XDATA addresses:

| Mechanism / Routine | Cable Matters `10.48.3.22` | Baseus `138.81.2.38` | How to Find It in Another `VL103` ROM |
|---|---|---|---|
| **SPI Bank Geometry** | `FW1` (`32 KiB`, `CRC-16/USB` at `0x7FFE`) | `FW1 0x20000`, `FW2 0x28000` (`CRC-16/USB` at `0x7FFE`) | Verify `CRC-16/USB(rom[:-2]) == u16le(rom[-2:])` |
| **Free Code Cave** | `0x7000–0x7FFD` (`0xFF`) | `0x7000–0x7FFD` (`0xFF`) | Inspect tail of 32 KiB image before `0x7FFE` |
| **Sink-First DRP Policy (`s2_policy`)** | `0x1E34–0x1E52` (`bit 0x3B`) | `0x18FB–0x1917` (`bit 0x3A`) | Search for `MOV 0x41, #0x08; MOV 0x44, #0x04; MOV 0x45, #0x03` (`75 41 08 75 44 04 75 45 03`) |
| **HPD Attention Pending / HPD High Bits** | `bit 0x1C` / `bit 0x22` | **`bit 0x1B`** / **`bit 0x21`** | Search for `MOV DPTR, #0x2BEB; MOV A, #0xAF; MOVX @DPTR, A` (`90 2B EB 74 AF F0`) and inspect the preceding `CLR <bit>` |
| **`300 ms` HPD-Enable Gate (`XDATA[0x0070].7`)** | Check near `0xAF` dispatcher | **`0x1451–0x1457`** (`CLR 0x1B; MOV DPTR,#0x0070; MOVX A,@DPTR; JNB 0xE7,...`) | Look right above `MOV A, #0xAF` for `MOV DPTR, #0x0070` (`90 00 70 E0 30 E7`)! |
| **`DP Status Update` Hook** | Near `0x342B` equivalent | **`0x0F46`** (`LCALL 0x342B`) | Search for reads of `DP_STATE` (`XDATA 0x2944`) packing into TX buffer `0x1026` |
| **`Discover Identity` & `Discover SVIDs`** | `patch_identity_vid.py` / `patch_svid.py` | **`0x0C99`** (`7F 05 12 55 3B`) & **`0x0D19`** (`7F 02 12 55 3B`) | Search for `MOV R7, #0x05; LCALL <vdm_hdr>` and `MOV R7, #0x02; LCALL <vdm_hdr>` + VID `09 21` (`2109`) / SVID `01 FF` (`FF01`) |
| **Source Data Router (VDM Dispatch)** | `target_responder.asm` | **`0x5B3A`** (`E5 2C 24 DE`: `MOV A, 0x2C; ADD A, #0xDE`) | Search for `E5 2C 24 DE` (`0x2C` = decoded PD msg type, `0x2F` = VDM) |
| **15 V Power Reserve Divider** | `power_15v.asm` | **`0x2FCC` / `0x2FD3`** (`LCALL 0x2887`) | Search for PDO table base `0x2868` (`stride 7`, index in `IRAM 0x67`) and `0x012C` (`15.0 V`) |
| **PD TX Trigger & SOP Bit** | `bit 0x42` | **`bit 0x40`** + `LCALL 0x632C` | Search for writes to `XDATA 0x103E` (`90 10 3E`) |

---

## 2. Checking Your Video Converter Before Patching `VL103`

Before spending time patching `VL103`, boot a Linux Live USB (e.g., Ubuntu) and read your DP-to-HDMI bridge's DPCD over `/dev/drm_dp_aux*`:

```bash
# 1. Read 3-byte IEEE OUI at DPCD 0x500 (00e04c = Realtek, 001cf8 = Parade, etc.)
sudo dd if=/dev/drm_dp_aux0 bs=1 skip=$((0x500)) count=16 status=none | xxd

# 2. Check MAX_LINK_RATE / MAX_LANE_COUNT (0x001..0x002) and VSC_SDP_EXT_FOR_COLORIMETRY (0x2210)
sudo dd if=/dev/drm_dp_aux0 bs=1 skip=$((0x000)) count=16 status=none | xxd
```

- **Realtek `"Dp1.4"` (OUI `00:E0:4C`, FW `2.0`, SST, inferred `RTD2172`-class):** Worked out-of-the-box for 4K@60Hz HDR10 with no visible wash-out on Switch 2 (author's unit) — **no video-chip patch needed!**
- **Realtek `RTD2142` (MST, e.g., Cable Matters `201031-BLK`):** Outputs washed-out BT.709 HDR on Switch 2 unless you also apply the `RTD2142` AVI InfoFrame patch from `mkopec/switch2-hub-patcher`.

---

## 3. Safe Porting Checklist

1. Dump the **entire** SPI flash twice (`sw2-oh102 dump` or `fwupdtool --plugins vli firmware-dump` on Linux) and confirm both reads match byte-for-byte.
2. Check if your hub has an empty `FW2` bank (`0x28000–0x2FFFF == 0xFF`). **Always mirror verified stock to `FW2` before writing `FW1`.**
3. Keep an external **3.3 V SPI programmer (`CH341A` + SOIC-8 clip)** on hand when testing a newly ported revision for the first time.
4. Simulate **every single hook** in `Sim8051` against your real stock ROM before flashing a single byte!
5. Keep bus-powered **Sink mode (`0x36.0 == 0`) 100% stock** so plugging the hub solo into a PC/Mac always retains normal `2109:0103` identity.
