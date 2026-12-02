# DocuMind AI — Limitations and Defects Audit Report

**Audit Baseline Commit:** `69cac1384cb7da20615fbadda9542ae98ba23da0` (`main`)  
**Development Branch:** `audit/remediation-2026`  
**Audit Date:** 2026-12-02  
**Baseline Test Suites:**
- Existing unit/integration suite (`python -m unittest discover -s tests`): **328 tests** (326 passed, 2 skipped due to missing `uploads/ef5faeb6_DocuMind_Expanded_PDF_Acceptance_Test.pdf`), **88% statement coverage**.
- Phase 2 property/fuzz/security suite (`tests/test_audit_edge_and_property.py`): **8 passed**.
- Phase 2 149-document automated corpus benchmark (`tests/corpus/run_corpus_benchmark.py --split both --tag baseline`):
  - **Dev split (104 docs, 900 facts, 588 QA):** Extraction Precision **75.98%**, Recall **21.44%**, F1 **33.44%**; 23 oversized objects; 6 question-word subjects; Format Parity **37.5%**; QA Accuracy **34.86%**; Inference Accuracy **15.76%**.
  - **Holdout split (45 docs, 394 facts, 256 QA):** Extraction Precision **69.81%**, Recall **18.78%**, F1 **29.60%**; 8 oversized objects; Format Parity **20.0%**; QA Accuracy **30.47%**; Inference Accuracy **9.72%**.

---

## 1. Classification Taxonomy

| Category | Meaning |
| :--- | :--- |
| **Confirmed Defect** | Reproducible bug causing incorrect, invalid, missing, or unsafe output within intended symbolic AI scope. |
| **Architectural Limitation** | Structural boundary inherent to classical regex/Horn-clause symbolic AI without ML/NLP/LLMs. |
| **Unsupported Functionality** | Feature or linguistic construct outside the currently implemented grammar or rule set. |
| **Unverified Behaviour** | Behaviour not yet exercised against live external production infrastructure or specific unexecuted paths. |

---

## 2. Confirmed Defects

### `LIM-001` — Unbounded Regex Objects & Missing Clause Segmentation Swallowing Paragraphs
- **Classification:** Confirmed Defect  
- **Affected Feature:** Fact Extraction (`modules/knowledge_base/fact_extractor.py`)  
- **Severity:** **P1 (High)**  
- **Reproduction Steps:**  
  1. Upload or pass a multi-clause factual sentence without commas, e.g. `"Python is a high-level programming language that was developed by Guido van Rossum in 1991 and is widely used across software engineering."`
  2. Call `FactExtractor().extract_facts(text, 1)`.
- **Actual Output:** Extracts 1 fact: `('Python', 'is a', 'high-level programming language that was developed by Guido van Rossum in 1991 and is widely used across software engineering')`. Misses `('Python', 'developed by', 'Guido van Rossum')`.
- **Expected Output:** Extracts bounded, atomic SPO triples (`('Python', 'is a', 'high-level programming language')`, `('Python', 'developed by', 'Guido van Rossum')`, etc.) without swallowing subordinate/coordinate clauses into `object`.
- **Root Cause:** `FACTUAL_PATTERNS` (`modules/knowledge_base/fact_extractor.py:261-406`) anchor regexes with `^...$` and allow `(?P<object>[A-Za-z0-9\s\.\-\'’]*?)` with no clause splitter prior to matching, no relative/subordinate/coordinate clause boundary check on `obj`, and no object length/verb-phrase guard (`FactPattern.match` lines 232-254 only checks `clause_markers` on `cleaned_subject`, never on `obj`).
- **User Impact:** Directly explains the observed defect: long factual paragraphs yield few facts, with single-word subjects paired with paragraph-sized objects.
- **Workaround:** Manually rewrite documents into short, single-clause atomic sentences without commas or relative clauses.
- **Evidence:** Baseline reproduction script; `baseline_dev.json` (`23` oversized objects in dev, `dev_real_01`, `dev_parity_03_*`).

---

