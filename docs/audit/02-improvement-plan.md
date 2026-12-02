# DocuMind AI — Prioritized Improvement Plan

**Branch:** `audit/remediation-2026`  
**Baseline Commit:** `69cac1384cb7da20615fbadda9542ae98ba23da0`  
**Constraint Compliance:** Strictly classical symbolic AI (rule-based linguistics, deterministic regex/FSM clause parsing, relational SQLite KB, Horn-clause forward/backward chaining, deterministic templates). Zero LLMs, zero embeddings, zero ML/external NLP libraries.

---

## Priority Matrix

| Priority | Issue IDs | Focus Area |
| :--- | :--- | :--- |
| **P0 (Critical)** | `LIM-002`, `LIM-004`, `LIM-005`, `LIM-006`, `LIM-015` (XSS) | Eliminate logically invalid/fabricated answers, question-word subjects, negation inversion, SQL LIKE wildcard collisions, and Stored XSS. |
| **P1 (High)** | `LIM-001`, `LIM-003`, `LIM-007`, `LIM-008`, `LIM-009`, `LIM-010`, `LIM-011`, `LIM-012` | Fix long-paragraph extraction, clause segmentation, abbreviation/PDF wrap normalization, pronoun safety, list splitting, backward-chaining completeness, boolean/passive questions, and geographic scope enforcement. |
| **P2 (Medium)** | `LIM-013`, `LIM-014`, `LIM-015` (UX), `LIM-016` | DOCX table extraction, DB extended-column persistence, extraction diagnostics, SQLite WAL/timeout concurrency, API pagination clamping, failed-upload cleanup, frontend UX fixes. |
| **P3 (Optional)** | Documentation & Rule/Entity Catalog Alignment | Update `README.md`, `templates/index.html` rule counters, and audit artifacts. |

---

## Detailed Remediation Mapping

### 1. P0 Fixes

#### `PLAN-P0-1`: Eliminate Predicate Bleed & Wrong-Scope Fallbacks in Query Answering (`LIM-005`, `LIM-012`)
- **Files:** `modules/app_service.py`
- **Solution:**
  1. Remove `or inf_p == 'located in'` from `answer_question` (`line 634`); match only `inf_p == query_pred` (or canonical equivalent via `GLOBAL_RELATIONSHIP_REGISTRY`).
  2. When `target_scope` (`country`, `continent`, `state`, `city`) is explicitly requested and no direct or inferred fact satisfies `entity_matches_scope(...)`, do **not** fall back to `matching_inferred[0]`; instead return `unknown` with an accurate scope explanation.
- **Risks:** Existing `test_india_acceptance.py` / `test_final_acceptance.py` expectations on `"Where is Bangalore located?"` (no scope -> returns India via R1) must remain intact.
- **Acceptance Criteria:** `"What does Karnataka produce?"` returns `unknown` (never `"Karnataka produces India."`); `"Which country does X belong to?"` never returns a state/city.
- **Regression Tests:** `tests/test_audit_regressions.py` (`test_no_located_in_predicate_bleed`, `test_target_scope_no_wrong_tier_fallback`).

#### `PLAN-P0-2`: Fix Exact/Alias Matching in `QuestionRetriever` (`LIM-006`)
- **Files:** `modules/question_processor/retrieval.py`, `modules/knowledge_base/repository.py`
- **Solution:**
  1. Use `exact=True` in `QuestionRetriever.retrieve` (`Case A1`, `Case B`, `Case C`, `Case D`) instead of substring `LIKE '%...%'`.
  2. For `Case A2` (role classification e.g. `"student"` matching `"AI and ML engineering student"`), use word-boundary token containment in Python after exact predicate match (`predicate='is a'`), never substring SQL `LIKE` across predicates.
  3. In `repository.search_facts`, escape `%` and `_` when `exact=False` (`ESCAPE '\\'`), and also select/filter `canonical_predicate` when appropriate.
  4. In `QuestionRetriever` open identity search (`Who is X?`), search exact subject/object entity aliases first before falling back.
- **Risks:** Ensure `test_06_am_i_a_student` (`"student"` matching `"AI and ML engineering student"`) and `test_question_processor.py` (`search_by_subject` partial tests) continue passing.
- **Acceptance Criteria:** Querying `"C"` never retrieves `"Central Bank"`; `"What is Karnataka?"` never retrieves `('Karnataka', 'is a state in', 'India')` as `"Karnataka is a India."`.
- **Regression Tests:** `test_no_like_substring_collision_short_entities`, `test_no_is_a_predicate_collision`.

