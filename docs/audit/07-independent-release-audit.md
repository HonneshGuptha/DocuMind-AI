# Independent release audit · 3 December 2026

**NO-GO for production.** The remediation substantially improves retrieval on its declared grammar. The checked-in deployment history supplies no Linux startup, authenticated restart/persistence, or successful backup-restore evidence for this candidate. The previously configured free Render service could lose both documents and knowledge on restart. Moving an existing service to a disk requires a verified copy of both before the first redeploy.

## Verified evidence

Both the archived baseline (69cac1384cb7da20615fbadda9542ae98ba23da0) and the working candidate were evaluated against the supplied frozen manifests, in separate temporary databases. The six reports, generator, runner, iteration outputs and final raw records distinguish the following:

| Split | Files / labelled triples / QA | Baseline TP/FP/FN | Candidate TP/FP/FN | Baseline QA | Candidate QA |
|---|---:|---:|---:|---:|---:|
| Development | 104 / 900 / 588 | 193 / 61 / 707 | 900 / 16 / 0 | 205 | 588 |
| Holdout | 45 / 394 / 256 | 74 / 32 / 320 | 394 / 3 / 0 | 78 | 256 |

Candidate precision is 98.25% and 99.24%, with 100% labelled recall on each split. All 19 additional predictions are supported by their source sentences. Fifteen identify a major administrative hub, two identify Alan Turing as a computer scientist, and two identify Marie Curie as a chemist. Historical gold and historical outputs were preserved. No oversized-object or question-word-subject flags fired on the final manifests. That check recognizes a length threshold and a few clause markers, not every malformed entity.

Both splits share dossier functions, sentence forms and **23 exact case-normalized triples** among 561 distinct development and 272 distinct holdout triples. Format parity adds repeated documents. The generator specifies triples and questions without calling the extractor, but authors labels alongside the text. Independent human annotation and an untouched holdout history cannot be established. The runner also shares predicate normalization with the implementation.

All 844 QA records passed status and substring checks, including 109 expected abstentions. Parsing success does not establish correct slots. Inference scoring checks expected rule IDs, answer type and substrings, not a reconstructed proof. Provenance scoring checks file and nonempty sentence for answered cases and an explanation substring for other cases. Each file has its own database. These metrics do not certify cross-document attribution, absence of extra answers, or production performance. Determinism is sampled on the first ten files per split. Peak memory excludes most native parser allocations.

## Independent challenge

Labels were written from the documents before evaluation. The original 20-case label file had SHA-256 44fadebc9c67e797f71ffe9a5b52f395c0f7370b29282440670adf33de586b5c. Four additional cases were labelled before their own evaluation. The final label hash is b2601ad314e68d047e87322aa23538d78992a860075cecfe977f9b33f3ecffc1. Files, labels, renderer, scorer and raw service responses are under independent/. Each file contains different material. Twenty documents are audit-authored fixtures, and four contain published excerpts. This is a diagnostic sample. The labelled triples target the propositions under evaluation, including unsupported predicates.

| Measure | Final result |
|---|---:|
| Ingestion | 24/24 across TXT, PDF and DOCX |
| Exact-triple precision | 17/18 = 94.44% |
| Exact-triple recall | 17/28 = 60.71% |
| Answer correctness, including unknown/unsupported | 20/24 = 83.33% |
| Independently checked inferred answers | 2/2, symmetric border and transitive location |
| Returned answers citing all expected source sentences | 9/9 |
| Abstentions carrying no sources or supporting IDs | 15/15 |

The single exact-triple mismatch on an emitted fact preserves the longer, source-supported description of tree boosting. Manual semantic scoring accepts it (18/18 precision, 18/28 recall). Two supported predicates were missed after introductory phrases in the charter and mill documents. These are surface-grammar coverage gaps. Other misses include copular definitions without an article, comparative statements, measurement, membrane transport and attributed map claims. The closed predicate inventory and lack of attribution modelling explain these limits. The four unanswered questions with answerable gold concern Euclid's definition, the charter, encoder-decoder connectivity and relative training difficulty. Correctly abstaining on negation, speculation and the map disagreement avoids asserting positive facts under the open-world assumption. On this sample there was no runaway object or wrong-scope answer. Unsupported causal questions abstained. Two inferred answers are too few to generalize proof validity.