### `LIM-002` — Interrogative / Question Words & Expletives Extracted as Fact Subjects
- **Classification:** Confirmed Defect  
- **Affected Feature:** Fact Extraction (`modules/knowledge_base/fact_extractor.py`)  
- **Severity:** **P0 (Critical — logically invalid facts)**  
- **Reproduction Steps:**  
  1. Ingest text containing a period-terminated question, heading, or rhetorical question without `?`, e.g., `"What is a symbolic AI system that uses explicit rules and facts to answer questions from uploaded documents."` or `"How is a parser implemented in Python."`
- **Actual Output:** Extracts `('What', 'is a', 'symbolic AI system that uses explicit rules and facts to answer questions from uploaded documents')` and `('How', 'is a', 'parser implemented in python')`.
- **Expected Output:** Interrogative words (`What`, `Who`, `Where`, `When`, `Why`, `How`, `Which`, `Whose`, `Whom`) and expletives (`There`, `Here`) must not be accepted as entity subjects.
- **Root Cause:** `FactPattern.match` (`modules/knowledge_base/fact_extractor.py:232-240`) checks `clause_markers` (`is|are|was|were|am`, `that|which|who|whose|whom`), omitting `what`, `where`, `when`, `why`, `how`, `there`, `here`, `it`, `this`, `these`, `those`.
- **User Impact:** Pollutes the Knowledge Base with nonsensical question-word facts paired with full remaining clauses (`LIM-001` + `LIM-002`).
- **Workaround:** Strip all headings/questions phrased as `"What is..."` before upload.
- **Evidence:** `baseline_dev.json` (`6` question-word subjects in `dev_adv_00`..`dev_adv_03`).

---

### `LIM-003` — Commas, Semicolons, Parentheses, and Non-ASCII Characters Cause Complete Fact Loss
- **Classification:** Confirmed Defect  
- **Affected Feature:** Fact Extraction & Clause Segmentation (`modules/knowledge_base/fact_extractor.py`)  
- **Severity:** **P1 (High)**  
- **Reproduction Steps:**  
  1. Ingest `"Paris, the capital of France, is located in Europe."` or `"Stanford University was founded in 1885; it is located in California."` or `"Python (1991) is a programming language."`
- **Actual Output:** **0 facts extracted.**
- **Expected Output:** Extracts `('Paris', 'capital of', 'France')`, `('Paris', 'located in', 'Europe')`, `('Stanford University', 'founded in', '1885')`, etc.
- **Root Cause:** Every regex in `FACTUAL_PATTERNS` (`fact_extractor.py:263-405`) restricts character classes to `[A-Za-z0-9\s\.\-\'’]`, rejecting `,`, `;`, `(`, `)`, `:`, `/`, `–`, `—`, `%`, and accented Unicode letters; additionally, `extract_facts` runs patterns on raw unsplit sentences without clause/appositive/semicolon segmentation.
- **User Impact:** Realistic academic, Wikipedia, and textbook paragraphs yield near-zero facts (baseline dev recall **21.44%**).
- **Workaround:** Remove all punctuation except periods and split compound sentences manually.
- **Evidence:** `baseline_dev.json` (`707/900` expected facts missed in dev; `dev_parity_00_*` missing 9/10 facts).

---

### `LIM-004` — Negated, Hypothetical, and Uncertain Statements Extracted as Asserted Facts
- **Classification:** Confirmed Defect  
- **Affected Feature:** Fact Extraction (`modules/knowledge_base/fact_extractor.py`)  
- **Severity:** **P0 (Critical — logically invalid facts)**  
- **Reproduction Steps:**  
  1. Ingest `"Kishore has no watch. Suppose Mars is a planet. Perhaps Meridia is located in Antarctica."`
- **Actual Output:** Extracts asserted facts `('Kishore', 'has', 'no watch')`, `('Suppose Mars', 'is a', 'planet')`, `('Perhaps Meridia', 'located in', 'Antarctica')`.
- **Expected Output:** Negated possession (`has no`, `does not have`) must not become a positive possession of `"no watch"` (either mark negated/skip); hypothetical/uncertain prefixes (`Suppose`, `Perhaps`, `Maybe`, `If`, `Reportedly`, `Allegedly`) must not be stored as verified `fact_status='asserted'` ground facts.
- **Root Cause:** `FACTUAL_PATTERNS` (`fact_extractor.py:261-406`) has no negation detector (`no`, `not`, `never`, `neither`) and no epistemic modality/conditional guard; `FactExtractor.extract_facts` (`line 509`) hardcodes `fact_status="asserted"`.
- **User Impact:** Fabricates false positive assertions from negative or speculative statements.
- **Workaround:** None.
- **Evidence:** `baseline_dev.json` (`dev_conflict_00`..`03` spurious facts).

