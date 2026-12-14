"""Create a CycloneDX 1.5 inventory of the active base runtime for this wheel."""

import hashlib
import json
import sys
from email.parser import BytesParser
from importlib.metadata import distribution
from pathlib import Path
from urllib.parse import quote
from zipfile import ZipFile

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


def inventory(wheel: Path):
    with ZipFile(wheel) as archive:
        metadata = next(
            n for n in archive.namelist() if n.endswith(".dist-info/METADATA")
        )
        root = BytesParser().parsebytes(archive.read(metadata))
    packages = {}
    links = {}
    processed = set()

    def register(name, version):
        name = canonicalize_name(name)
        ref = f"pkg:pypi/{name}@{quote(version)}"
        packages[ref] = {
            "bom-ref": ref,
            "type": "library",
            "name": name,
            "version": version,
            "purl": ref,
        }
        links.setdefault(ref, set())
        return ref

    def visit(owner, requirements, extra=""):
        if (owner, extra) in processed:
            return
        processed.add((owner, extra))
        for spec in requirements:
            dep = Requirement(spec)
            if dep.marker and not dep.marker.evaluate({"extra": extra}):
                continue
            d = distribution(dep.name)
            if d.version not in dep.specifier:
                raise ValueError(
                    f"Runtime mismatch for {dep.name} {d.version} vs {spec}"
                )
            child = register(d.name, d.version)
            links[owner].add(child)
            for feature in sorted({""} | dep.extras):
                visit(child, d.requires or [], feature)

    ref = register(root["Name"], root["Version"])
    visit(ref, root.get_all("Requires-Dist", []))
    product = packages.pop(ref)
    product["hashes"] = [
        {"alg": "SHA-256", "content": hashlib.sha256(wheel.read_bytes()).hexdigest()}
    ]
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "metadata": {
            "component": product,
            "properties": [
                {
                    "name": "splicairn:scope",
                    "value": f"{sys.platform} Python {sys.version.split()[0]} base runtime, excluding optional profiles, models and container OS",
                }
            ],
        },
        "components": [packages[key] for key in sorted(packages)],
        "dependencies": [
            {"ref": key, "dependsOn": sorted(links[key])} for key in sorted(links)
        ],
    }


if __name__ == "__main__":
    folder = Path(__file__).resolve().parents[1] / "dist"
    (wheel,) = folder.glob("splicairn-*.whl")
    bom = inventory(wheel)
    (folder / "sbom.cdx.json").write_bytes((json.dumps(bom, indent=2) + "\n").encode())
    print(len(bom["components"]), "runtime dependencies")
