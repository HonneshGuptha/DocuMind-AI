# DocuMind AI — Final Targeted Remediation Report

**Branch:** `audit/remediation-2026`  
**Base Commit (HEAD):** `38cfa7e2e94f5c4d3c0f95c649e41be4efcf11e3` (`Audit symbolic remediation, harden workspace access and verify independent challenge`, plus uncommitted targeted remediation in working tree ready for Codex inspection/commit)  
**Constraint Preservation:** 100% classical symbolic AI (zero LLMs, ML, embeddings, RAG, or external NLP packages; `37` scanned Python source files, `0` prohibited imports). Preserved Codex's workspace authentication (`OWNER_PASSWORD` / `PRIVATE_WORKSPACE`), `Sec-Fetch-Site` cross-site write check, `MAX_PDF_PAGES` / `MAX_EXTRACTED_CHARS` / `MAX_DOCX_EXPANDED_BYTES` ceilings, and `render.yaml` persistent disk configuration. Preserved [01-limitations-report.md](file:///c:/Users/prakr/Downloads/AI%20assignment/docs/audit/01-limitations-report.md) through [07-independent-release-audit.md](file:///c:/Users/prakr/Downloads/AI%20assignment/docs/audit/07-independent-release-audit.md) and frozen `labels.txt` / original corpus manifests untouched.

---

## 1. Classification of All Independent Challenge Discrepancies (`CH01`–`CH24`)

From the 24-document challenge (`38cfa7e` baseline: `TP=17, FP=1, FN=11`, Precision `94.44%`, Recall `60.71%`, QA `20/24 = 83.33%`), every missed or mismatched item was inspected and classified across the 5 required categories:

| Challenge Case | Expected Triple / Query | Category | Root Cause & Action Taken |
| :--- | :--- | :--- | :--- |
| **CH02** (`challenge-02.pdf`) | `('Cinder Quay', 'capital of', 'Grey Sound')` / `"What is the capital of Grey Sound?"` | **2. Supported relationship missed due to sentence structure** | Introductory framing phrase (`Under the revised charter, ...`) was attached to the subject. Added bounded non-attributed prepositional intro stripping in `_decompose_single_clause` ([fact_extractor.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/fact_extractor.py)). **Fixed.** |
| **CH13** (`challenge-13.txt`) | `('Ochre Mill', 'produces', 'silk')` | **2. Supported relationship missed due to sentence structure** | Introductory spatial phrase (`Across the road, ...`) prevented `PRODUCES` matching. Fixed by the same general introductory phrase rule ([fact_extractor.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/fact_extractor.py)). **Fixed.** |
| **CH01** (`challenge-01.txt`) | `('line', 'is', 'breadthless length')` / `"What is a line?"` | **2. Supported structure outside prior pattern (Articleless Copular Definition)** | `IS_A` required `is a/an`, missing `"A line is breadthless length."`. Added `COPULAR_DEFINITION` (`A/An <X> is <multi-word non-subjective NP>`) with strict guards rejecting location preps/opinions/weather (`"The weather in California is very pleasant today"` still skipped), plus `'is'`/`'are'` fallback in [retrieval.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/question_processor/retrieval.py) & [generator.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/answer_generator/generator.py). **Fixed.** |
| **CH21** (`challenge-21.txt`) | `('best performing models', 'connect', 'encoder and decoder through an attention mechanism')` / `"What do the best performing models connect?"` | **2. Supported technical prose relation (`connect`)** | Added `connects` canonical predicate (`connect`, `connects`, `links`, `bridges`) in [relationship_registry.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/relationship_registry.py), `CONNECTS` pattern in [fact_extractor.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/fact_extractor.py), and `connection` WH/Boolean query parsing in [classifier.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/question_processor/classifier.py) & [parser.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/question_processor/parser.py). **Fixed.** |
| **CH23** (`challenge-23.pdf`) | `('deeper neural networks', 'are', 'more difficult to train')` / `"What is more difficult to train?"` | **2. Supported comparative copular statement** | Added `COPULAR_COMPARATIVE` (`more/less <adj>` / `<adj>er` + `to`/`than`) and comparative subject-inquiry parsing (`What is more/less ...?` -> `expected_answer_field='subject'`, `predicate='copular'`). **Fixed.** |
| **CH22** (`challenge-22.docx`) | Exp: `('Tree boosting', 'is a', 'machine learning method')`; Act: `('Tree boosting', 'is a', 'highly effective and widely used machine learning method')` | **5. Annotation granularity difference** | Actual extraction preserves full verbatim adjectival modifiers supported by text (manual semantic accuracy `100%`; QA `"What is tree boosting?"` passes). Left unaltered to avoid stripping valid domain adjectives. |
| **CH10** (`challenge-10.txt`) | `('survey', 'measured', 'a drop of four metres')` | **3. Unsupported relationship** | Quantitative measurement (`measured`) lies outside the closed symbolic predicate set; `"Why did the water level fall?"` correctly returns `unsupported`. Left unasserted. |
| **CH17** (`challenge-17.pdf`) | `('membrane', 'admitted', 'water')`, `('membrane', 'excluded', 'dye')` | **3. Unsupported relationship** | Experimental membrane transport verbs (`admitted`, `excluded`) lie outside declared grammar; `"Why did the membrane exclude dye?"` correctly returns `unsupported`. Left unasserted. |
| **CH20** (`challenge-20.pdf`) | `('old map', 'names as capital of Elm', 'Sedge')`, `('new map', 'names as capital of Elm', 'Rush')` | **4. Ambiguous / ungrounded attribution** | Attributed map conflict without ground assertion; system must not assert Elm's capital and correctly returns `unknown`. Left unasserted. |