Published excerpt sources for cases 1, 21, 22 and 23 respectively: [Euclid, Elements I](https://mathcs.clarku.edu/~djoyce/java/elements/bookI/bookI.html), [Vaswani et al.](https://arxiv.org/abs/1706.03762), [Chen and Guestrin](https://arxiv.org/abs/1603.02754), [He et al.](https://arxiv.org/abs/1512.03385).

## Correctness, security and verification

- A compound sentence introducing two professors previously bound a following ambiguous residence to the second professor. The extractor now tracks competing same-category subjects within a sentence and abstains in this case. Cross-sentence discourse resolution remains heuristic.
- Previously any caller could reset or export the shared workspace. Render now challenges all routes using HTTPS Basic credentials for a single owner. Reset always requires owner credentials plus typed confirmation. Cross-site writes identified by browser fetch metadata are rejected. Anonymous reset and exports, authenticated exports and legitimate reset have regression coverage. Outside Render, setting DOCUMIND_OWNER_PASSWORD enables private-workspace mode. Local startup without that variable leaves reads public and reset disabled.
- The 16 MiB request cap, extension allowlist, sanitized filenames and randomized storage names are present. Added PDF format, page and extracted-character checks and a DOCX expanded-size ceiling before python-docx processes the archive. Boundary tests lower the limits on ordinary documents. A native PDF parser can allocate before text length is checked. Persistent disk consumption and synchronous whole-workspace exports still need operator monitoring.
- Reviewed repository reads and writes use SQL parameters for supplied values. Reviewed dynamic user text is HTML-escaped and the history handler no longer constructs inline JavaScript with query text. No live adversarial test or exhaustive XSS certification was performed.
- SQLite WAL and a busy timeout help concurrent access. The concurrency test checks HTTP/service success, not per-request answer ownership. The process-wide entity registry and most-recent speaker span a shared workspace. A reset and concurrent upload can interleave file and database operations. Use one owner and a single synchronous worker. Multi-tenant use is outside the verified design.
- Existing baseline assertions had no tracked edits when the audit began. The new remediation tests were untracked, so intermediate failing versions cannot be compared. Current scope and cycle tests check actual abstention. The multi-hop regression checks at least three supporting IDs, not the precise premise set. The independent two-edge proof cites both correct IDs and sentences. The audit changed test credentials and made a local database check explicitly read-only; existing success assertions were retained.
- The assignment permits representation, search, inference and rules and prohibits NLP and RAG techniques. The inspected pipeline uses regex grammar, SQLite triples, deterministic matching and bounded chaining. No ML, embeddings, external NLP pipeline, conventional RAG or LLM dependency was found. The final grading, printed submission, original delivery date and IEEE page count were not certified.
- Local Python 3.9.13, Flask 3.0.3, PyMuPDF 1.26.5 and python-docx 1.2.0 passed dependency consistency checks. Gunicorn is declared in requirements and referenced by both production entry points. It is absent from the Windows venv. A clean Linux resolution, startup and actual hosted settings remain unverified. The two skipped PDF acceptance tests require the missing optional acceptance file.

## Deployment and rollback procedure for the owner

1. Keep automatic deploys off. Record the currently deployed SHA, runtime, secrets, data paths and service settings. The baseline supplied for this review is not proof of the running production revision.
2. Before modifying an existing service, quiesce writes and back up SQLite with its online backup API or SQLite CLI backup command. Copy the matching uploads directory off the service. Run PRAGMA integrity_check on the backup and verify document filenames against the copies. Preserve the existing service until recovery is demonstrated. A workspace JSON/PDF export is insufficient for recovery.
3. After approval, push the audited revision to the audit branch. Create an isolated Render Python service at that SHA using the local blueprint, a paid Starter instance, one persistent disk mounted at /var/data and DOCUMIND_DATA_DIR=/var/data. Approve the paid plan separately. Set long random secret values for DOCUMIND_OWNER_PASSWORD and SECRET_KEY. Use the owner username over HTTPS. The blueprint generates these secrets for new services.
4. Build with `pip install -r requirements.txt` and run `python -m pip check`. Start with `gunicorn --workers 1 --threads 1 --bind 0.0.0.0:$PORT app:app`. Keep one replica. Confirm anonymous access returns 401, then authenticate and check /api/status. Upload a disposable document, ask a direct and inferred question, inspect source sentences and exercise both exports. Restart and redeploy staging, confirming the document, facts, history and uploaded file remain. Exercise reset only against staging. Test recovery into a fresh location. Record resolved package versions and pin the verified runtime before promotion.
5. After separate production approval, restore the verified database and uploads to /var/data/database/documind.db and /var/data/uploads while the service is offline, then deploy the exact staging-tested SHA with the same settings. Verify row counts, a known answer and both exports before resuming writes.
6. On failure stop writes, retain a backup of post-release state and switch traffic back to the preserved service. Alternatively redeploy the recorded last-known-good SHA with its matching runtime, data paths and authentication boundary. If data or schema is incompatible, restore the verified SQLite backup and matching uploads together while offline. Revalidate integrity, counts, evidence and authentication before reopening. Restoring an earlier backup discards later writes unless reconciled separately.

Render only persists files under an attached paid disk's mount point. [Render persistent disks](https://render.com/docs/disks)

## Reproduce locally

Use the project venv with pytest, Hypothesis and coverage installed. Direct DOCUMIND_DATA_DIR and COVERAGE_FILE to temporary locations. From the repository root run:

```text
python -m coverage run --source=app,config,modules -m pytest -q -rs
python -m coverage report
python tests/corpus/run_corpus_benchmark.py --split both --tag audit --out-dir <temporary-results-directory>
python docs/audit/independent/run.py
python docs/audit/independent/score.py
```

To reproduce the baseline, export the baseline commit to a temporary folder, copy tests/corpus there, then run its benchmark script with the same interpreter. The runner creates an isolated database per document.

Final regression verification in a disposable copy completed with **349 passed, 2 skipped**, 5 PyMuPDF/SWIG deprecation warnings, and **88% statement coverage** (4,062 statements, 479 missed). This includes the 346 previously passing cases and three new regression methods. The final corpus rerun preserved all 844 QA passes. This audit branch is local only. Existing assignment-report edits, transient test files and coverage caches outside the selected source and audit evidence were excluded from the release commit.
