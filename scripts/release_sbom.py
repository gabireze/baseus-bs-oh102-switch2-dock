"""Generate the CycloneDX release inventory from the actual wheel and sdist."""
import hashlib
import json
import sys
import tarfile
import tomllib
import zipfile
from email.parser import BytesParser
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


def file_component(name, data):
    return {
        "type": "file", "name": name, "bom-ref": "file:" + name,
        "hashes": [{"alg": "SHA-256", "content": hashlib.sha256(data).hexdigest()}],
    }


def inventory(dist, project):
    name, version = project["name"], project["version"]
    if project.get("dependencies"):
        raise ValueError("Review the runtime dependency inventory before release")
    wheel, = dist.glob("*.whl")
    source, = dist.glob("*.tar.gz")
    components = [file_component(p.name, p.read_bytes()) for p in (wheel, source)]
    with zipfile.ZipFile(wheel) as archive, tarfile.open(source, "r:gz") as tar:
        meta, = [n for n in archive.namelist() if n.endswith(".dist-info/METADATA")]
        info, = [m for m in tar if m.name.endswith("/PKG-INFO") and m.name.count("/") == 1]
        for data in (archive.read(meta), tar.extractfile(info).read()):
            message = BytesParser().parsebytes(data)
            if canonicalize_name(message["Name"]) != name or message["Version"] != version:
                raise ValueError("Archive metadata differs from the reviewed project")
            for item in message.get_all("Requires-Dist", []):
                if str(Requirement(item).marker) != 'extra == "dev"':
                    raise ValueError("Unexpected package dependency")
        for member in sorted(archive.namelist()):
            if not member.endswith("/"):
                components.append(file_component(member, archive.read(member)))
    refs = [item["bom-ref"] for item in components]
    if len(set(refs)) != len(refs):
        raise ValueError("Duplicate file identity")
    purl = f"pkg:pypi/{name}@{version}"
    return {
        "bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
        "metadata": {"component": {
            "type": "application", "name": name, "version": version,
            "bom-ref": purl, "purl": purl, "licenses": [{"license": {"id": "MIT"}}],
        }},
        "components": components,
        "dependencies": [{"ref": purl, "dependsOn": []}],
    }


if __name__ == "__main__":
    dist = Path(sys.argv[1])
    project = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))["project"]
    output = dist / "sbom.cdx.json"
    document = inventory(dist, project)
    if "--check" in sys.argv:
        if json.loads(output.read_bytes()) != document:
            raise SystemExit("SBOM differs from the packages")
    else:
        output.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