#### `PLAN-P0-3`: Reject Interrogatives, Expletives, Negation, and Uncertainty in `FactExtractor` (`LIM-002`, `LIM-004`)
- **Files:** `modules/knowledge_base/fact_extractor.py`
- **Solution:**
  1. Reject subjects that are interrogatives (`what`, `who`, `where`, `when`, `why`, `how`, `which`, `whose`, `whom`), demonstratives/expletives (`there`, `here`, `this`, `that`, `these`, `those`), or sentence-initial question auxiliaries (`is`, `are`, `was`, `were`, `do`, `does`, `did`, `can`, `could`, `should`, `would`, `will`).
  2. Reject sentences/clauses ending in `?`.
  3. Add deterministic negation and epistemic/conditional guards:
     - Reject speculative/hypothetical/conditional prefixes (`perhaps`, `maybe`, `possibly`, `probably`, `allegedly`, `reportedly`, `supposedly`, `suppose`, `assume`, `if`, `whether`, `unless`, `rumored`, `unlikely`).
     - Reject negated predicates/objects (`is not`, `are not`, `was not`, `were not`, `does not`, `do not`, `did not`, `cannot`, `can't`, `never`, `no longer`, and objects starting with `no ` / `not ` / `nothing` / `none` such as `"has no watch"`). Track skipped/negated counts in extraction diagnostics!
- **Risks:** Must not reject valid entities like `"No. 1"` if any, or `"North Korea"` (`\bno\b` word boundary, not substring `no`).
- **Acceptance Criteria:** 0 question-word subjects and 0 negated/speculative false positives across the 104-doc dev corpus.
- **Regression Tests:** `test_reject_question_word_subjects`, `test_reject_negated_and_speculative_statements`.

#### `PLAN-P0-4`: Remediate Frontend XSS & Event/Proof Copy Bugs (`LIM-015`)
- **Files:** `static/js/main.js`, `templates/index.html`
- **Solution:**
  1. Escape all dynamic strings (`applied_rule_ids`, `f.fact_id`, `f.subject`, `f.predicate`, `f.object`, `doc.file_format`, `c.case_id`, `c.actual_status`, `c.expected_status`, `rulesStr`) with `escapeHtml(...)`.
  2. Replace inline `onclick="setQuery(...)"` in `loadQuestionHistory` with DOM `addEventListener` / `data-question` attribute binding.
  3. Fix `copyDeductiveProof()` to copy `lastAnswerData.explanation` when it is a string.
  4. Pass button `this` explicitly to `filterEvalCases(filterType, this)` instead of implicit `event`.
  5. Handle `status === 'duplicate'` in upload UI cleanly with an informative warning banner and optional Force Re-ingest button.
  6. Update `templates/index.html` rule count display dynamically or accurately (`11 Rules` / `active_rules_count`).
- **Acceptance Criteria:** No unescaped HTML interpolation of user/document strings; browser tests pass with 0 console errors.

---

### 2. P1 Fixes (Core Extraction, Parsing & Reasoning)

#### `PLAN-P1-1`: Deterministic Linebreak Normalization, Abbreviation Protection & Sentence Segmentation (`LIM-008`)
- **Files:** `modules/knowledge_base/fact_extractor.py`
- **Solution:**
  1. Expand `ABBREVIATIONS` with academic/technical abbreviations (`U.S.A.`, `Ph.D.`, `B.Tech.`, `M.Tech.`, `B.Sc.`, `M.Sc.`, `St.`, `Mt.`, `Fig.`, `Eq.`, `Vol.`, `No.`, `Inc.`, `Ltd.`, `Corp.`, `Co.`, `Jr.`, `Sr.`, `Jan.`, `Feb.`, `Mar.`, `Apr.`, `Aug.`, `Sept.`, `Oct.`, `Nov.`, `Dec.`, `et al.`, `ca.`, `p.`, `pp.`, `a.m.`, `p.m.`).
  2. Protect multi-initial person names (`A. P. J.`, `M. K.`, `J. R.`) and decimal/version numbers (`3.14`, `v2.4`, `Fig. 2.1`) deterministically before splitting.
  3. Strip leading numbered list prefixes (`1. `, `2) `) and bullet glyphs (`- `, `* `, `• `, `▪ `) from segmented lines/sentences so items like `"- Aurelia is the capital of Valoria."` extract cleanly.
  4. Improve `normalize_document_linebreaks`: merge wrapped lines inside paragraphs when a line does not end with terminal punctuation (`.`, `!`, `?`, `:`) and is not a section header or bullet item—even when the next line starts with a capitalized proper noun (`"Stanford\nUniversity"`, `"Guido van\nRossum"`). Preserve hyphenated compound words when appropriate vs PDF line-wrap hyphens cleanly without breaking existing `test_multiword_entity_linebreak_normalization`.
