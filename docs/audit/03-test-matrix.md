# DocuMind AI — Comprehensive Verification & Test Matrix

**Branch:** `audit/remediation-2026`  
**Audit Date:** 2026-12-02  
**Test Execution Environment:** Python 3.9.13 (`./venv/Scripts/python.exe`), `pytest 8.4.2`, `hypothesis 6.141.1`, `coverage 7.10.7`, PyMuPDF, `python-docx`, SQLite 3 (WAL mode).

---

## 1. Test Suite Inventory & Totals

| Suite / Artifact | Location | Cases / Scope | Outcome |
| :--- | :--- | :--- | :--- |
| Original Unit & Integration Tests | `tests/test_*.py` (12 modules) | 328 existing unittest/pytest cases | **326 passed**, **2 skipped** (missing external `uploads/ef5faeb6_DocuMind_Expanded_PDF_Acceptance_Test.pdf`) |
| Property, Fuzz, Cycle & Concurrency Tests | [test_audit_edge_and_property.py](file:///c:/Users/prakr/Downloads/AI%20assignment/tests/test_audit_edge_and_property.py) | 8 property-based (Hypothesis), fuzz, cycle-termination, SQL/HTML security & concurrency tests | **8 passed** |
| Audit Regression Suite | [test_audit_regressions.py](file:///c:/Users/prakr/Downloads/AI%20assignment/tests/test_audit_regressions.py) | 12 targeted tests for `LIM-001`–`LIM-015` | **12 passed** |
| Combined Automated Test Run (`pytest`) | Command: `.\venv\Scripts\python.exe -m coverage run --source=app,config,modules -m pytest -q` | **348 collected tests** across 4,028 statements | **346 passed, 2 skipped, 0 failed** (**88% statement coverage**) |
| Built-in System Evaluator | [evaluator.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/evaluation/evaluator.py) | 21 golden factual/reasoning QA cases | **21/21 passed (100.0%)**, 100.0% reasoning & provenance accuracy |
| 149-Document Corpus Benchmark (Dev + Holdout) | [build_corpus.py](file:///c:/Users/prakr/Downloads/AI%20assignment/tests/corpus/build_corpus.py), [run_corpus_benchmark.py](file:///c:/Users/prakr/Downloads/AI%20assignment/tests/corpus/run_corpus_benchmark.py) | **149 documents** (TXT, DOCX, PDF), **1,294 labelled facts**, **844 QA cases** (`104` dev / `45` holdout) | Executed cleanly (`final_dev.json`, `final_holdout.json`); see Section 4 & [05-final-validation-report.md](file:///c:/Users/prakr/Downloads/AI%20assignment/docs/audit/05-final-validation-report.md) |

---

## 2. Corpus Stratification & Coverage Matrix (149 Documents)

| Category / Equivalence Partition | Dev Split (`104` docs) | Holdout Split (`45` docs) | Facts Labelled | QA Cases | Key Behaviors Verified |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Cross-Format Parity (`TXT`, `DOCX`, `PDF` mirrors) | 48 (`16` groups) | 15 (`5` groups) | 594 | 399 | Identical extraction & QA across plain text, Word documents, and wrapped PDFs |
| Multi-Hop Geography & Production/Border Graphs | 16 | 8 | 216 | 144 | `capital of`, `is a city/state/country in`, `located in`, `While...` subordination, `borders`, `produces`, `R1`–`R10` |
| Academic Profiles, Institutions & Ownership (`I`/`He`/`She`/Name) | 16 | 8 | 216 | 144 | Speaker resolution (`My name is...`), university establishment years, `R11` possession transitivity (`has` -> `has`) |
| Pronoun Resolution + DOCX Tables | 8 | 4 | 108 | 72 | Unambiguous `He`/`She`/`It` typing, `Entity \| Relation \| Target` pipe-table ingestion in DOCX |
| Realistic Wikipedia-Style Biographies (Turing, Curie, Kalam, Newton) | 8 | 4 | 120 | 48 | Long multi-sentence prose, appositives (`A, a role, ...`), dual-role coordination (`and`), multi-initial names (`Dr. A. P. J. Abdul Kalam`) |
| Contradictions, Negation & Speculation | 4 | 4 | 40 | 25 | Conflicting dates/capitals flagged without invention; `is not` / `has no` / `Perhaps` / `Suppose` rejected |
| Adversarial & Unsupported Inputs | 4 | 2 | 0 | 12 | Interrogative sentences without `?`, rhetorical clauses, unsupported causal queries (`Why...?`), empty/non-factual prose |
| **Total** | **104 (69.8%)** | **45 (30.2%)** | **1,294** | **844** | Independently labelled expected SPO triples, QA answers, inference & provenance expectations |

---

## 3. Feature & Defect Verification Matrix

| Issue ID | Feature / Component | Verification Method | Automated Tests & Corpus Cases | Status |
| :--- | :--- | :--- | :--- | :--- |
| `LIM-001` | Long-paragraph decomposition & bounded objects | Unit + Corpus + Property | `test_lim001_long_paragraph_decomposition_without_runaway_objects`; 0 oversized objects across 149 corpus docs | **Verified Fixed** |
| `LIM-002` | Reject interrogative & expletive subjects | Unit + Corpus + Fuzz | `test_lim002_guards_reject_questions_negation_and_speculation`; `dev_adv_*`, `hold_adv_*`; 0 question-word subjects | **Verified Fixed** |
| `LIM-003` | Commas, semicolons, parentheses & Unicode | Unit + Corpus | `test_lim001_long_paragraph...`; `dev_real_*`, `hold_real_*` (accents, appositives, semicolons) | **Verified Fixed** |
| `LIM-004` | Negation & epistemic uncertainty rejection | Unit + Corpus | `test_lim002_guards...`; `dev_conflict_*`, `hold_conflict_*` (`is not`, `has no`, `Suppose`, `Perhaps`) | **Verified Fixed** |
| `LIM-005` | Predicate bleed elimination (`located in`) | Integration test | `test_lim003_no_predicate_bleed_for_production_query` | **Verified Fixed** |
| `LIM-006` | Exact predicate/entity lookup (no `LIKE '%C%'`) | Integration + Security | `test_lim004_exact_predicate_lookup_prevents_like_false_conflict`; `TestSecurityValidationAndConcurrency` | **Verified Fixed** |
| `LIM-007` | Person vs non-person & neutral pronoun typing | Unit + Corpus | `test_lim005_pronoun_type_separation`; `dev_pron_tbl_*`, `hold_pron_tbl_*` | **Verified Fixed** |
| `LIM-008` | Abbreviations, chained initials, decimals, PDF line-wraps, bullets | Unit + Format Parity | `test_lim006_abbreviations_decimals_and_linewrap_normalization`; 16/16 dev & 5/5 holdout parity | **Verified Fixed** |
| `LIM-009` | Coordinate objects (`A and B`) & creator locatives | Unit + Corpus | `test_lim001_long_paragraph...`; `dev_parity_03_*` (`Dr. R. T. Novak`), `dev_real_*` | **Verified Fixed** |
| `LIM-010` | Multi-hop backward chaining + `R8`/`R10` priority | Unit + Acceptance + Cycle | `test_lim009_multihop_backward_chaining`; `tests/test_final_acceptance.py` (4 passed); `TestReasoningCyclesAndTermination` | **Verified Fixed** |
| `LIM-011` | Boolean & passive/active question grammar | Parser/Classifier + Corpus | `test_lim010_and_lim015_boolean_passive_and_templates`; boolean QA cases across 149 docs | **Verified Fixed** |
| `LIM-012` | Geographical scope enforcement (no wrong-tier fallback) | Integration | `test_lim011_scope_mismatch_returns_unknown_instead_of_wrong_scope` | **Verified Fixed** |
| `LIM-013` | DOCX table reading order, merge dedup & DB columns | Unit + Corpus | `test_lim008_docx_interleaved_table_and_merged_cells`; `test_lim012_repository_select_preserves_canonical_metadata` | **Verified Fixed** |
| `LIM-014` | Thread-safe entity registry & concurrency | Concurrency test | `TestSecurityValidationAndConcurrency.test_concurrent_uploads_and_queries`; WAL + busy timeout | **Verified Fixed** (speaker scoping caveat noted in `06-remaining-limitations.md`) |
| `LIM-015` | Stored XSS escaping, onclick removal, proof copy, duplicate UX | Regression + Static + Browser | `test_lim013_lim014_flask_routes_pagination_diagnostics_and_ui_rule_count`; Browser E2E audit | **Verified Fixed** |
| `LIM-016` | Extraction diagnostics, pagination bounds, failed-upload cleanup, SQLite WAL | Flask Route + DB tests | `test_lim012_repository...`, `test_lim013_lim014...`, `test_corrupt_and_binary_files` | **Verified Fixed** |

---

## 4. Boundary-Value, Property-Based, Security & Concurrency Checks

- **Empty / Corrupt / Binary / Oversized Files:** Verified in `tests/test_application_integration.py` (`test_06`–`test_10`) and `tests/test_audit_edge_and_property.py` (`test_corrupt_and_binary_files`). Non-existent or spoofed `.pdf`/`.docx` headers fail gracefully and leave no orphan file in `uploads/`.
- **Hypothesis Property & Fuzz Tests (`tests/test_audit_edge_and_property.py`):**
  - Random alphanumeric/punctuation strings never crash `split_sentences` or `FactExtractor` and never yield empty/question-word subjects or >10-word runaway objects.
  - Cyclic location, part-whole, and border graphs (`A -> B -> C -> A`) always terminate in both `ForwardChainer` and `BackwardChainer` without infinite loops.
- **SQL Injection & Pagination Boundaries:** `/api/facts` and `/api/history` clamp `limit` (`1..500`) and `offset` (`>= 0`). Static AST scan across all `36` Python source files found `0` unparameterized dynamic query strings (`modules/app_service.py:196` uses static `_FACT_SELECT_COLS` with bound parameter `(fact_id,)`).
- **Symbolic AI Compliance Check:** Static AST import verification across all `36` Python files in `app.py`, `config.py`, and `modules/` confirmed `0` imports of `openai`, `anthropic`, `google.generativeai`, `spacy`, `nltk`, `transformers`, `torch`, `tensorflow`, `sklearn`, `gensim`, `langchain`, `llama_index`, `chromadb`, `faiss`, or `sentence_transformers`.
