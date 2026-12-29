# Curation

Include working software that explicitly connects its implementation to a paper on arXiv. Look for an official implementation, a method described in the README and code, or a documented adaptation. A bibliography, paper list, search feature or downloader alone is insufficient.

1. Open a candidate README and its paper. Check the relationship and select one representative ID.
2. In catalogue.json add the full repository name under approved, following the LightRAG example. For false positives add the full name to rejected. Remove a rejection to reconsider it. Add organizations by login.
3. Run `python3 -m unittest` and `python3 refresh.py` with Python 3.11+. Submit the decision and regenerated Markdown in a pull request.

## Automation

On Mondays at 05:17 UTC, manual dispatch or changes to configuration, scanner or workflow on main, Actions scans public non-forks and commits generated files. The workflow needs contents write access to main. Run locally with `GH_TOKEN="$(gh auth token)" python3 refresh.py --scan`.

state.json caches README results by push time and default branch. Delete a row to force a rescan. The scanner recognizes modern IDs in arXiv URLs, arXiv labels and BibTeX eprints. Other archives can use similar eprints. Legacy IDs and citations outside the README may be missed. Never execute candidate code.

The first scan counts matches beyond the seed as new. Subsequent scans compare against the previous inventory. README changes count changed blob hashes among previously seen repos. The latest 12 snapshots are summarized in REVIEW.md. Missing or archived approvals remain visible for review. A failed API request aborts publication except for a missing README (404). The badge reports workflow status independently of the last saved snapshot.

## Cross-source research review

[Roadmap](ROADMAP.md) · [Discovery queue](DISCOVERY.md) · [Analytics](ANALYTICS.md)

The original HKUDS catalogue and state remain the baseline. Its manual and Monday runs reread all READMEs. The independent discovery worker rotates through sources.json and records evidence in discovery.json. Each batch inspects up to 24 repositories and five small documentation files per repository. Large trees, rate limits and transport errors fail the run before publication. Review blocked single-day windows separately. Searches use creation date, so historical coverage grows over multiple runs. Paper monitoring samples the latest 40 entries across all configured categories. It is not a complete arXiv mirror.

Run the worker with an authenticated GH_TOKEN and one of these commands, followed by python3 refresh.py.

- python3 scout.py discover — rotate labs and search windows
- python3 scout.py daily — enqueue older observations for checking
- python3 scout.py papers — collect paper metadata and queue reverse lookups
- python3 scout.py weekly — queue a full reconciliation and accepted-paper searches

Use decisions.json for additional pairs. Add a JSON object to the array with name (GitHub owner/repo), paper (canonical ID), kind (one of evidence.TYPES), status (approved or rejected), category and summary. Include the last two fields for approvals. Each pair must be unique. For a legacy entry, edit catalogue.json directly. Repository-wide rejections take precedence. Pending draft rows must be completed or removed. A draft cannot be published by the renderer. Enable GitHub Actions PR creation for automatic drafts. Require Validate catalogue in branch protection if merges must be blocked.

Check the specific paper, visible citation, relationship and runnable software. Review source files manually. A score of 75 or more with implementation language and code indicators qualifies for a draft. Score is capped at 100. Signals include official wording +35, implementation +25, title +20, backlink +25, structured citation +15, early link +10 and test or benchmark directory +10. Deduct 50 for sample inputs, 25 for other bibliographies and 60 for reading lists. Maturity counts four equally weighted signals (source, tests, packaging and README). Activity decays one point per four days since push. Neither stars nor activity determines inclusion.

Open index.html locally to browse the catalogue. Regenerate with python3 refresh.py. Do not edit generated reports directly.

## Optional semantic evaluation

Keep this experiment outside CI. Use an isolated environment with sentence-transformers and a trusted local sentence embedding model in safetensors format. Run evaluate.py with two positional arguments, the reviewed JSON array path and the local model directory. The array needs name, paper, context, label (relationship type or unrelated) and split (train or test). Separate both projects and papers across splits to prevent leakage. The nearest normalized training embedding supplies the predicted class. Compare per-class precision, recall and support with manual review. Null metrics indicate missing denominators. The evaluator only prints the report. It neither downloads models nor modifies the catalogue.