- **Acceptance Criteria:** PDF format parity rises from 37.5% toward >=95%; `Dr. A. P. J. Abdul Kalam` stays in 1 sentence.

#### `PLAN-P1-2`: Deterministic Clause Segmentation, Appositive Extraction, Coordinate Splitting & Object Bounds (`LIM-001`, `LIM-003`, `LIM-009`)
- **Files:** `modules/knowledge_base/fact_extractor.py`
- **Solution:**
  1. **Unicode & Punctuation Support:** Permit accented letters (`\w` / Unicode letters via `[^\W\d_]` or explicit extended Latin range) and safe entity punctuation while splitting clauses cleanly.
  2. **Deterministic Clause Decomposition (before pattern matching):**
     - Split on semicolons (`;`) into independent clauses (`"X was founded in 1885; it is located in Y"` -> 2 clauses).
     - Extract parenthetical/comma appositives: e.g., `"Cap, the capital of State, is a capital city"` -> emits `"Cap is the capital of State"` AND `"Cap is a capital city"`.
     - Split coordinate clauses joined by `, and `, `, while `, `, whereas `, `, but `, `, however ` (and unpunctuated `"X <rel> Y and X <rel> Z"` or `"X <rel> Y and <pronoun> <rel> Z"`) into independent clauses.
     - Extract non-restrictive/restrictive relative clauses: e.g., `"State is a state in Country, which is located in Continent."` or `"Lang is a kind that was developed by Author"` -> resolves `"which"`/`"that"` unambiguously to the immediately preceding NP/subject (`Country` or `Lang`) to produce BOTH clauses!
     - Strip trailing parenthetical citations like `(see Fig. 2.1, v1.05)` or leading discourse connectives (`However, `, `Furthermore, `, `Additionally, `, `In summary, `, `Meanwhile, `, `Moreover, `).
  3. **Active-Voice Creator/Founder & Passive Production Patterns:**
     - Support unquoted active voice: `"Dr. Alan Mercer developed AlgolScript."`, `"John Harvard founded Harvard University in 1636."`
     - Support passive `"X is produced by Y"`, `"X is bordered by Y"`.
     - Support `started in` in `ESTABLISHED_IN`, and compound sentences with `"and"` inside a single sentence (`"Lang was developed by Author, and it was established in 1988."`).
  4. **Coordinate-Object Decomposition (`LIM-009`):**
     - For multi-valued predicates (`borders`, `produces`), split `"A and B"` or `"A, B, and C"` into atomic triples `('France', 'borders', 'Germany')` and `('France', 'borders', 'Spain')` (guarding known multi-word names like `"AI and ML engineering student"` or `"Trinidad and Tobago"`).
  5. **Strict Object Bounds & Clause-Leak Guard (`LIM-001`):**
     - Enforce clause-marker guard (`that`, `which`, `because`, `although`, `whereas`, `while`, embedded finite verbs `is`/`are`/`was`/`were`) on `obj` as well as `cleaned_subject`.
     - Bound object length (e.g., reject objects > 10 words unless they match a bounded noun-phrase template, preventing any paragraph-sized objects).
- **Acceptance Criteria:** Zero oversized objects (`0`); dev extraction precision >= 95% and recall >= 90%.

#### `PLAN-P1-3`: Safe Deterministic Pronoun & Reference Resolution (`LIM-007`)
- **Files:** `modules/knowledge_base/context_resolver.py`, `modules/knowledge_base/fact_extractor.py`
- **Solution:**
  1. Resolve `It` / `Its` to the most recent singular non-person subject ONLY when there is a single unambiguous candidate in the immediately preceding sentence/clause (and never to a person).
  2. Resolve `He` / `She` to the most recent explicitly known person entity matching gender/person role (`is a physicist`, `Dr.`, `Prof.`, `Mr.`, `Mrs.`, `Ms.`, `has name`), NEVER falling back blindly to `established_entities[0]` or a geographic/non-person entity (`Tokyo`).
  3. Support clause-level pronoun propagation (e.g., `"X is a Y, and it was established in 2018"` -> `it` = `X`).
  4. When multiple plausible antecedents exist or antecedent is non-matching, skip resolution rather than fabricating a link.