---

### `LIM-005` — Forward-Reasoning Predicate Bleed Returns Logically Invalid Answers (`"Karnataka produces India."`)
- **Classification:** Confirmed Defect  
- **Affected Feature:** Orchestration / Reasoning Integration (`modules/app_service.py`)  
- **Severity:** **P0 (Critical — logically invalid answers)**  
- **Reproduction Steps:**  
  1. Store `('Karnataka', 'is a state in', 'India')` and `('India', 'located in', 'Asia')`.
  2. Ask `"What does Karnataka produce?"` (where no `produces` fact exists for Karnataka).
- **Actual Output:** Returns `answered` with `"Karnataka produces India."` (or `"Karnataka produces Asia."`).
- **Expected Output:** Returns `unknown` (`"I could not find sufficient information in the knowledge base to answer this question."`).
- **Root Cause:** `DocuMindService.answer_question` (`modules/app_service.py:634`) matches inferred facts using `if subj_match and (inf_p == query.predicate.strip().lower() or inf_p == 'located in'):`. Any inferred `located in` triple overrides `produces`, `borders`, `capital of`, `established in`, or `developed by` when direct facts are absent, and `AnswerGenerator._render_template` formats it with the query's predicate template (`generator.py:415`).
- **User Impact:** Silently fabricates completely false factual answers across any entity that has inferred location facts.
- **Workaround:** None.
- **Evidence:** Verified directly via reproduction script (`Q1 (produces bleed): Karnataka produces India.`).

---

### `LIM-006` — `QuestionRetriever` Uses Substring `LIKE '%...%'` Instead of Exact/Alias Matching
- **Classification:** Confirmed Defect  
- **Affected Feature:** Question Retrieval (`modules/question_processor/retrieval.py`, `modules/knowledge_base/repository.py`)  
- **Severity:** **P0 (Critical — false matches & false conflicts)**  
- **Reproduction Steps:**  
  1. Store `('C', 'established in', '1972')` and `('Central Bank', 'established in', '1900')`.
  2. Ask `"When was C established?"`
- **Actual Output:** Returns `"Conflicting information found in the knowledge base: C was established in 1972 (Fact #3); Central Bank was established in 1900 (Fact #4)."`
- **Expected Output:** Returns `"C was established in 1972."`
- **Root Cause:** `QuestionRetriever.retrieve` (`modules/question_processor/retrieval.py:93, 101, 117, 132`) calls `self.repository.search_facts(...)` without `exact=True`, defaulting to `LOWER(col) LIKE LOWER('%...%')` (`repository.py:286-303`). Furthermore, `LIKE '%is a%'` matches `'is a state in'`, `'is a city in'`, and `'is a country in'`, and `%`/`_` in entity names act as unescaped SQL LIKE wildcards.
- **User Impact:** Short entity names (`C`, `AI`, `R`, `Go`, `UK`) collide with unrelated entities; `"What is Karnataka?"` collides with `"is a state in"`.
- **Workaround:** Avoid short entity names or overlapping substrings.
- **Evidence:** Verified directly via reproduction script (`Q2 (LIKE wildcard C)`).

---

### `LIM-007` — Third-Person Pronoun Misattribution & Unresolved Neutral Pronouns (`It`, `He`, `She`)
- **Classification:** Confirmed Defect  
- **Affected Feature:** Context & Pronoun Resolution (`modules/knowledge_base/context_resolver.py`)  
- **Severity:** **P1 (High)**  
- **Reproduction Steps:**  
  1. Ingest `"Tokyo is located in Japan. He works at KPMG."` or `"My name is Alice. Bob lives in Paris. He works at KPMG."` or `"Helios-9 is a space telescope. It was established in 2018."`
