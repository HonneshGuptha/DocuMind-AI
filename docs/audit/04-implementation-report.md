# DocuMind AI — Implementation Report

**Branch:** `audit/remediation-2026`  
**Baseline Commit:** `69cac1384cb7da20615fbadda9542ae98ba23da0`  
**Constraint Adherence:** 100% classical symbolic AI. Zero LLMs, zero machine learning, zero embeddings, zero external NLP libraries. Every modification uses deterministic string normalization, regular expressions, finite-state/dictionary lookups, relational SQLite persistence, and rule-based forward/backward chaining.

---

## 1. Summary of Architecture & Pipeline Improvements

Remediation targeted the complete end-to-end symbolic pipeline without sacrificing backwards compatibility or explainability:

1. **Line-Break Normalization & Sentence Boundary Protection** ([fact_extractor.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/fact_extractor.py)):
   - Protected expanded scholarly/technical abbreviations (`Dr.`, `Prof.`, `U.S.`, `U.S.A.`, `U.K.`, `Ph.D.`, `Fig.`, `Eq.`, `Vol.`, `No.`, `Inc.`, `Ltd.`, months, etc.), chained multi-initial names (`Dr. A. P. J. Abdul Kalam`, `Dr. R. T. Novak`), decimals/versions (`99.4%`, `v1.05`, `Fig. 2.1`), and 1–3 digit section headings (`1. `, `2) `) while avoiding misclassifying wrapped 4-digit years (`2005.`) as headings.
   - Merged visual line wraps cleanly when a fragment lacks sentence terminal punctuation or finite predicate verbs (`Rohan\nSharma`, `Academy\nVortex`, `founded in\n2005`), while keeping unpunctuated multi-clause lines (`india.txt`) separate.
   - Stripped leading bullet markers (`-`, `*`, `•`, `▪`, `◦`, `‣`) and inline parentheticals (`(see Fig. 2.1, v1.05)`).

2. **Deterministic Clause Segmentation & Structural Guards** ([fact_extractor.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/fact_extractor.py)):
   - Added `_decompose_single_clause` to split semicolons, subject-position appositives (`"X, the capital of Y, ..."` / `"X, a kind, ..."`), medial and trailing relative clauses (`which` / `who` / `that`), leading concession clauses (`While X ..., Y ...`), coordinate clauses (`, and `, `, while `, `, whereas `, `, but `), shared-subject coordinated verbs (`X borders Y and produces Z`), dual-role classifications (`mathematician and computer scientist`), and multi-valued coordinate objects (`borders France and Poland`).
   - Added active-voice creator/production patterns (`AUTHORED_ACTIVE_QUOTED`, `AUTHORED_ACTIVE`, `PRODUCED_BY`), optional locative/year trimming on `CREATED_BY`, and pipe-table row normalization (`CERN Lab | located in | Zurich` -> `"CERN Lab is located in Zurich."`).
   - Enforced strict structural guards in `FactPattern.match`: rejected `?`-ended strings, `FORBIDDEN_SUBJECTS` (`what`, `who`, `where`, `when`, `why`, `how`, `which`, `there`, `here`, `this`, `that`, etc.), speculative/hypothetical clauses (`SPECULATIVE_PREFIX_RE`), explicit negations (`NEGATION_RE`, `"has no watch"`), percentage pseudo-entities, runaway clauses (>10 words or embedded verbs/relativizers in `object`), idiomatic states (`located in turmoil`), and incomplete trailing prepositions.
   - Added `extract_facts_with_diagnostics` returning exact sentence/skip/negation/pronoun/duplicate telemetry surfaced to callers and the web UI.

3. **Type-Aware Pronoun & Entity Resolution** ([context_resolver.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/context_resolver.py), [entity_registry.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/entity_registry.py)):
   - Separated person vs. non-person entity tracking (`infer_entity_category`, `last_person_subject`, `last_non_person_subject`).
   - Bound `He`/`She` strictly to prior person subjects and `It` strictly to prior non-person subjects; skipped unresolved pronouns with diagnostic counters instead of misbinding `"He works at KPMG"` to `"Tokyo"`.
   - Protected `EntityRegistry.register_entity` and `resolve_entity` with `threading.RLock()` for concurrent requests.

4. **Document Ingestion, Storage & Concurrency** ([extractor.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/document_processor/extractor.py), [database.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/database.py), [repository.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/repository.py)):
   - Updated `DOCXExtractor.extract` to iterate `doc.element.body.iterchildren()`, preserving paragraph/table reading order and deduplicating horizontally merged table cells while preserving `col1 | col2 | col3` serialization.
   - Configured SQLite with `timeout=30.0`, `PRAGMA busy_timeout = 5000`, and `PRAGMA journal_mode = WAL`.
   - Included `canonical_predicate`, `subject_entity_id`, `object_entity_id`, and `fact_status` in `_FACT_SELECT_COLS` across all read queries; escaped `%`/`_` wildcards in partial `LIKE` searches; added `(predicate = ? OR canonical_predicate = ?)` exact predicate matching.