*(All negation, hypothesis/uncertainty, and ambiguous-coreference abstentions — `CH04`, `CH05`, `CH07`, `CH09`, `CH15`, `CH16`, `CH19`, `CH24` — remained cleanly unasserted/unknown with `0` false positives.)*

---

## 2. Before / After Quantitative Metrics

### 2.1 24-Document Challenge Benchmark (`docs/audit/independent/`)

> **Methodological Note:** Once `CH01`–`CH24` failures guided the grammar fixes above, this 24-document set transitioned from an untouched holdout to a development/regression suite (`final unseen validation` remains deferred to Codex).

| Metric | Before (`38cfa7e`) | After (Targeted) | Notes |
| :--- | :---: | :---: | :--- |
| **Exact-Triple Precision** | 94.44% (`17/18`) | **95.65% (`22/23`)** | Manual semantic precision: **`23/23` (`100.00%`)** (sole mismatch is verbatim modifiers in `CH22`) |
| **Supported-Grammar Recall** | 73.91% (`17/23`) | **95.65% (`22/23`)** | Meets >=90% target (`23/23 = 100.00%` semantic) on declared grammar + safe extensions |
| **Overall Document Fact Coverage** *(incl. 5 unsupported triples)* | 60.71% (`17/28`) | **78.57% (`22/28`)** | Remaining `6` FNs: `5` unsupported (`CH10`, `CH17`×2, `CH20`×2) + `1` granularity (`CH22`) |
| **Answer Correctness** | 83.33% (`20/24`) | **100.00% (`24/24`)** | All `4` previously failing answerable questions (`CH01`, `CH02`, `CH21`, `CH23`) now pass |
| **Provenance Fidelity** | `9/9` (`100%`) | **`13/13` (`100.00%`)** | Every answered query cites exact expected `filename` & `source_sentence` |
| **Clean Abstentions (0 sources/IDs)** | `15/15` (`100%`) | **`11/11` (`100.00%`)** | Zero fabricated sources on unknown/unsupported questions |

### 2.2 149-Document Corpus Benchmark (Original vs. Evidence-Reviewed Annotations)

| Dataset / Manifest | TP / FP / FN | Precision | Recall | F1 | Format Parity | QA Accuracy | Inference | Provenance |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Dev — Original** (`104` docs, `900` exp) | `900 / 16 / 0` | 98.25% | 100.00% | 99.12% | 100.00% (`16/16`) | 100.00% (`588/588`) | 100.00% (`184/184`) | 100.00% |
| **Holdout — Original** (`45` docs, `394` exp) | `394 / 3 / 0` | 99.24% | 100.00% | 99.62% | 100.00% (`5/5`) | 100.00% (`256/256`) | 100.00% (`72/72`) | 100.00% |
| **Dev — Revised** (`104` docs, `916` exp) | `916 / 0 / 0` | **100.00%** | **100.00%** | **100.00%** | 100.00% (`16/16`) | 100.00% (`588/588`) | 100.00% (`184/184`) | 100.00% |
| **Holdout — Revised** (`45` docs, `397` exp) | `397 / 0 / 0` | **100.00%** | **100.00%** | **100.00%** | 100.00% (`5/5`) | 100.00% (`256/256`) | 100.00% (`72/72`) | 100.00% |