- **Actual Output:**
  - `"Tokyo is located in Japan. He works at KPMG."` -> `('Tokyo', 'works at', 'KPMG')`!
  - `"My name is Alice. Bob lives in Paris. He works at KPMG."` -> `('Alice', 'works at', 'KPMG')`!
  - `"It was established in 2018."` -> `('It', 'established in', '2018')`!
- **Expected Output:** `"It"` resolves to `"Helios-9"` only when a single non-person subject is unambiguous; `"He"`/`"She"` must never bind to a non-person (city/country/org) or blindly pick `established_entities[0]` when multiple candidates exist. Ambiguous pronouns must remain unresolved/skipped rather than misattributed.
- **Root Cause:** `ContextResolver.resolve_subject_reference` (`context_resolver.py:123-135`) reads `recent_gendered_entities` (which is never populated anywhere) and falls back to `context.established_entities[0]` (oldest entity in document, regardless of type or recency). `THIRD_PERSON_NEUTRAL` (`line 53`) is never handled in `resolve_subject_reference`.
- **User Impact:** Causes false attribution of actions/jobs to places or wrong people, and stores literal `"It"` entities.
- **Workaround:** Repeat full entity names in every sentence.
- **Evidence:** Verified via reproduction script (`He/She misattribution`) and `baseline_dev.json` (`dev_pron_tbl_00`: `['it', 'established in', '1996']`).

---

### `LIM-008` — Sentence Splitter Breaks on Initials, Extended Abbreviations, Decimals, and Numbered List Prefixes
- **Classification:** Confirmed Defect  
- **Affected Feature:** Sentence Segmentation & Linebreak Normalization (`modules/knowledge_base/fact_extractor.py`)  
- **Severity:** **P1 (High)**  
- **Reproduction Steps:**  
  1. Ingest `"Dr. A. P. J. Abdul Kalam was a scientist."` or `"1. Tokyo is the capital of Japan."` or `"Stanford\nUniversity was established in 1885."` or `"- Aurelia is the capital of Valoria."`
- **Actual Output:**
  - `"Dr. A. P. J. Abdul Kalam..."` splits into `['Dr. A.', 'P.', 'J.', 'Abdul Kalam was a scientist.']`.
  - `"1. Tokyo is..."` preserves `"1. Tokyo"` as subject if matched, or fails.
  - `"Stanford\nUniversity..."` splits into `['Stanford', 'University was established in 1885.']` (PDF wrap loss).
  - `"- Aurelia..."` fails to match because leading bullet `-`/`*`/`•` is not stripped.
- **Root Cause:** `ABBREVIATIONS` (`fact_extractor.py:22-34`) only lists 11 tokens and omits academic degrees (`Ph.D.`, `B.Tech.`, `M.Sc.`), bibliographic markers (`Fig.`, `Vol.`, `No.`, `Eq.`), initials (`A. P. J.`), and `U.S.A.`. `normalize_document_linebreaks` (`lines 101-114`) fails to merge capitalized proper-noun continuations across PDF line breaks, strips hyphens destructively (`line[:-1] + next_line`), and `split_sentences` (`line 142`) retains `"1. "` prefixes inside sentence text instead of stripping list/bullet markers cleanly.
- **User Impact:** PDF format parity is only **37.5%** in dev (20% in holdout), and multi-initial academic names break mid-sentence.
- **Workaround:** Upload TXT files with manual single-line sentences and no initials/bullets.
- **Evidence:** `baseline_dev.json` (`dev_parity_00_pdf` vs `txt`, `dev_parity_03_txt`, `dev_geo_01` bullets).

---

### `LIM-009` — Coordinate Entities Merged into Single Object (`"Germany and Spain"`)
- **Classification:** Confirmed Defect  
- **Affected Feature:** Clause & List Extraction (`modules/knowledge_base/fact_extractor.py`)  
- **Severity:** **P1 (High)**  
- **Reproduction Steps:**  
  1. Ingest `"France borders Germany and Spain."`