5. **Question Parsing, Retrieval & Symbolic Reasoning** ([classifier.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/question_processor/classifier.py), [parser.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/question_processor/parser.py), [retrieval.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/question_processor/retrieval.py), [rule_matcher.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/reasoning_engine/rule_matcher.py), [forward_chaining.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/reasoning_engine/forward_chaining.py), [backward_chaining.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/reasoning_engine/backward_chaining.py)):
   - Added boolean and passive/active question forms (`Is X the capital of Y?`, `Does X produce Y?`, `Does X live/work/study...?`, `Was X developed/founded...?`, `Did X develop Y?`, `district`/`territory` administrative queries).
   - Replaced unsafe substring retrieval in `QuestionRetriever` with `exact=True` plus Python word-boundary checks for `is a` role classification.
   - Added predicate pre-indexing in `RuleMatcher`; increased default `ForwardChainer` bounds (`max_facts=500`, `max_iterations=12`); added derived-closure two-pass subgoal proving in `BackwardChainer` so multi-hop goals prove cleanly while preserving `R8`/`R10` specificity before `R2`.

6. **Orchestration, Answer Formatting, API Bounds & Frontend Security** ([app_service.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/app_service.py), [generator.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/answer_generator/generator.py), [app.py](file:///c:/Users/prakr/Downloads/AI%20assignment/app.py), [export_service.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/export_service.py), [main.js](file:///c:/Users/prakr/Downloads/AI%20assignment/static/js/main.js), [index.html](file:///c:/Users/prakr/Downloads/AI%20assignment/templates/index.html)):
   - Removed the `or inf_p == 'located in'` predicate-bleed bug and wrong-scope fallback in `DocuMindService.answer_question`; added recursive country->continent inference in `entity_matches_scope` and alias expansion during boolean backward chaining; added orphan file cleanup on failed uploads and upload extraction diagnostics/warnings.
   - Added `R11` to `RULE_DISPLAY_NAMES`, boolean rendering for `lives in`/`works at`/`studies at`/`founded in`/`developed by`, and formatted `capital of` conflict messages.
   - Clamped `/api/facts` and `/api/history` pagination bounds (`limit` `1..500`, `offset >= 0`).
   - Escaped dynamic HTML in `static/js/main.js`, removed inline `onclick` question injection, fixed `copyDeductiveProof`, `filterEvalCases`, duplicate upload handling, and dynamic `active_rules_count` display in [index.html](file:///c:/Users/prakr/Downloads/AI%20assignment/templates/index.html) and [export_service.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/export_service.py).

---

## 2. Modified and Added Source Files

| File | Change Type | Purpose |
| :--- | :--- | :--- |
| [fact_extractor.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/fact_extractor.py) | Modified | Line-break & abbreviation normalization, clause decomposition, guards, diagnostics |
| [context_resolver.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/context_resolver.py) | Modified | Person vs. non-person entity typing & unambiguous `He`/`She`/`It` resolution |
| [entity_registry.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/entity_registry.py) | Modified | Thread-safe `RLock` protection around registration & lookup |
| [database.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/database.py) | Modified | SQLite `WAL` journal mode, `timeout=30.0`, `busy_timeout=5000` |
| [repository.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/repository.py) | Modified | Extended SELECT metadata, LIKE escaping, exact canonical predicate lookup |
| [extractor.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/document_processor/extractor.py) | Modified | DOCX body child iteration preserving paragraph/table order & merge dedup |
| [classifier.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/question_processor/classifier.py) | Modified | Boolean & passive/active question patterns |
| [parser.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/question_processor/parser.py) | Modified | Boolean/passive query parsing & `district`/`territory` support |
| [retrieval.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/question_processor/retrieval.py) | Modified | Exact/alias retrieval & word-boundary role classification |
| [rule_matcher.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/reasoning_engine/rule_matcher.py) | Modified | Predicate indexing for deterministic rule matching |
| [forward_chaining.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/reasoning_engine/forward_chaining.py) | Modified | Raised default closure bounds (`max_facts=500`, `max_iterations=12`) |
| [backward_chaining.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/reasoning_engine/backward_chaining.py) | Modified | Two-pass derived intermediate subgoal proving preserving `R8`/`R10` specificity |
| [app_service.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/app_service.py) | Modified | Predicate-bleed removal, strict scope filtering, diagnostics, cleanup |
| [generator.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/answer_generator/generator.py) | Modified | `R11` name, boolean templates, `capital of` conflict formatting |
| [export_service.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/export_service.py) | Modified | Dynamic rule count label in PDF metrics summary |
| [app.py](file:///c:/Users/prakr/Downloads/AI%20assignment/app.py) | Modified | Bounded pagination clamping on `/api/facts` and `/api/history` |
| [main.js](file:///c:/Users/prakr/Downloads/AI%20assignment/static/js/main.js) | Modified | XSS sanitization, safe event listeners, proof copy, duplicate UI, 500-fact table cap |
| [index.html](file:///c:/Users/prakr/Downloads/AI%20assignment/templates/index.html) | Modified | Dynamic `{{ stats.active_rules_count }}` counters & filter button `this` arg |
| [test_audit_edge_and_property.py](file:///c:/Users/prakr/Downloads/AI%20assignment/tests/test_audit_edge_and_property.py) | Added | Property-based, fuzz, cycle, security & concurrency tests |
| [test_audit_regressions.py](file:///c:/Users/prakr/Downloads/AI%20assignment/tests/test_audit_regressions.py) | Added | 12 regression tests covering `LIM-001`–`LIM-015` |
| [build_corpus.py](file:///c:/Users/prakr/Downloads/AI%20assignment/tests/corpus/build_corpus.py), [run_corpus_benchmark.py](file:///c:/Users/prakr/Downloads/AI%20assignment/tests/corpus/run_corpus_benchmark.py) | Added | 149-document TXT/DOCX/PDF corpus builder & benchmark runner |