---

## 3. Evaluation Integrity & Annotation Review (`Objective 2`)

Audited via [audit_annotations.py](file:///c:/Users/prakr/Downloads/AI%20assignment/tests/corpus/audit_annotations.py) (raw report in `docs/audit/results/annotation_and_challenge_audit.json`):
- **Evidence Review of 19 Extra Candidate Predictions:** Every one of the `19` predictions (`15` `"major administrative hub"` across `_parity_` docs, `2` `"Alan Turing -> is a -> computer scientist"`, `2` `"Marie Curie -> is a -> chemist"`) was verified directly against its verbatim source text (`"...is a capital city and major administrative hub."`, `"Alan Turing was a mathematician and computer scientist."`, `"Marie Curie was a physicist and chemist."`).
- **Original Label Preservation:** Original [dev_manifest.json](file:///c:/Users/prakr/Downloads/AI%20assignment/tests/corpus/dev_manifest.json) (`900` triples) and [holdout_manifest.json](file:///c:/Users/prakr/Downloads/AI%20assignment/tests/corpus/holdout_manifest.json) (`394` triples) were kept **unchanged** (`targeted_orig_*` results match `final_*` identically). Revised copies incorporating the `19` missing annotations were saved separately as `tests/corpus/dev_manifest_revised.json` (`916` triples) and `tests/corpus/holdout_manifest_revised.json` (`397` triples).
- **Split Overlap & Duplicate Detection:**
  - Dev unique triples: `561`; Holdout unique triples: `272`.
  - Shared case-normalized triples across splits: **`23`**; shared template domains (`8` domains, e.g. `geography_dossier`, `academic_profile`, `realistic_academic`).
  - Intra-document duplicate expected gold facts: **`0`**.

---

## 4. Automated Test & Benchmark Verification (`Objective 3`)

- **Full `pytest` + `coverage` Suite:**  
  `.\venv\Scripts\python.exe -m coverage run --source=app,config,modules -m pytest -q ; .\venv\Scripts\python.exe -m coverage report`  
  -> **`352 passed, 2 skipped, 0 failed`** in `36.44s`, **`88%` total statement coverage** (`4,107` statements, `481` missed).  
  *(Includes `3` new regression tests in [test_audit_regressions.py](file:///c:/Users/prakr/Downloads/AI%20assignment/tests/test_audit_regressions.py) covering introductory phrases + attribution guard, unseen copular/connectivity/comparative examples + negative weather guard, and restart + backup/restore recovery. The `2` skipped tests are the pre-existing optional external PDF checks in `tests/test_final_acceptance.py`.)*
- **Built-In 21-Case Golden Evaluator:** **`21/21 passed` (`100.0%` answer accuracy, exact match, reasoning accuracy, rule precision, and provenance fidelity; `1,007.14 ms` total)**.

---

## 5. Operational Readiness, Linux/Gunicorn Audit & Blockers (`Objective 4`)

- **Configuration & Dependency Checks:**
  - `.\venv\Scripts\python.exe -m pip check` -> `No broken requirements found` (`Flask 3.0.3`, `PyMuPDF 1.26.5`, `python-docx 1.2.0`, `Werkzeug 3.1.9`).
  - Inspected [render.yaml](file:///c:/Users/prakr/Downloads/AI%20assignment/render.yaml) (already hardened by `38cfa7e` with `plan: starter`, `1 GB` disk mounted at `/var/data`, `DOCUMIND_DATA_DIR=/var/data`, `OWNER_PASSWORD`, `SECRET_KEY`, `autoDeploy: false`, `gunicorn --workers 1 --threads 1 --bind 0.0.0.0:$PORT app:app`).
  - Updated [Procfile](file:///c:/Users/prakr/Downloads/AI%20assignment/Procfile) from `web: gunicorn app:app` to `web: gunicorn --workers 1 --threads 1 --bind 0.0.0.0:$PORT app:app` to match `render.yaml` single-worker SQLite safety.
- **Auth, Data-Dir Persistence & Restart Behavior Verified Locally (`RenderSimConfig`):**
  - Anonymous `GET /api/status` & `POST /api/workspace/reset` under `PRIVATE_WORKSPACE=True` -> **`401`**.
  - Cross-site `POST /api/workspace/reset` (`Sec-Fetch-Site: cross-site`) -> **`403`**.
  - Authenticated `GET /api/status` & `POST /upload` (`helvetia.txt`) -> **`200`**.
  - Re-instantiated fresh `create_app(RenderSimConfig)` against the same temporary `DOCUMIND_DATA_DIR` (`database/documind.db` + `uploads/`): post-restart query `"What is the capital of Helvetia?"` answered **`"The capital of Helvetia is Zurich."`**.
- **Backup, Integrity & Consistency Utility (`scripts/backup_restore.py`):**
  - Created [backup_restore.py](file:///c:/Users/prakr/Downloads/AI%20assignment/scripts/backup_restore.py) (`backup`, `verify`, `restore`) using Python `sqlite3.Connection.backup()`, `PRAGMA integrity_check`, and `documents.filename` <-> `uploads/` reconciliation.
  - Verified CLI `backup` -> `restore` round-trip: identical DB SHA-256 (`0b03ea7673925fcbb68fe24a3b0a99e7188bc153c693c8cfd5acb2e30d933976`), `integrity_check: "ok"`, `uploads_consistent: true`, `missing_upload_filenames: []`.
- **Environment Blocker (`Linux / Gunicorn / Docker / WSL`):**
  - **Blocked on Windows host:** Neither Docker (`docker` absent) nor an installed WSL Linux distribution is available locally, and `gunicorn` (`21.2.0+`) requires POSIX `fcntl`/`grp`/`pwd` APIs unavailable on native Windows.
  - **Reproducible Staging / Linux Commands for Codex Verification:**
    ```bash
    python3 -m venv /tmp/documind-stage-venv
    /tmp/documind-stage-venv/bin/pip install -r requirements.txt && /tmp/documind-stage-venv/bin/pip check
    export RENDER=1 DOCUMIND_DATA_DIR=/tmp/documind-stage-data DOCUMIND_OWNER_PASSWORD="stage-owner-secret" SECRET_KEY="stage-secret-key" PORT=8055
    /tmp/documind-stage-venv/bin/gunicorn --workers 1 --threads 1 --bind 127.0.0.1:$PORT app:app
    # Verify 401 anonymous vs 200 authenticated, upload, ask, exports, restart gunicorn, verify persistence, then test scripts/backup_restore.py backup/restore offline
    ```

---

## 6. Modified & Added Files Summary

| File | Role |
| :--- | :--- |
| [modules/knowledge_base/fact_extractor.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/fact_extractor.py) | Safe introductory prepositional phrase stripping, `CONNECTS`, `COPULAR_COMPARATIVE`, and guarded `COPULAR_DEFINITION` patterns |
| [modules/knowledge_base/relationship_registry.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/relationship_registry.py) | Added canonical `'connects'` definition (`connect`, `connects`, `links`, `bridges`) |
| [modules/question_processor/classifier.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/question_processor/classifier.py), [parser.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/question_processor/parser.py) | Added `'connection'` queries and comparative `'copular'` subject inquiries |
| [modules/question_processor/retrieval.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/question_processor/retrieval.py), [generator.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/answer_generator/generator.py) | Copular `'is'`/`'are'` retrieval fallback, comparative `'copular'` lookup, and clean response templates |
| [Procfile](file:///c:/Users/prakr/Downloads/AI%20assignment/Procfile) | Aligned single-worker `--workers 1 --threads 1 --bind 0.0.0.0:$PORT` startup with `render.yaml` |
| [scripts/backup_restore.py](file:///c:/Users/prakr/Downloads/AI%20assignment/scripts/backup_restore.py) | SQLite online backup, `PRAGMA integrity_check`, uploads reconciliation, and offline restore CLI |
| [tests/corpus/audit_annotations.py](file:///c:/Users/prakr/Downloads/AI%20assignment/tests/corpus/audit_annotations.py), `dev_manifest_revised.json`, `holdout_manifest_revised.json` | Independent evidence review (`19` corrections), split overlap audit (`23` shared triples), and split supported-vs-overall challenge scoring |
| [tests/test_audit_regressions.py](file:///c:/Users/prakr/Downloads/AI%20assignment/tests/test_audit_regressions.py) | Added `3` regression tests for new grammar & operational backup/restart workflows |
| `docs/audit/results/*` & refreshed [observations.json](file:///c:/Users/prakr/Downloads/AI%20assignment/docs/audit/independent/observations.json) | Preserved `challenge_pre_targeted_38cfa7e.json` alongside updated `observations.json`, `targeted_orig_*`, `targeted_revised_*`, `annotation_and_challenge_audit.json` |
