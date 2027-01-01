Current internal library versions from PyPI:
!`python scripts/fetch_pypi_packages.py`

Rewrite `rules/python-internal-libs/rule.md` using the available package names above.
Keep all existing rule content — only update new package names references.
Then bump the `version` field in `rules/python-internal-libs/metadata.yaml` so
installed copies show an update is available.