- **Actual Output:** Extracts 1 merged triple: `('France', 'borders', 'Germany and Spain')`.
- **Expected Output:** Extracts 2 atomic triples: `('France', 'borders', 'Germany')` and `('France', 'borders', 'Spain')`.
- **Root Cause:** No coordinate-object decomposition for list predicates (`borders`, `produces`, `located in` cities/countries) when `"A and B"` or `"A, B, and C"` appears as object.
- **User Impact:** Boolean and WH queries like `"Does Spain border France?"` return `unknown` because the stored object is `"Germany and Spain"`.
- **Workaround:** Separate each bordered country or produced good into its own sentence.
- **Evidence:** Sample 2 reproduction & `dev_real_01` (`France borders Germany and Spain`).

---

### `LIM-010` — `BackwardChainer` Fails to Prove Multi-Hop Chains That `ForwardChainer` Proves
- **Classification:** Confirmed Defect  
- **Affected Feature:** Backward Chaining Engine (`modules/reasoning_engine/backward_chaining.py`)  
- **Severity:** **P1 (High)**  
- **Reproduction Steps:**  
  1. Load `('CapCity', 'capital of', 'StateY')`, `('StateY', 'is a state in', 'CountryZ')`, `('CountryZ', 'is a country in', 'ContinentW')`.
  2. Run `forward_chain` and `backward_chain(('CapCity', 'located in', 'ContinentW'), wm, rules=get_all_rules(True))`.
- **Actual Output:** `forward_chain` derives `('CapCity', 'located in', 'ContinentW')`, while `backward_chain` returns `is_proven=False`.
- **Expected Output:** `backward_chain` proves the goal via `R1` + `R7` + `R2` (or equivalent valid chain) with complete supporting fact IDs and rule traces.
- **Root Cause:** `_solve_premises` Cases B & C (`backward_chaining.py:393-460`) only query `working_memory.search_facts(..., exact=True)` for unbound intermediate variables (`Y`, `Z`) instead of recursively proving subgoals or using forward-derived intermediate links when ground links don't exist verbatim. Because `app_service.py:661` relies on `backward_chain(goal, wm)` to validate forward-discovered goals, valid multi-hop answers silently fall back to `unknown`.
- **User Impact:** Multi-hop questions like `"Which continent is Aurelia located in?"` fail even when all premises are in the KB.
- **Workaround:** Explicitly assert intermediate `located in` facts in the document.
- **Evidence:** Verified via reproduction script (`Forward chain inferred` vs `Backward chain proven?: False`).

---

### `LIM-011` — Missing Boolean & Passive/Active Question Forms (`"Is X the capital of Y?"`, `"Does X produce Y?"`)
- **Classification:** Confirmed Defect  
- **Affected Feature:** Question Classifier & Parser (`modules/question_processor/classifier.py`, `parser.py`)  
- **Severity:** **P1 (High)**  
- **Reproduction Steps:**  
  1. Ask `"Is Bangalore the capital of Karnataka?"`, `"Does Karnataka produce coffee?"`, `"Does Honnesh live in Bangalore?"`, `"Does Honnesh work at KPMG?"`, `"Was Python developed by Guido van Rossum?"`, or `"When was Stanford University founded?"` (Wait: `When was X founded?` works, `Was Stanford University founded in 1885?` fails).
- **Actual Output:** Returns `unsupported`.
- **Expected Output:** Parsed into boolean `StructuredQuery` (`expected_answer_field='boolean'`) and verified against KB/reasoning.
- **Root Cause:** `CLASSIFICATION_RULES` (`classifier.py:25-190`) and `_parse_*` (`parser.py`) omit boolean verification patterns for `capital`, `production`, `residence`, `employment`, `education`, `creator`, and `establishment`.
- **User Impact:** Users asking natural yes/no verification questions receive `Out-of-Scope` errors even when the KB holds the exact fact.
- **Workaround:** Rephrase as a WH-question (`What is the capital of Karnataka?`).
- **Evidence:** Reproduction script (`Q3`, `Q4`).

---

### `LIM-012` — Geographical Scope Filter Fallback Returns Wrong-Scope Entity (`app_service.py:652`)
- **Classification:** Confirmed Defect  
- **Affected Feature:** Geographical Scope Resolution (`modules/app_service.py`)  
- **Severity:** **P1 (High)**  
- **Reproduction Steps:**  
  1. Store only `('Mysore', 'is a city in', 'Karnataka')` (without country/continent facts).
  2. Ask `"Which country does Mysore belong to?"`
