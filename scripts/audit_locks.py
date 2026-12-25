"""Audit every locked version, including pins for other platforms and Python minors."""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIN = re.compile(r"([a-zA-Z0-9][a-zA-Z0-9_.-]*==[a-zA-Z0-9.+!-]+)(?:\s*;.+)?")
HASH = re.compile(r"--hash=sha256:[0-9a-f]{64}")


def pins(text: str) -> set[str]:
    """Accept only hashed, exact requirements in this repository's uv lock format."""
    result = set()
    for entry in text.replace("\\\n", " ").splitlines():
        entry = entry.partition("#")[0].strip()
        if not entry:
            continue
        requirement, *digests = re.split(r"\s+(?=--hash=)", entry)
        match = PIN.fullmatch(requirement.strip())
        if not match or not digests or not all(HASH.fullmatch(h.strip()) for h in digests):
            raise ValueError("Expected a version pin and SHA-256 hashes")
        result.add(" ".join([match[1], *digests]))
    if not result:
        raise ValueError("Empty lock")
    return result


def main() -> None:
    locks = sorted(ROOT.glob("requirements-*.txt"))
    required = {"requirements-" + kind + ".txt" for kind in ("ci", "coverage", "fuzz", "security")}
    if not required.issubset({p.name for p in locks}):
        raise ValueError("Missing required lock")
    packages = set()
    for lock in locks:
        versions = pins(lock.read_text(encoding="utf-8"))
        print(f"{lock.name}: {len(versions)} pins", flush=True)
        packages.update(versions)
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / "pins.txt"
        target.write_text("\n".join(sorted(packages)) + "\n", encoding="ascii")
        subprocess.run(
            [sys.executable, "-I", "-m", "pip_audit", "--strict", "--disable-pip",
             "--require-hashes", "--progress-spinner", "off", "-r", str(target)],
            cwd=directory, check=True,
        )


if __name__ == "__main__":
    main()
