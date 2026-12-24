"""Offline checks for the published evidence and navigation."""
import json
import struct
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


class Page(HTMLParser):
    def __init__(self, filename):
        super().__init__()
        self.links = set()
        self.rows = []
        self.cell = None
        self.feed((SITE / filename).read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.add(dict(attrs)["href"])
        if tag == "tr":
            self.rows.append([])
        if tag == "td":
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag == "td":
            self.rows[-1].append("".join(self.cell).strip())
            self.cell = None


def test_public_register_matches_markdown_and_pages():
    register = json.loads((ROOT / "compatibility.json").read_text(encoding="utf-8"))
    fields = ("model", "vl822", "vl103", "status", "confirmed_units")
    expected = [[str(row[k]) for k in fields] for row in register["records"]]
    lines = (ROOT / "COMPATIBILITY.md").read_text(encoding="utf-8").splitlines()
    rows = [[v.strip() for v in line.strip("|").split("|")]
            for line in lines if line.startswith("|")]
    assert rows[2:] == expected
    assert Page("compatibility/index.html").rows[1:] == expected
    assert sum(row["confirmed_units"] for row in register["records"]) == 1 + register["independent_units"]


def test_resource_navigation_and_preview():
    slugs = {"press", "methodology", "compatibility"}
    sitemap = ElementTree.parse(SITE / "sitemap.xml")
    entries = {item.text for item in sitemap.findall(".//{*}loc")}
    home = next(url for url in entries if url.endswith(("switch2-dock/", "research/")))
    assert entries == {home} | {home + slug + "/" for slug in slugs}
    for folder in slugs | {""}:
        page = Page(Path(folder) / "index.html")
        prefix = "../" if folder else ""
        assert {f"{prefix}{slug}/" for slug in slugs} <= page.links
        assert any(link.endswith("/issues/new/choose") for link in page.links)
        if folder:
            assert "../" in page.links
            canonical = f'<link rel="canonical" href="{home}{folder}/">'
            for path in (SITE / folder / "index.html", SITE / f"{folder}.html"):
                assert canonical in path.read_text(encoding="utf-8")
            assert f"./{folder}/" in Page(f"{folder}.html").links
    image = (SITE / "preview.png").read_bytes()
    assert image[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", image[16:24]) == (1200, 630)
