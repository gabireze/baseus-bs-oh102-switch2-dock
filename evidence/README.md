# Sanitized Primary Evidence (`Baseus BS-OH102` + `V7-SF-HPD2`)

This directory contains **sanitized primary flash logs, DPCD/EDID/ELD captures, concurrent benchmarks, S3 suspend/resume snapshots, and USB-PD A/B battery measurements** collected on the author's **single** Baseus BS-OH102 unit (`VL822 REV_06D4`, `VL103 138.81.2.38`, `Puya P25Q40H`, Realtek `"Dp1.4"` FW `2.0`, ASIX `AX88179A`, Terminus `1A40:0101`).

> **Privacy & IP Hygiene:** Zero proprietary firmware dumps, zero HDCP private keys, zero serial numbers, zero MAC addresses, zero local IP addresses, and zero personal paths are included. Unrelated personal audio endpoints were omitted from the Samsung TV PnP snapshots.

## Files Included

| File | Collection Host / Method | What It Documents |
|---|---|---|
| [`flash_v7_sf_hpd2_log.json`](flash_v7_sf_hpd2_log.json) | Windows 11 WinUSB SPI (`2109:8818`) | Physical guarded flash log of `V7-SF-HPD2` (`CRC 0x2076`, `SHA-256 e63a4109...`) into `FW1` with verified stock `138.81.2.38` in `FW2`, all 8× `4 KiB` sectors verified on attempt #1, and full `512 KiB` audit `ALL_CHECKS_PASSED = true`. |
| [`dpcd_realtek_dp14.json`](dpcd_realtek_dp14.json) | Ubuntu 26.04.1 LTS Live, `/dev/drm_dp_aux1` | Read-only VESA DPCD dump identifying Realtek OUI `00:E0:4C`, `"Dp1.4"`, HW `0x30`, FW `2.0`, `HBR3 x 2`, `VSC_SDP`, HDCP 1.4/2.2/2.3 Repeater, `MSTM_CAP=0`, `FRL=0`. |
| [`edid_summary_dell_vs_samsung.json`](edid_summary_dell_vs_samsung.json) | Ubuntu 26.04.1 LTS Live | Decoded 256-byte EDID summary comparing `Dell P2725QE` (SDR) and `SAMSUNG` TV (with and without *Input Signal Plus*). |
| [`audio_eld_samsung.txt`](audio_eld_samsung.txt) | Ubuntu 26.04.1 LTS Live, `/proc/asound/card1/eld#0.0` | Raw ALSA ELD confirming `LPCM 5.1` up to `192 kHz / 24-bit`, `LPCM 2ch`, `AC-3`, `E-AC-3`, and `Dolby TrueHD`. |
| [`benchmark_concurrent_4k60_usb_ethernet.json`](benchmark_concurrent_4k60_usb_ethernet.json) | Windows 11 (`Lenovo Legion 5 15IAH7H`, `V7-SF-HPD2`) | Read-only USB 3.2 Gen 1 sequential read (`149.54 MB/s`) concurrent with `794.76 Mbps` HTTPS over `ASIX AX88179A` while driving `4K@60Hz` HDMI + 100 W PD-IN. |
| [`samsung_tv_01_initial_edid_7222.json`](samsung_tv_01_initial_edid_7222.json) | Windows 11 (`DisplayConfig` + WMI) | Initial Samsung TV attach on `V7-SF-HPD2` (`SAM7222`, `3840x2160 @ 60.0 Hz`, `YCBCR420 8bpc`, HDR supported / disabled). |
| [`samsung_tv_02_hdr10_edid_7226.json`](samsung_tv_02_hdr10_edid_7226.json) | Windows 11 (`DisplayConfig` + WMI) | Post-HDMI-replug Samsung TV on `V7-SF-HPD2` (`SAM7226`, `3840x2160 @ 59.94 Hz`, `YCBCR422 10bpc`, `advanced_color_enabled = true`, `240 nits` SDR white, HDMI audio endpoint `OK`). |
| [`s3_suspend_01_before.json`](s3_suspend_01_before.json), [`s3_suspend_02_after.json`](s3_suspend_02_after.json), [`s3_suspend_03_power_events.json`](s3_suspend_03_power_events.json) | Windows 11 (PnP + WMI + `Get-WinEvent`) | Full-load S3 suspend/resume (~70 s sleep, `Kernel-Power 42/107` + `Power-Troubleshooter 1`): `6/6` PnP devices, Dell 4K60, `1 Gbps` Ethernet (`0` RX errors), `exFAT` USB drive, and `+560 mWh` battery gain (`68% -> 69%`). |
| [`power_ab_01_direct_baseus100w.json`](power_ab_01_direct_baseus100w.json), [`power_ab_02_via_hub_v7_baseus100w.json`](power_ab_02_via_hub_v7_baseus100w.json), [`power_ab_03_via_hub_v7_quiet_mode.json`](power_ab_03_via_hub_v7_quiet_mode.json) | Windows 11 WMI `BatteryStatus` (15 samples / 30 s each) | Controlled direct-vs-hub 100 W USB-PD A/B battery surplus study (`1.20 W` direct Performance vs `0.37 W` hub Performance vs `1.24 W` hub Quiet). |
