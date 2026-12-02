# DocuMind AI — Remaining Limitations, Architectural Boundaries & Unverified Items

**Branch:** `audit/remediation-2026`  
**Audit Date:** 2026-12-02

Following Phase 5 remediation and Phase 6 validation, all critical (`P0`) and high (`P1`) confirmed functional/security defects identified in [01-limitations-report.md](file:///c:/Users/prakr/Downloads/AI%20assignment/docs/audit/01-limitations-report.md) were resolved and verified. The items below remain honestly documented as architectural boundaries of classical symbolic AI, explicitly unsupported natural-language constructs, minor residual non-blocking behaviors, or environment-specific unverified runtime configurations.

---

## 1. Architectural Boundaries (By Design — Classical Symbolic Constraints)

1. **Closed Relational Predicate Set (`ARCH-001`):**
   - Extraction and reasoning operate deterministically over the canonical predicates defined in [relationship_registry.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/relationship_registry.py) and `FACTUAL_PATTERNS` in [fact_extractor.py](file:///c:/Users/prakr/Downloads/AI%20assignment/modules/knowledge_base/fact_extractor.py) (`capital of`, `located in`, `is a city in`, `is a state in`, `is a country in`, `part of`, `borders`, `produces`, `established in`, `founded in`, `developed by` / passive & active creators, `has name`, `lives in`, `works at`, `studies at`, `belongs to`, `is a`, `has`).
   - Open-domain verbal predicates outside this declarative catalog (e.g., `"X collaborates with Y"`, `"X exported 12% more steel"`) are intentionally skipped (counted under `skipped_sentences` in `extraction_diagnostics`) rather than guessed via statistical or LLM models.

2. **Open-World Assumption (OWA) Without Negative Knowledge Base Storage (`ARCH-002`):**
   - Negated statements (`"Pluto is not a planet"`, `"Kishore has no watch"`) and hypothetical/uncertain clauses (`"Suppose..."`, `"Perhaps..."`, `"Some critics say..."`) are rejected and tracked under `negated_or_uncertain_skipped`, preventing fabricated positive facts.
   - However, DocuMind AI does not yet store explicit negative propositions (`fact_status='negated'`) to distinguish `"explicitly known to be false"` (`No, Pluto is not a planet`) from `"unknown"` under OWA; negated propositions return `unknown`.

3. **Non-OCR PDF Text Extraction (`ARCH-003`):**
   - `PDFExtractor` reads embedded text objects via PyMuPDF (`fitz`). Scanned image-only PDFs or bitmap diagrams return empty/whitespace text (`0` facts) and trigger extraction failure/warning diagnostics.

4. **Strict Deterministic Anaphora (`ARCH-004`):**
   - Singular third-person pronouns (`He`, `She`, `It`) resolve only when an unambiguous person or non-person antecedent is tracked in the preceding document context (`DocumentContext`). Plural pronouns (`They`, `These`, `Those`), cataphora, and ambiguous multi-candidate antecedents remain unmerged (`unresolved_pronoun_skipped`) rather than guessing.

---

## 2. Residual Non-Blocking Behaviors & Corpus Observations

1. **Unlabelled Benign Extractions (`16` FP on dev / `3` FP on holdout):**
   - Inspection of dev FPs showed that dual-role sentences (e.g., `"Alan Turing was a mathematician and computer scientist."` -> `('Alan Turing', 'is a', 'computer scientist')` in addition to `'mathematician'`) and secondary clauses legitimately present in the source text were extracted cleanly by the remediated classifier/clause splitter while missing from the baseline ground-truth label set. Rather than altering the labelled corpus, these are reported transparently (`98.25%` dev / `99.24%` holdout precision).

2. **Per-Workspace (Non-Multi-Tenant) Speaker Scoping (`LIM-014` partial caveat):**
   - `EntityRegistry` is now thread-safe (`RLock`), and pronoun context is strictly scoped per document during extraction (`DocumentContext`).
   - However, first-person queries at ask time (`"Where do I live?"`) still resolve `"I"` against `get_primary_speaker()`, because the application schema is single-workspace rather than multi-user/multi-tenant (`UNSUP-003`).

3. **Synchronous Export Evaluation (`export_service.py`):**
   - `export_workspace_json` / `/api/export/pdf` runs `run_system_evaluation()` (21 golden cases, ~1.5s) inline at export time to populate Section 5 of the workspace report. Acceptable for interactive single-user export, though slow under repeated automated export polling.

4. **Frontend Table Display Window (`static/js/main.js`):**
   - KB Explorer initially fetches up to `500` facts (`limit=500`, clamped server-side) without interactive page controls (`Prev`/`Next`) in the DOM for KBs exceeding 500 facts; the JSON/PDF exports and `/api/facts?offset=...` API remain available for larger KBs.

5. **Minor Entity Classification Heuristic in `entity_matches_scope`:**
   - Rule `"X is a city in Y"` infers `Y` as a potential `'state'` if no `is a country` fact exists for `Y`. Thus for `"Paris is a city in France. France is a country in Europe."`, `"France"` matches both `country` (explicit) and `state` (inferred from `is a city in`). Explicit administrative declarations (`is a country in` / `is a state in`) remain recommended when both levels coexist.

6. **Inference Rule Accounting Consistency:**
   - `get_all_rules(include_extended=False)` defines `4` core textbook rules (`R1`–`R4`), while `get_all_rules(include_extended=True)` activates `11` total rules (`R1`–`R11`). Dashboard badges (`stats.active_rules_count`) dynamically reflect `get_all_rules()` (`4` canonical rules displayed), while runtime deduction in `DocuMindService` uses `include_extended=True` (`11` rules).

---

## 3. Environment-Specific Unverified Runtime Configurations

- **Linux `gunicorn app:app` Multi-Worker Runtime (`UNVER-003`):**
  - Production hosts on Render using `gunicorn app:app` (`render.yaml`). Local development and browser testing executed on Windows using Flask's built-in WSGI server (`gunicorn` requires POSIX `fcntl`). Concurrency behavior under SQLite WAL mode was instead stress-tested locally using multi-threaded `ThreadPoolExecutor` tests (`test_concurrent_uploads_and_queries`).
- **Missing Pre-Existing External Fixture (`UNVER-002`):**
  - `2` tests in `tests/test_final_acceptance.py` (`test_05`, `test_06`) skip conditionally because `uploads/ef5faeb6_DocuMind_Expanded_PDF_Acceptance_Test.pdf` is not committed to git (`346` active tests execute and pass).
- **Live Render Production Mutations (`UNVER-001`):**
  - Per audit constraints, live `https://documind-ai-jiui.onrender.com/` was verified strictly read-only via HTTP `GET /api/status` (`200 OK`); no production uploads, queries, or resets were executed.

---

## 4. Non-Blocking Browser Visual & Layout Findings (`Phase 7`)

During interactive browser testing at `http://127.0.0.1:5055` (`1280x800` desktop and `390x844` mobile viewports), all `8` functional workflows passed with `0` console errors and `0` HTTP `4xx/5xx` responses across `50` network requests. The following non-blocking UI polish items remain:

1. **Dark-Theme Text Contrast:** In Obsidian Dark mode, dark text colors appear on several dark surfaces (KPI card numerals, selected filename badge, and modal/section headings such as *"Nuke Workspace Data"*).
2. **Mobile Viewport (`390x844`) Header & Sample-Chip Clipping:** No page-level horizontal scrollbar occurred (`body` width `375.2px <= 406px`), but header status badges (`4 Rules Active`, `16 MB Limit`) and long sample Q&A chips overflow/clip horizontally, and restoring from `390x844` to `1280x800` leaves the mobile top bar visible until reload.
3. **Evaluation Ratio Display Formatting & Table Scroll:** In the System Evaluation summary panel, macro retrieval precision (`0.9375`), recall (`1`), and F1 (`0.9583`) are displayed as `0–1` floats with a literal `%` suffix rather than scaled by `100`, and rightmost columns (`Rules Fired`, `Latency`, `Outcome`) clip horizontally inside the `1280px` evaluation table container.
4. **Graph Label Overlap & Out-of-Scope Classification Heuristic:** Dense graphs (14 entities) show minor label adjacency overlap (`PowerStation`/`Switzerland`), and unconstrained open-domain questions starting with `"What is ...?"` (e.g., `"What is the weather tomorrow?"`) match the `CLASSIFICATION` grammar pattern (`weather tomorrow, is a, ?`) and return `Unknown (Open-World)` rather than `Unsupported / Out-of-Scope`.

