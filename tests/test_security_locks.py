"""Offline checks for the CI-only dependency inventory."""
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
audit = runpy.run_path(str(ROOT / "scripts/audit_locks.py"))
pins = audit["pins"]
digest = "--hash=sha256:" + "a" * 64


@pytest.mark.parametrize("bad", [
    "", "# comment", "-r other.txt", "dep==1", "dep==1 --hash=sha256:bad",
    "dep>=1 " + digest, "dep @ https://example.org " + digest, "dep==1 " + digest + " --no-deps",
])
def test_invalid_lock_fails_closed(bad):
    with pytest.raises(ValueError):
        pins(bad)


def test_foreign_markers_and_multiple_hashes():
    text = f'dep==1 ; sys_platform == "win32" \\\n  {digest} {digest}\ndep==2 {digest}'
    assert pins(text) == {f"dep==1 {digest} {digest}", f"dep==2 {digest}"}


def test_lock_inventory(monkeypatch):
    seen = set()

    def inspect(cmd, *, cwd, check):
        assert check and "--require-hashes" in cmd and "--disable-pip" in cmd
        assert "--strict" in cmd and Path(cmd[-1]).parent == Path(cwd)
        seen.update(Path(cmd[-1]).read_text(encoding="ascii").splitlines())

    monkeypatch.setattr(audit["subprocess"], "run", inspect)
    audit["main"]()
    assert seen == set().union(*(pins(p.read_text(encoding="utf-8"))
                                for p in ROOT.glob("requirements-*.txt")))


def test_missing_lock(monkeypatch, tmp_path):
    monkeypatch.setitem(audit["main"].__globals__, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="Missing"):
        audit["main"]()
