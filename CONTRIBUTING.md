# Curation

Include working software that explicitly connects its implementation to a paper on arXiv. Look for an official implementation, a method described in the README and code, or a documented adaptation. A bibliography, paper list, search feature or downloader alone is insufficient.

1. Open a candidate README and its paper. Check the relationship and select one representative ID.
2. In catalogue.json add the full repository name under approved, following the LightRAG example. For false positives add the full name to rejected. Remove a rejection to reconsider it. Add organizations by login.
3. Run `python3 -m unittest` and `python3 refresh.py` with Python 3.11+. Submit the decision and regenerated Markdown in a pull request.

## Automation

On Mondays at 05:17 UTC, manual dispatch or changes to configuration, scanner or workflow on main, Actions scans public non-forks and commits generated files. The workflow needs contents write access to main. Run locally with `GH_TOKEN="$(gh auth token)" python3 refresh.py --scan`.

state.json caches README results by push time and default branch. Delete a row to force a rescan. The scanner recognizes modern IDs in arXiv URLs, arXiv labels and BibTeX eprints. Other archives can use similar eprints. Legacy IDs and citations outside the README may be missed. Never execute candidate code.

The first scan counts matches beyond the seed as new. Subsequent scans compare against the previous inventory. README changes count changed blob hashes among previously seen repos. The latest 12 snapshots are summarized in REVIEW.md. Missing or archived approvals remain visible for review. A failed API request aborts publication except for a missing README (404). The badge reports workflow status independently of the last saved snapshot.
