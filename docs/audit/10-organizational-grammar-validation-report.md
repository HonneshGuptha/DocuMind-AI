# DocuMind AI — Organizational Grammar & Extended 120-Test Validation Report

**Branch:** `audit/remediation-2026`  
**Previous Pushed Commit:** `91d3854b404de82d169d9e76df383d3194af0825`  
**Audit Date:** 2026-12-03  
**Architecture Constraint:** 100% Classical Symbolic AI (`38` Python source files scanned via AST; `0` prohibited LLM/NLP/ML/embedding/RAG imports). Existing [render.yaml](file:///c:/Users/prakr/Downloads/AI%20assignment/render.yaml), workspace authentication, upload ceilings, and live `main` production website remained untouched.

---

## 1. Initial Problem Analysis (`TechCorp` Organizational Paragraph)

Input text tested:
> `"At TechCorp, the organizational structure is as follows: Alice is the CEO. Bob reports to Alice and is the CTO. Charlie reports to Bob and is the Lead Developer. Diana reports to Charlie and is a Senior Engineer. Eve also reports to Charlie but is a Junior Engineer. Frank reports to Bob as well and is the Head of HR."`

- **Before Implementation (`91d3854`):** Extracted **`2` malformed triples**: `('Diana reports to Charlie and', 'is a', 'Senior Engineer')` and `('Eve also reports to Charlie but', 'is a', 'Junior Engineer')`.
  - Root causes:
    1. `reports to` was absent from `RelationshipRegistry`, `FACTUAL_PATTERNS`, question grammar, and answer templates.
    2. Shared-subject coordination (`_decompose_single_clause` Rule 7) did not split `but`, `as well`, `also`, or `is the/a/an <Role>`.
    3. Subject guard allowed trailing conjunctions (`and`/`but`) and left-hand finite verbs (`reports to`) to leak into `subject`.
    4. `IS_A` required `is a/an`, skipping definite organizational roles (`is the CEO`, `is the CTO`, `is the Lead Developer`, `is the Head of HR`).
    5. Colon-delimited framing (`"At TechCorp, the organizational structure is as follows: ..."`) remained attached before `"Alice is the CEO."`.
- **After Final Implementation:** Extracts **`11/11` clean explicit triples** (`6/6` sentences matched, `0` skipped, `0` duplicates):
  - Roles (`6`): `('Alice', 'is a', 'CEO')`, `('Bob', 'is a', 'CTO')`, `('Charlie', 'is a', 'Lead Developer')`, `('Diana', 'is a', 'Senior Engineer')`, `('Eve', 'is a', 'Junior Engineer')`, `('Frank', 'is a', 'Head of HR')`
  - Hierarchy (`5`): `('Bob', 'reports to', 'Alice')`, `('Charlie', 'reports to', 'Bob')`, `('Diana', 'reports to', 'Charlie')`, `('Eve', 'reports to', 'Charlie')`, `('Frank', 'reports to', 'Bob')`
  - All tested queries (`"What is Alice?"`, `"Who is the CEO?"`, `"Who is the CTO?"`, `"Who is the Head of HR?"`, `"Who does Diana report to?"`, `"Who reports to Bob?"`, `"Does Eve report to Charlie?"`, `"Does Frank report to Alice?" -> OWA `unknown`) answer cleanly.

---

## 2. Iterative Issues Discovered, Root Causes & Fixes

| Iteration Issue | Observed Failure | Root Cause | General Fix & Verification |
| :--- | :--- | :--- | :--- |
| **1. Double Trailing Period in Rule 7** | `TechCorp` extracted `8` of `11` facts; `Bob is the CTO`, `Charlie is the Lead Developer`, `Frank is the Head of HR` dropped. | `m_shared_subj` captured `v2` with its trailing `.` and appended another `.` (`"Bob is the CTO.."`), failing `IS_A_DEFINITE_ROLE`'s single-period anchor `\.?$`. | Added `.rstrip('.')` to `v1` and `v2` in Rule 7 ([fact_extractor.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/fact_extractor.py#L927)). Verified `11/11` facts. |
| **2. Noun-Verb Collision in `CONNECTS` (`links` vs `connect`)** | `"Residual links connect input layers and output layers."` returned `unknown` for `"What do residual links connect?"`. | Non-greedy `subject` in `CONNECTS` stopped at the plural noun `links` inside `(connects?\|connect\|links?\|bridges?)` instead of verb `connect`. | Split connectivity matching into primary `CONNECTS` (`connects?\|connect\|bridges?\|bridge`) followed by fallback `links?\|link` ([fact_extractor.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/fact_extractor.py#L660)). |
| **3. Definite Role vs. Superlative Guard** | Arbitrary `"X is the Y"` would misclassify superlatives (`"The Nile is the longest river"`). | Unrestricted definite copular pattern accepts non-role adjectives. | Scoped `IS_A_DEFINITE_ROLE` strictly to recognized organizational/leadership titles after `CAPITAL_OF` and `IS_A`; added corporate roles + `'reports to'` to [context_resolver.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/context_resolver.py). |
| **4. Colon Framing Attribution Safety** | Unconditioned colon stripping could turn `"According to rumor: ..."` or `"Bob said: ..."` into ground assertions. | Simple prefix stripping ignores attribution/speculative framing. | Guarded `m_colon_intro` against attribution/uncertainty/hypothetical markers (`rumor`, `simulation`, `said`, `claims`, etc.) and required a finite verb on the right side. |

---

## 3. Complete Verification Matrix (Post-Fix Zero-Error Pass)

| Verification Suite | Command / Path | Result | Coverage / Notes |
| :--- | :--- | :---: | :--- |
| **120 New Extended Tests** | `tests/test_org_and_extended_suite.py` | **120 passed, 0 failed** | `30` TXT/DOCX/PDF org hierarchies, `24` definite roles & colon guards, `24` reporting Q&As, `22` subject-leakage guards, `20` technical/comparative/determinism cases |
| **Full `pytest` + Coverage Suite** | `$env:COVERAGE_FILE="$env:TEMP\documind_cov.dat"; .\venv\Scripts\python.exe -m coverage run --source=app,config,modules,scripts.backup_restore -m pytest -q` | **478 passed, 0 failed, 0 skipped** | **89% statement coverage** across `4,252` statements (`fact_extractor.py` `92%`, `context_resolver.py` `92%`, `app.py` `88%`) |
| **149-Document Corpus (Dev)** | `tests/corpus/run_corpus_benchmark.py --split both --tag org_final` (`$env:TEMP`) | **588/588 QA (100.0%)** | Extraction **98.25% P / 100.0% R / 99.12% F1**, `16/16` parity, `184/184` inference, `100%` provenance, deterministic |
| **149-Document Corpus (Holdout)** | Same run (`45` docs, `394` exp facts, `256` QA) | **256/256 QA (100.0%)** | Extraction **99.24% P / 100.0% R / 99.62% F1**, `5/5` parity, `72/72` inference, `100%` provenance, deterministic |
| **24-Document Independent Challenge** | `docs/audit/independent/run.py` + `score.py` | **24/24 QA (100.0%)** | `TP=22, FP=1, FN=6` (`95.65%` P, `95.65%` supported R, `13/13` grounded) |
| **69-Doc Release Challenge Cohorts** | `docs/audit/release-challenge/run.py` | **Zero regressions** | `labels.txt` (`25/25`, `26/27` QA), `academic.txt` (`16/16`, `21/21` QA), `confirmation.txt` (`4/4`, `6/6` QA), `connectivity.txt` (`1/1`, `3/3` QA) |
| **Built-In Golden Evaluator** | `DocuMindService.run_system_evaluation()` | **21/21 (100.0%)** | `100%` answer, exact-match, reasoning & provenance accuracy (`82.65 ms` avg) |
| **Symbolic AI AST Scan** | AST walk over `38` Python files | **0 violations** | `FORBIDDEN: []` (zero LLM/ML/NLP/embedding imports) |

---

## 4. Modified & Added Files

- [modules/knowledge_base/relationship_registry.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/relationship_registry.py) — Registered canonical `'reports to'` organizational reporting relation.
- [modules/knowledge_base/context_resolver.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/context_resolver.py) — Added leadership/executive role nouns & `'reports to'` to person typing.
- [modules/knowledge_base/fact_extractor.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/fact_extractor.py) — Added subject dangling-conjunction & verb-leakage guards, `REPORTS_TO`, `IS_A_DEFINITE_ROLE`, colon-intro framing stripping, expanded Rule 7 (`and`/`but`/`as well` + `.rstrip('.')`), and `CONNECTS` vs `link` precedence split.
- [modules/question_processor/classifier.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/question_processor/classifier.py) & [modules/question_processor/parser.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/question_processor/parser.py) — Added `'reporting'` question classification and forward/reverse/boolean parsing.
- [modules/answer_generator/generator.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/answer_generator/generator.py) — Added `'reporting'` single/plural subject and boolean templates.
- [tests/test_org_and_extended_suite.py](file:///c:/Users/prakr/Downloads/AI%20assignment/tests/test_org_and_extended_suite.py) — Added `120` automated unit/integration tests across TXT/DOCX/PDF.
- `docs/audit/10-organizational-grammar-validation-report.md` — This validation report.
