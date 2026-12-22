"""Check published host evidence offline. No device access or network requests."""

import json
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"
REPORT = ROOT / "docs" / "11-host-compatibility-and-benchmarks.md"


def load(pattern):
    path, = EVIDENCE.glob(pattern)
    return json.loads(path.read_bytes())


def test_published_current_limits_and_selected_profiles():
    matrix = load("macos_01_*.json")["charger_pdo_ab_matrix"]
    profiles = [
        ("baseus_100w_ccxfk100ce", "direct", [3000, 3000, 3000, 3000, 5000]),
        ("baseus_100w_ccxfk100ce", "via_hub_hot_add", [100, 1000, 1500, 2670, 4100]),
        ("baseus_100w_ccxfk100ce", "via_hub_prepowered_replug", [100, 1000, 1500, 2670, 4100]),
        ("dell_65w_la65nm190", "direct", [3000, 3000, None, 3000, 3250]),
        ("dell_65w_la65nm190", "via_hub_settled", [800, 1780, None, 2670, 2700]),
        ("nintendo_switch2_oem_60w", "direct", [3000, 3000, None, 3000, 3000]),
        ("nintendo_switch2_oem_60w", "via_hub", [800, 1780, None, 2670, 2450]),
    ]
    lines = REPORT.read_text(encoding="utf-8").splitlines()
    for index, (source, path, currents) in enumerate(profiles, 1):
        record = matrix[source][path]
        menu = record["pdo_menu"]
        assert [(p["MaxVoltage"], p["MaxCurrent"]) for p in menu] == [
            (volts * 1000, ma) for volts, ma in zip((5, 9, 12, 15, 20), currents) if ma is not None
        ]
        chosen, = [p for p in menu if p["Index"] == record["selected_pdo_index"]]
        assert chosen["MaxVoltage"] == record["negotiated_mv"] == 20000
        assert chosen["MaxCurrent"] == record["negotiated_ma"] == currents[-1]
        assert record["watts"] * 1000 == 20 * currents[-1]
        row, = [line for line in lines if line.startswith(f"| P{index} |")]
        values = [s.strip() for s in row.strip("|").split("|")]
        assert values[2:7] == [str(ma) if ma is not None else "—" for ma in currents]
        assert values[7] == f"{record['watts']} W"


def test_available_power_vs_system_input_and_battery_state():
    matrix = load("macos_01_*.json")["charger_pdo_ab_matrix"]
    baseus = matrix["baseus_100w_ccxfk100ce"]
    for path, mw in (("via_hub_hot_add", 41083), ("via_hub_prepowered_replug", 40776)):
        snapshot = baseus[path]
        assert snapshot["watts"] == 82
        assert snapshot["system_power_in_mw"] == mw
        assert snapshot["is_charging"] is True
    nintendo = matrix["nintendo_switch2_oem_60w"]["via_hub"]
    assert nintendo["watts"] == 49
    assert nintendo["is_charging"] is False


def test_sop_and_display_state_by_observed_connection():
    captures = load("macos_01_*.json")["live_sop_discover_identity_and_hpd"]
    for key, vid, pid, active in [
        ("bus_powered_bare_no_hdmi", "0x2109", "0x0103", False),
        ("bus_powered_with_4k60_hdmi", "0x2109", "0x0103", True),
        ("prepowered_100w_cold_attach_with_4k60_hdmi", "0x057E", "0x2062", True),
        ("nintendo_60w_no_hdmi_no_phantom_monitor", "0x2109", "0x0103", False),
    ]:
        cc, = captures[key]["sop_cc"]
        assert (cc["sop_vendor_id_hex"], cc["sop_product_id_hex"]) == (vid, pid)
        assert captures[key]["dp_transport"][0]["active"] is active


def test_three_distinct_superspeed_ports_and_card_reader():
    data = load("macos_02_*.json")
    ports = data["usb_a_three_ports_superspeed"]
    assert len(ports) == len({p["location_id"] for p in ports}) == 3
    assert all(p["link_speed"] == "5 Gb/s" for p in ports)
    reader = data["sd_tf_card_reader_characterization"]
    assert (reader["vendor_id"], reader["product_id"]) == ("0x05E3", "0x0749")
    assert reader["link_speed"].startswith("480 Mb/s")
    assert reader["single_lun_verified_both_orders"] is True