- **Actual Output:** Returns `"Mysore is located in Karnataka."` (Karnataka is a state, not a country).
- **Expected Output:** When an explicit scope (`country`, `continent`, `state`, `city`) is requested and no fact/inference matches that scope, return `unknown` rather than an entity of the wrong administrative type.
- **Root Cause:** `app_service.py:646-653` falls back to `if not selected_inf: selected_inf = matching_inferred[0]` even when `target_scope` is set and none of `matching_inferred` satisfies `entity_matches_scope`.
- **User Impact:** Misleads users by answering `"Karnataka"` when asked `"Which country..."`.
- **Workaround:** None.
- **Evidence:** Code inspection of `modules/app_service.py:580-655`.

---

### `LIM-013` — `DOCXExtractor` Table Parsing Drops Document Order & Unextractable Pipe Format; `repository.py` Omits Extended Columns
- **Classification:** Confirmed Defect  
- **Affected Feature:** DOCX Extraction & Repository Retrieval (`modules/document_processor/extractor.py`, `modules/knowledge_base/repository.py`)  
- **Severity:** **P2 (Medium)**  
- **Root Cause:**
  1. `DOCXExtractor.extract` (`extractor.py:140-152`) emits all paragraphs followed by all tables (`" | ".join(row_cells)`), duplicating merged cells and formatting table rows with `|` which `FactExtractor` cannot parse.
  2. `KnowledgeBaseRepository.get_all_facts`, `get_facts_by_document`, `search_facts` (`repository.py:225, 244, 314`) and `app_service.get_fact_by_id` (`app_service.py:187`) omit `canonical_predicate`, `subject_entity_id`, `object_entity_id`, `fact_status` from `SELECT`, discarding stored canonical metadata on read.
- **User Impact:** Structured DOCX tables contribute 0 facts; stored `canonical_predicate` is lost upon DB reload.
- **Evidence:** `dev_pron_tbl_00` (`FN=8` including the 2 table facts).

---

### `LIM-014` — Cross-Document Speaker Context Collision & Global Singleton Mutation
- **Classification:** Confirmed Defect  
- **Affected Feature:** Context Isolation & Thread Safety (`modules/knowledge_base/repository.py`, `fact_extractor.py`)  
- **Severity:** **P2 (Medium)**  
- **Root Cause:** `get_primary_speaker()` (`repository.py:395-416`) returns only the single latest speaker (`ORDER BY context_id DESC LIMIT 1`), silently shadowing earlier documents' speakers. Additionally, `FactExtractor` mutates module-level `GLOBAL_ENTITY_REGISTRY` (`fact_extractor.py:423, 488-489`) across unrelated documents and requests without locking.
- **User Impact:** Uploading Doc B with `"My name is Bob."` breaks first-person queries about Doc A (`"My name is Alice."`), and entity aliases bleed across isolated services in the same process.
- **Evidence:** Source inspection of `repository.py:395-416` and `fact_extractor.py:423, 488`.

---

### `LIM-015` — Stored XSS / Unescaped HTML Interpolation & Frontend Defects (`main.js`, `index.html`)
- **Classification:** Confirmed Defect  
- **Affected Feature:** Web Frontend & Security (`static/js/main.js`, `templates/index.html`)  
- **Severity:** **P0/P2 (Security + UX)**  
- **Root Cause:**
  1. `buildReasoningTimeline` (`static/js/main.js:668-672`) interpolates `data.applied_rule_ids`, `f.subject`, `f.predicate`, `f.object` into `.innerHTML` without `escapeHtml(...)`.
  2. `loadQuestionHistory` (`main.js:761`) uses inline `onclick="setQuery('${escapeHtml(item.question_text).replace(/'/g, "\\'")}')"` where HTML attribute entity decoding before JS execution creates an attribute-injection vector.
  3. `copyDeductiveProof` (`main.js:1272`) reads `lastAnswerData.explanation.full_report` (undefined because `explanation` is a string), falling back to `answer_text` instead of copying the proof report.
  4. `filterEvalCases` (`main.js:878-882`) relies on implicit global `event`.
  5. `loadKnowledgeBaseFacts` (`main.js:371`) hardcodes `limit=100` with no pagination or truncation indicator.
  6. Duplicate uploads (`status === 'duplicate'`) trigger `renderUploadError` (`main.js:272-280`) instead of a duplicate notification with Force Re-ingest.
  7. `templates/index.html:139, 193, 256, 258, 301` hardcode `"4 Rules Active"` / `"R1 to R4"` instead of `active_rules_count` (11 rules in `ALL_RULES`).
