"""Verify built wheel and sdist artifacts in isolated virtual environments outside the repository."""
from __future__ import annotations

import argparse
import subprocess
import sys
import tarfile
import tempfile
import venv
import zipfile
from pathlib import Path

EXPECTED_ASM_NAME = "baseus_v7_sf_hpd2.asm"


def _venv_bin(venv_dir: Path, name: str) -> Path:
    if sys.platform == "win32":
        return venv_dir / "Scripts" / f"{name}.exe"
    return venv_dir / "bin" / name


def _check_archive_members(wheel: Path, sdist: Path) -> None:
    with zipfile.ZipFile(wheel, "r") as zf:
        wheel_names = zf.namelist()
    expected = f"oh102_sw2/asm/{EXPECTED_ASM_NAME}"
    if expected not in wheel_names:
        raise AssertionError(f"Wheel {wheel.name} is missing {expected}")

    with tarfile.open(sdist, "r:gz") as tf:
        sdist_names = tf.getnames()
    if not any(n.endswith(f"/src/oh102_sw2/asm/{EXPECTED_ASM_NAME}") for n in sdist_names):
        raise AssertionError(f"sdist {sdist.name} is missing src/oh102_sw2/asm/{EXPECTED_ASM_NAME}")
    if not any(n.endswith(f"/firmware/vl103_138_81_2_38/{EXPECTED_ASM_NAME}") for n in sdist_names):
        raise AssertionError(f"sdist {sdist.name} is missing firmware/vl103_138_81_2_38/{EXPECTED_ASM_NAME}")


def _verify_artifact(mode: str, artifact: Path, repo_root: Path, expected_version: str) -> None:
    with tempfile.TemporaryDirectory(prefix=f"oh102_sw2_{mode}_") as tmp_str:
        tmp = Path(tmp_str)
        venv_dir = tmp / "venv"
        work_dir = tmp / "work"
        work_dir.mkdir(parents=True, exist_ok=True)

        venv.create(venv_dir, with_pip=True)
        vpy = _venv_bin(venv_dir, "python")
        vcli = _venv_bin(venv_dir, "sw2-oh102")

        install = [str(vpy), "-m", "pip", "install", "--quiet"]
        if mode == "sdist":
            subprocess.run(
                install + ["--require-hashes", "--only-binary=:all:", "-r",
                           str(repo_root / "requirements-ci.txt")],
                check=True,
            )
        subprocess.run(
            install + ["--no-index", "--no-deps", "--no-build-isolation", str(artifact)],
            check=True,
        )
        subprocess.run([str(vpy), "-m", "pip", "check"], check=True)

        ver_out = subprocess.run(
            [str(vcli), "--version"],
            cwd=str(work_dir),
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        if expected_version not in ver_out:
            raise AssertionError(f"{mode}: expected version {expected_version!r} in {ver_out!r}")

        # Exercise the installed CLI with a synthetic erased bank outside the checkout.
        import json
        bank = work_dir / "erased.bin"
        bank.write_bytes(bytes([255]) * 32768)
        output = subprocess.run(
            [str(vcli), "report", str(bank)], cwd=str(work_dir),
            capture_output=True, text=True, check=True,
        )
        result = json.loads(output.stdout)
        if (result["banks"]["standalone"]["identity"] != "erased"
                or result["hardware_compatibility"] != "not_assessed"):
            raise AssertionError(f"{mode}: unexpected offline report")

        probe_code = f"""
from pathlib import Path
import oh102_sw2
from oh102_sw2.constants import VL103_IMAGE_SIZE
from oh102_sw2.crc import patch_vl103_crc, verify_vl103_crc
from oh102_sw2.patcher import V7_SF_HPD2_HOOKS, build_v7_sf_hpd2, load_v7_asm_source

repo = Path({str(repo_root)!r}).resolve()
pkg_path = Path(oh102_sw2.__file__).resolve()
assert repo not in pkg_path.parents, f"Imported from repo instead of isolated venv: {{pkg_path}}"
assert oh102_sw2.__version__ == {expected_version!r}

bundled = load_v7_asm_source()
repo_copy = (repo / "firmware" / "vl103_138_81_2_38" / {EXPECTED_ASM_NAME!r}).read_text(encoding="utf-8")
assert bundled == repo_copy, "Bundled baseus_v7_sf_hpd2.asm differs from repo firmware/"

rom = bytearray(b"\\xff" * VL103_IMAGE_SIZE)
rom[0x0000:0x7000] = b"\\x00" * 0x7000
for hook in V7_SF_HPD2_HOOKS:
    rom[hook.offset : hook.offset + len(hook.expected_old)] = hook.expected_old
patch_vl103_crc(rom)

patched, manifest = build_v7_sf_hpd2(bytes(rom), allow_synthetic=True)
ok, stored, calc = verify_vl103_crc(patched)
assert ok and stored == calc and manifest["hook_count"] == 11

print(f"{mode}: isolated verification passed ({{pkg_path}})")
"""
        subprocess.run([str(vpy), "-c", probe_code], cwd=str(work_dir), check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify built wheel and sdist in isolated venvs")
    parser.add_argument("--dist-dir", type=Path, required=True, help="Directory containing built .whl and .tar.gz")
    parser.add_argument("--version", default="0.1.7", help="Expected package version")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    wheels = sorted(args.dist_dir.glob("*.whl"))
    sdists = sorted(args.dist_dir.glob("*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise SystemExit(f"Expected 1 wheel and 1 sdist in {args.dist_dir}, found {wheels} and {sdists}")

    _check_archive_members(wheels[0], sdists[0])
    print(f"Archive contents verified: {wheels[0].name} and {sdists[0].name}")
    _verify_artifact("wheel", wheels[0], repo_root, args.version)
    _verify_artifact("sdist", sdists[0], repo_root, args.version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