- **Acceptance Criteria:** `"Tokyo is located in Japan. He works at KPMG."` does NOT extract `('Tokyo', 'works at', 'KPMG')`; `"Helios-9 is a space telescope. It was established in 2018."` extracts `('Helios-9', 'established in', '2018')`.

#### `PLAN-P1-4`: Complete Multi-Hop Backward Chaining & Boolean/Passive Question Coverage (`LIM-010`, `LIM-011`)
- **Files:** `modules/reasoning_engine/backward_chaining.py`, `modules/question_processor/classifier.py`, `modules/question_processor/parser.py`, `modules/answer_generator/generator.py`
- **Solution:**
  1. In `BackwardChainer._solve_premises`, when an intermediate variable (`Y` in `('X', pred, 'Y')`) is unbound, first search ground facts in `WorkingMemory`, and if no proof succeeds via ground facts alone, also generate candidate intermediate bindings by running recursive backward proofs or consulting forward-closure candidates over `WorkingMemory` (with cycle/depth tracking so termination is guaranteed and provenance traces remain exact!).
  2. Add missing boolean & passive/active question patterns in `QuestionClassifier` & `QuestionParser`:
     - `Is <e1> the capital of <e2>?`
     - `Does <e1> produce <e2>?`
     - `Does <e1> live/reside in <e2>?` / `Does <e1> work at/for <e2>?` / `Does <e1> study at <e2>?`
     - `Was <e1> founded/established/created/built in <year>?`
     - `Was <e1> developed/invented/authored/written/discovered by <e2>?` / `Did <e2> develop/invent/write <e1>?`
  3. Update `AnswerGenerator` templates for boolean responses on `produces`, `lives in`, `works at`, `studies at`, `established in`, `developed by`, and clean conflict phrasing.

---

### 3. P2 Fixes (Extraction Quality, Concurrency, Diagnostics, Exports)

#### `PLAN-P2-1`: DOCX Table Extraction, DB Extended-Column Persistence & Conflict Diagnostics (`LIM-013`, `LIM-014`, `LIM-016`)
- **Files:** `modules/document_processor/extractor.py`, `modules/knowledge_base/repository.py`, `modules/knowledge_base/database.py`, `modules/app_service.py`
- **Solution:**
  1. In `DOCXExtractor`, preserve document element order (paragraphs + tables in body order), deduplicate merged table cells, and emit structured `Entity | Relation | Target` rows cleanly so `FactExtractor` can convert 3-column SPO table rows into facts while skipping header rows (`Entity | Relation | Target`).
  2. Include `canonical_predicate`, `subject_entity_id`, `object_entity_id`, `fact_status` in `repository.py` and `app_service.py` `SELECT` queries.
  3. Enable SQLite `timeout=30.0`, `PRAGMA journal_mode=WAL;`, `PRAGMA busy_timeout=5000;` in `database.get_connection` (for file-backed DBs).
  4. Add thread-safe locking / per-extractor registry isolation or lock in `EntityRegistry` so concurrent uploads never race.
  5. Add `extraction_diagnostics` to `FactExtractor` and `/upload` response (`total_sentences`, `matched_sentences`, `skipped_sentences`, `negated_or_uncertain_skipped`, `conflicting_facts_detected`, `warning` message when `facts_extracted == 0` or yield is low).
  6. Clamp `/api/facts` and `/api/history` pagination (`1 <= limit <= 500`, `offset >= 0`), and remove invalid/failed temporary files from `uploads/` when extraction fails.

---

## Verification & Acceptance Targets
- **Existing tests:** 100% pass (all non-skipped existing 326+ tests remain passing).
- **Critical regression tests:** 100% passing.
- **Inference rule suite:** 100% correctness (forward + backward chaining + cycle termination).
- **Provenance fidelity:** 100% on labelled validation corpus.
- **Extraction precision:** >= 95% on both dev and untouched holdout.
- **Extraction recall:** >= 90% within declared supported grammar on both dev and untouched holdout.
- **Supported query accuracy:** >= 95% on both dev and untouched holdout.
- **Oversized objects & question-word subjects:** 0.