- **Evidence:** Source inspection of `static/js/main.js` and `templates/index.html`.

---

### `LIM-016` — Missing Extraction Diagnostics, Unbounded API Pagination, and Missing SQLite WAL/Busy-Timeout
- **Classification:** Confirmed Defect  
- **Affected Feature:** API Validation, Observability & Concurrency (`app.py`, `modules/app_service.py`, `modules/knowledge_base/database.py`)  
- **Severity:** **P2 (Medium)**  
- **Root Cause:**
  1. `process_uploaded_file` (`app_service.py:450-469`) returns `status='success'` with zero diagnostics when 0 or very few facts are extracted from multi-sentence text, silently discarding unsupported content.
  2. `/api/facts` and `/api/history` (`app.py:78-85, 210-217`) do not clamp negative or huge `limit`/`offset` values (`limit=-1` returns unbounded rows).
  3. Failed/corrupt uploads saved to `uploads/` (`app_service.py:379`) are never cleaned up on extraction failure.
  4. `database.py:94` connects without `timeout=30.0` or `PRAGMA busy_timeout` / `WAL` mode, increasing lock risk under multi-worker WSGI concurrency.
  5. `export_workspace_json` (`export_service.py:80`) runs the full 21-case `run_system_evaluation()` synchronously on every JSON/PDF export.
- **Evidence:** Source inspection of `app.py`, `modules/app_service.py`, `modules/knowledge_base/database.py`, `modules/export_service.py`.

---

## 3. Architectural Limitations (Classical Symbolic AI Scope)

- **`ARCH-001` — Closed Predicate Grammar:** Without statistical/neural NLP, relationships expressed via arbitrary metaphors, idioms, or unseen verb constructions outside `RelationshipRegistry` cannot be extracted reliably without risking false positives.
- **`ARCH-002` — Open-World Epistemology vs. Exhaustive Negation:** Under the Open-World Assumption, unrecorded facts yield `unknown`, not `false`; only explicitly negated statements (`is not`, `has no`) can justify falsehood or blocking assertion.
- **`ARCH-003` — Image-Only / Scanned PDFs:** `PDFExtractor` uses PyMuPDF raw text streams; image-only PDFs without embedded text streams cannot be read without OCR (which is out of scope).
- **`ARCH-004` — Ambiguous Coreference:** Pronouns (`He`, `She`, `They`, `It`) with multiple valid candidate antecedents in preceding context cannot be disambiguated deterministically without probabilistic coreference, and must therefore remain unmerged to avoid fabricating links.

---

## 4. Unsupported Functionality (Declared Boundaries)

- **`UNSUP-001`:** Open-domain causal/procedural questions (`Why ...?`, `How do I ...?`, subjective opinions, summarization).
- **`UNSUP-002`:** Complex nested propositional attitudes (`Alice believes that Bob said...`), counterfactual conditionals (`If X had been Y...`), and mathematical/temporal arithmetic (`how many years between...`).
- **`UNSUP-003`:** Multi-document user authentication / multi-tenant isolation (single-workspace academic application).

---

## 5. Unverified Behaviour

- **`UNVER-001` — Live Production Render Deployment (`https://documind-ai-jiui.onrender.com/`):** Not mutated during audit; read-only inspection scheduled for Phase 7.
- **`UNVER-002` — External Missing Acceptance Fixture:** `tests/test_final_acceptance.py` tests `test_05` and `test_06` skip because `uploads/ef5faeb6_DocuMind_Expanded_PDF_Acceptance_Test.pdf` is absent from the repository.
- **`UNVER-003` — Gunicorn Multi-Worker Runtime on Linux:** Local workspace runs on Windows (`waitress`/Flask dev server); `gunicorn app:app` (`Procfile`, `render.yaml`) cannot execute directly on Windows due to `fcntl` unavailability.