def test_concurrent_rates_use_each_observation_interval():
    bench = load("macos_03_*.json")
    run = bench["stage4_concurrent"]
    usb, net = run["usb_read"], run["ethernet_download"]
    assert bench["temp_file_cleaned"] is True
    assert bench["stage1_usb_write_isolated"]["bytes"] == 512 * 1024**2
    assert run["telemetry_samples_count"] == 10
    assert run["dp_4k60_hbr3_x2_all_samples_ok"] is True
    assert (run["en5_ierrs_delta"], run["en5_oerrs_delta"]) == (0, 0)
    assert run["wall_seconds"] == pytest.approx(max(usb["seconds"], net["wall_seconds"]), abs=0.002)
    # Durations are rounded to milliseconds and rates to two decimals.
    for stage in (bench["stage1_usb_write_isolated"], bench["stage2_usb_read_isolated"], usb):
        assert stage["mb_per_s"] == pytest.approx(stage["bytes"] / stage["seconds"] / 1e6, abs=0.03)
    for stage in (bench["stage3_ethernet_isolated"], net):
        for total, rate in (("en5_iface_rx_bytes", "en5_iface_rx_mbps"), ("curl_total_bytes", "curl_aggregate_mbps")):
            assert stage[rate] == pytest.approx(8 * stage[total] / stage["wall_seconds"] / 1e6, abs=0.05)
    combined = (8 * usb["mb_per_s"] + net["en5_iface_rx_mbps"]) / 1000
    assert run["combined_data_gbps_approx"] == pytest.approx(combined, abs=0.0005)


def test_sleep_snapshot_interval_and_recovery():
    data = load("macos_04_*.json")
    start, end = [datetime.fromisoformat(data[k].replace("Z", "+00:00")) for k in ("utc_before", "utc_after")]
    assert (end - start).total_seconds() == 197
    before, after = data["before"], data["after"]
    assert after["raw_mah"] - before["raw_mah"] == after["delta_mah"] == 113
    for snapshot in (before, after):
        assert snapshot["usb_nodes_count"] == 6
        assert snapshot["adapter_watts"] == 82
        assert snapshot["dp"][0]["active"] is True
        assert snapshot["dp"][0]["lane_count"] == 2


def test_samsung_edr_and_all_six_audio_failures():
    data = load("macos_05_*.json")
    display = data["display_hdr10"]
    assert (display["pixels"], display["refresh_hz"]) == ("3840 x 2160", 60)
    tv, = [d for d in display["nsscreen_edr_hdr_on"] if d["name"] == "SAMSUNG"]
    assert (tv["curEDR"], tv["maxPotentialEDR"], tv["refEDR"]) == (1, 10, 0)
    cases = data["hdmi_audio_macos26_limitation"]["diagnostics"]["afplay_matrix"]
    assert len(cases) == 6
    assert {case["format"] for case in cases} == {
        "6ch_48kHz_24bit_60Hz_HDR", "6ch_44.1kHz_24bit_60Hz_HDR",
        "2ch_44.1kHz_20bit_60Hz_HDR", "2ch_44.1kHz_20bit_60Hz_after_killall_coreaudiod",
        "2ch_48kHz_16bit_60Hz", "2ch_48kHz_16bit_30Hz",
    }
    for case in cases:
        assert case["result"] == "AudioQueueStart failed (stop) / 1937010544", case["format"]


def test_windows_battery_rates_by_mode():
    for index, expected in enumerate((1201.3, 368.9, 1241.3), 1):
        data = load(f"power_ab_0{index}_*.json")
        assert len(data["samples"]) == data["samples_count"] == 15
        mean = sum(s["charge_rate_mw"] for s in data["samples"]) / 15
        assert round(mean, 1) == data["avg_charge_mw"] == expected
