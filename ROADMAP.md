# arxilist roadmap

The catalogue connects usable software to the research it openly implements, reproduces or extends. A citation alone starts an investigation. Publication requires a human decision about a specific repository and paper.

## Stories and acceptance criteria

IDs are stable. Priorities indicate delivery order. Each milestone has a release check below.

| ID | As a… | I want to… | Acceptance criteria |
|---|---|---|---|
| P0-01 | Curator | Track multiple labs | Configure organizations independently, restrict large sources, paginate, skip private repos and forks, deduplicate by GitHub ID and retain aliases. |
| P0-02 | Scout | Find work outside known labs | Run global phrase and topic searches twice daily without star cutoffs. Split creation windows above 1,000 hits, retry incomplete pages and resume from checkpoints. |
| P0-03 | Reviewer | See public evidence | Extract modern and legacy IDs, DOI, version, HTML, PDF and BibTeX references from README, citation files and docs. Ignore comments. Retain source, context and revision. |
| P0-04 | Reader | Follow papers across implementations | Record multiple papers per repo and multiple repos per paper. Preserve existing approvals, rejection history and human overrides. Distinguish official implementation, independent implementation, reproduction, extension, integration, framework, benchmark, dataset, language port and optimization. |
| P0-05 | Reviewer | Prioritize credible connections | Score each pair using documented evidence. Separate relevance, maturity and maintenance. Require visible attribution and working software. No automatic approvals. |
| P1-06 | Researcher | Find independent implementations | Search by accepted paper ID weekly. Resolve metadata, monitor cs.AI, cs.CL, cs.LG, cs.CV, cs.IR, cs.RO, cs.MA and stat.ML daily, follow paper links and revisit after 7, 30 and 90 days. |
| P1-07 | Scout | Discover related software | Follow GitHub links in relevant sections up to two hops. Require independent evidence and prevent cycles. |
| P1-08 | Maintainer | Review changes safely | Generate review PRs, validate decisions on PRs, publish on merge. Recheck changed evidence daily and reconcile weekly. Retain the last good snapshot on failure. |
| P1-09 | Maintainer | Measure discovery quality | Track funnel, queue age, source yield, duplicates, requests per approval, maintenance, citation drift and trends. Report paper reuse, publication lag, category growth and false positives with denominators. |
| P2-10 | Reviewer | Triage ambiguous evidence | Compare semantic classifications against human labels on a held-out set. Report precision and recall by relationship before enabling suggestions. Never delegate publishing. |
| P2-11 | Reader | Browse without tooling | Ship a static searchable view with category, relationship and paper filters, direct links and accessible keyboard controls. Keep Markdown usable. |

## Release gates

1. **Foundation** — replay the 93-repository HKUDS baseline. Preserve 57 approvals and five exclusions. Test hidden citations, multi-paper inputs, version deduplication, pagination and API failure.
2. **Discovery** — enable bounded sources first. Inspect queue yield and rate limits after a full cycle. Expand search coverage only with visible checkpoints. A truncated result cannot count as a complete scan.
3. **Operations** — demonstrate that an accepted pair appears after merge, a rejected pair stays suppressed, an upstream deletion flags review and failed jobs leave published data intact.
4. **Reader experience** — compare site and Markdown counts, check mobile and keyboard navigation, and publish evaluation results before activating semantic suggestions.

## Operating policy

Use Git-tracked JSON for portable decisions and snapshots. Add a rebuildable SQLite index when measured lookup latency or file size warrants it. Keep raw upstream code out of the repository. Never execute discovered software. Cache by repository ID, branch revision and blob hash. A missing result from a search is not evidence of deletion.

Discovery runs every 12 hours. Paper monitoring and changed-repository checks run daily. Monday reconciliation covers full scans, reverse searches and historical reporting. Validation runs on pull requests. Publication follows reviewed decisions on main.

## Delivery record · 29 December 2026

- P0-01–05 implemented for bounded batches. The first run saved 23 repositories and three active Faiss pair candidates. Automatic scores remain advisory. Legacy relationships without sufficient evidence remain unclassified.
- P1-06–08 have scheduled workers, caching and draft generation. Live verification covers discovery and refresh. Verify metadata retrieval, reverse lookup, weekly draft permissions and a reviewed merge separately. The paper feed samples recent entries and the worker limits document depth.
- P1-09 includes source yield, backlog, rejection counts, activity, repeated papers and snapshot history. Timing and growth need corresponding observations.
- P2-10 stays disabled until independent human labels support evaluation.
- P2-11 includes a standalone viewer generated from approved pairs. Hosting is separate.

### Verification

[Discovery](https://github.com/noreno14/arxilist/actions/runs/52611996304) persisted its second batch. [Refresh](https://github.com/noreno14/arxilist/actions/runs/52611996115) verified the rendered viewer at desktop and mobile widths and saved the baseline. The optional P2-10 evaluator now supports disjoint train/test splits and per-class reporting. Real-world accuracy remains unmeasured.
