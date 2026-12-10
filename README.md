# PythonTheHardWay

Just going through the tutorial as a refresher and to see how it is.


## So far this is good for Py2 but its a bit outdated overall.

## Software bill of materials

[`sbom.cdx.json`](sbom.cdx.json) inventories the Python exercise sources and
their SHA-256 hashes with line endings normalized to LF. The exercises have no
declared or imported third-party packages. They require an externally provided
Python 2 interpreter. The inventory covers the exercise source and leaves the
interpreter distribution, standard library, operating system, and CI tooling
outside that scope.

Use Python 3.14 from a Git checkout to update and check the inventory after
changing an exercise:

```sh
python3 scripts/generate_sbom.py
python3 scripts/generate_sbom.py --check
```

The generator flags common Python dependency manifests and dependency-loading
keywords even when the keywords occur in comments or strings. Review these hits
and update the generator to account for the dependency before regenerating.
Runtime dependency discovery is outside the scope of the check.
