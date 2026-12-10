#!/usr/bin/env python3
"""Generate or check the CycloneDX SBOM for the Python exercises."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tokenize import detect_encoding


ROOT = Path(__file__).resolve().parents[1]
SBOM = ROOT / "sbom.cdx.json"
APPLICATION = "application:PythonTheHardWay"
TOOLS = {"scripts/generate_sbom.py", "tests/test_generate_sbom.py"}
MANIFESTS = {
    "conda-lock.yml", "conda-lock.yaml", "environment.yml", "environment.yaml",
    "pdm.lock", "pipfile", "pipfile.lock", "poetry.lock", "pylock.toml",
    "pyproject.toml", "setup.cfg", "setup.py", "uv.lock",
}
DEPENDENCY_MARKER = re.compile(r"\b(?:import|__import__|exec|execfile)\b")


def is_manifest(path):
    name = path.name.lower()
    return (
        name in MANIFESTS
        or re.fullmatch(r"pylock\..+\.toml", name)
        or (
            path.suffix.lower() in {".txt", ".in", ".lock"}
            and (
                name.startswith(("requirements", "constraints"))
                or {"requirements", "constraints"}.intersection(path.parts[:-1])
            )
        )
    )


def source_components():
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
    )
    components = []
    for relative in sorted(set(os.fsdecode(paths).split("\0")) - TOOLS - {""}):
        path = Path(relative)
        if is_manifest(path):
            raise ValueError(f"{relative}: add dependency manifest support to the SBOM generator")
        if path.suffix.lower() not in {".py", ".pyw"}:
            continue
        source = ROOT / path
        if source.is_symlink():
            raise ValueError(f"{relative}: inventory symlinked Python sources explicitly")
        data = source.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        try:
            encoding, _ = detect_encoding(io.BytesIO(data).readline)
            contents = data.decode(encoding)
        except (LookupError, SyntaxError, UnicodeError) as error:
            raise ValueError(f"{relative}: cannot determine Python source encoding") from error
        # Python 2 exercise syntax cannot be parsed by Python 3's AST. Flag
        # dependency-loading markers conservatively, even in comments/strings.
        match = DEPENDENCY_MARKER.search(contents)
        if match:
            line = contents.count("\n", 0, match.start()) + 1
            raise ValueError(f"{relative}:{line}: review '{match[0]}' and update the SBOM generator")
        components.append({
            "type": "file",
            "bom-ref": f"file:{relative}",
            "name": relative,
            "hashes": [{"alg": "SHA-256", "content": hashlib.sha256(data).hexdigest()}],
        })
    if not components:
        raise ValueError("No Python exercise sources found")
    return components


def render_sbom():
    return json.dumps({
        "$schema": "http://cyclonedx.org/schema/bom-1.5.schema.json",
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "metadata": {
            "component": {
                "type": "application",
                "bom-ref": APPLICATION,
                "name": "PythonTheHardWay",
                "externalReferences": [{
                    "type": "vcs",
                    "url": "https://github.com/sodejm/PythonTheHardWay",
                }],
                "components": source_components(),
            },
            "properties": [{
                "name": "PythonTheHardWay:required-runtime",
                "value": "Python 2 (externally provided, unpinned)",
            }],
        },
        "components": [],
        "dependencies": [{"ref": APPLICATION, "dependsOn": []}],
    }, indent=2) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if the committed SBOM differs")
    args = parser.parse_args()
    try:
        expected = render_sbom()
        if args.check:
            if not SBOM.is_file() or SBOM.read_text(encoding="utf-8") != expected:
                raise ValueError("sbom.cdx.json is missing or stale. Run python3 scripts/generate_sbom.py.")
        else:
            SBOM.write_text(expected, encoding="utf-8", newline="\n")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
