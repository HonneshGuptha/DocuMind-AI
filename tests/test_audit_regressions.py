"""
Regression Test Suite for DocuMind AI Remediation Audit (LIM-001 through LIM-016)
Verifies every defect fixed during the comprehensive source-level and runtime audit.
"""

import io
import os
import tempfile
import shutil
import unittest
from docx import Document
from werkzeug.datastructures import FileStorage

from app import create_app
from config import TestingConfig
from modules.app_service import DocuMindService, entity_matches_scope
from modules.knowledge_base.fact_extractor import (
    FactExtractor,
    split_sentences,
    normalize_document_linebreaks,
)
from modules.knowledge_base.models import Fact
from modules.knowledge_base.database import init_db, get_connection
from modules.knowledge_base.entity_registry import GLOBAL_ENTITY_REGISTRY
from modules.knowledge_base.repository import KnowledgeBaseRepository
from modules.question_processor.classifier import QuestionClassifier
from modules.question_processor.parser import QuestionParser
from modules.reasoning_engine.backward_chaining import BackwardChainer
from modules.reasoning_engine.reasoning_models import Fact as ReasoningFact
from modules.reasoning_engine.working_memory import WorkingMemory
from modules.reasoning_engine.rule_base import get_all_rules
from modules.answer_generator.generator import AnswerGenerator
from modules.document_processor.extractor import DOCXExtractor


class AuditRegressionsTestCase(unittest.TestCase):
    """Focused regression tests for every defect remediated in Phase 5."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix="documind_reg_")
        self.db_path = os.path.join(self.tmp_dir, "test_reg.db")
        self.upload_dir = os.path.join(self.tmp_dir, "uploads")
        os.makedirs(self.upload_dir, exist_ok=True)
        init_db(self.db_path)
        self.service = DocuMindService(db_path=self.db_path, upload_folder=self.upload_dir)
        self.extractor = FactExtractor()

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _upload_text(self, filename: str, content: str):
        fs = FileStorage(stream=io.BytesIO(content.encode("utf-8")), filename=filename, content_type="text/plain")
        return self.service.process_uploaded_file(fs)

    # ------------------------------------------------------------------
    # LIM-001 & LIM-006: Long Paragraphs, Clause Segmentation, Initials & Wraps
    # ------------------------------------------------------------------
    def test_lim001_long_paragraph_decomposition_without_runaway_objects(self):
        text = (
            "1. Technical Profile of Python\n\n"
            "Python, a programming language, was developed by Guido van Rossum in 1991. "
            "Dr. A. P. J. Abdul Kalam lived in New Delhi, and he worked at ISRO. "
            "Paris, the capital of France, is located in Europe (see Fig. 2.1, v1.05). "
            "Germany borders France and Poland. "
            "While Valoria produces wheat, Nordland borders Oakhaven and produces silver."
        )
        facts = self.extractor.extract_facts(text, document_id=1)
        triples = {(f.subject.lower(), f.predicate.lower(), f.object.lower()) for f in facts}

        self.assertIn(("python", "is a", "programming language"), triples)
        self.assertIn(("python", "developed by", "guido van rossum"), triples)
        self.assertIn(("dr. a. p. j. abdul kalam", "lives in", "new delhi"), triples)
        self.assertIn(("dr. a. p. j. abdul kalam", "works at", "isro"), triples)
        self.assertIn(("paris", "capital of", "france"), triples)
        self.assertIn(("paris", "located in", "europe"), triples)
        self.assertIn(("germany", "borders", "france"), triples)
        self.assertIn(("germany", "borders", "poland"), triples)
        self.assertIn(("valoria", "produces", "wheat"), triples)
        self.assertIn(("nordland", "borders", "oakhaven"), triples)
        self.assertIn(("nordland", "produces", "silver"), triples)

        for f in facts:
            self.assertLessEqual(len(f.object.split()), 10, f"Runaway object: {f.object}")

    def test_lim006_abbreviations_decimals_and_linewrap_normalization(self):
        wrapped = (
            "HydroTurbine-4 is a energy generator that was developed by Dr.\n"
            "R. T. Novak in the U.S. and Europe (see Fig. 2.1, v1.05). It was\n"
            "established in 2011 with 99.4% calibration stability. Academy\n"
            "Vortex was established in 1955. Symbiosis College was founded in\n"
            "2005."
        )
        norm = normalize_document_linebreaks(wrapped)
        self.assertNotIn("2011 with 99.\n", norm)
        facts = self.extractor.extract_facts(wrapped, document_id=2)
        triples = {(f.subject.lower(), f.predicate.lower(), f.object.lower()) for f in facts}
        self.assertIn(("hydroturbine-4", "developed by", "dr. r. t. novak"), triples)
        self.assertIn(("hydroturbine-4", "established in", "2011"), triples)
        self.assertIn(("academy vortex", "established in", "1955"), triples)
        self.assertIn(("symbiosis college", "founded in", "2005"), triples)

    # ------------------------------------------------------------------
    # LIM-002: Interrogative, Negation, and Speculative Guards
    # ------------------------------------------------------------------
    def test_lim002_guards_reject_questions_negation_and_speculation(self):
        text = (
            "What is a symbolic AI system without machine learning? "
            "Some critics say what is an apple is debatable. "
            "Kishore has no watch. "
            "Pluto is not a planet. "
            "Suppose Mars is a capital of Venus. "
            "Perhaps Atlantis is located in Antarctica. "
            "Mars is a planet."
        )
        facts, diag = self.extractor.extract_facts_with_diagnostics(text, document_id=3)
        triples = {(f.subject.lower(), f.predicate.lower(), f.object.lower()) for f in facts}
        self.assertEqual(triples, {("mars", "is a", "planet")})
        self.assertGreaterEqual(diag["negated_or_uncertain_skipped"], 4)

    # ------------------------------------------------------------------
    # LIM-003, LIM-004, LIM-011: Predicate Bleed, LIKE Collision & Scope
    # ------------------------------------------------------------------
    def test_lim003_no_predicate_bleed_for_production_query(self):
        self._upload_text("geo.txt", "Mysore is a city in Karnataka. Karnataka is a state in India.\n")
        ans = self.service.answer_question("What does Karnataka produce?")
        self.assertEqual(ans["answer_status"], "unknown")
        self.assertNotIn("India", ans["answer_text"])

    def test_lim004_exact_predicate_lookup_prevents_like_false_conflict(self):
        self._upload_text("letters.txt", "C is a programming language. Central Bank was established in 1913.\n")
        ans = self.service.answer_question("When was C established?")
        self.assertEqual(ans["answer_status"], "unknown")
        self.assertNotIn("1913", ans["answer_text"])

    def test_lim011_scope_mismatch_returns_unknown_instead_of_wrong_scope(self):
        self._upload_text(
            "scoped.txt",
            "Paris is a city in France. France is a country in Europe.\n"
        )
        facts = self.service.repo.get_all_facts()
        self.assertTrue(entity_matches_scope("Europe", "continent", facts, GLOBAL_ENTITY_REGISTRY))
        self.assertFalse(entity_matches_scope("Europe", "state", facts, GLOBAL_ENTITY_REGISTRY))
        ans_ok = self.service.answer_question("Which continent is Paris located in?")
        self.assertEqual(ans_ok["answer_status"], "answered")
        self.assertIn("Europe", ans_ok["answer_text"])
        ans = self.service.answer_question("Which state is France located in?")
        self.assertEqual(ans["answer_status"], "unknown")
        self.assertNotIn("France", ans["answer_text"])
        self.assertNotIn("Europe", ans["answer_text"])

    # ------------------------------------------------------------------
    # LIM-005: Person vs Non-Person Context Resolution
    # ------------------------------------------------------------------
    def test_competing_person_subjects_leave_pronoun_unresolved(self):
        facts = FactExtractor().extract_facts(
            "Nina Reed is a professor and Maya West is a professor. She lives in Driftwood.", 1)
        self.assertEqual({f.triple for f in facts}, {
            ("Nina Reed", "is a", "professor"), ("Maya West", "is a", "professor")})

    def test_lim005_pronoun_type_separation(self):
        text = (
            "Tokyo is located in Japan. "
            "It is a capital city. "
            "He lives in Zurich. "  # No prior person -> safely skipped (never bound to Tokyo)
            "Honnesh lives in Bangalore. "
            "He works at KPMG."
        )
        facts, diag = self.extractor.extract_facts_with_diagnostics(text, document_id=4)
        triples = {(f.subject.lower(), f.predicate.lower(), f.object.lower()) for f in facts}
        self.assertIn(("tokyo", "located in", "japan"), triples)
        self.assertIn(("tokyo", "is a", "capital city"), triples)
        self.assertIn(("honnesh", "lives in", "bangalore"), triples)
        self.assertIn(("honnesh", "works at", "kpmg"), triples)
        self.assertNotIn(("tokyo", "works at", "kpmg"), triples)
        self.assertNotIn(("tokyo", "lives in", "zurich"), triples)
        self.assertEqual(diag["unresolved_pronoun_skipped"], 1)

    # ------------------------------------------------------------------
    # LIM-008: DOCX Paragraph/Table Reading Order & Merge Dedup
    # ------------------------------------------------------------------
    def test_lim008_docx_interleaved_table_and_merged_cells(self):
        docx_path = os.path.join(self.tmp_dir, "ordered.docx")
        doc = Document()
        doc.add_paragraph("First paragraph before table.")
        tbl = doc.add_table(rows=3, cols=3)
        tbl.cell(0, 0).text = "Entity"
        tbl.cell(0, 1).text = "Relation"
        tbl.cell(0, 2).text = "Target"
        tbl.cell(1, 0).text = "CERN Lab"
        tbl.cell(1, 1).text = "located in"
        tbl.cell(1, 2).text = "Zurich"
        # Horizontally merge columns 0..1 on row 2
        merged = tbl.cell(2, 0).merge(tbl.cell(2, 1))
        merged.text = "Merged Header"
        tbl.cell(2, 2).text = "Value"
        doc.add_paragraph("Second paragraph after table.")
        doc.save(docx_path)

        content = DOCXExtractor().extract(docx_path)
        lines = [ln.strip() for ln in content.raw_text.splitlines() if ln.strip()]
        self.assertLess(lines.index("First paragraph before table."), lines.index("CERN Lab | located in | Zurich"))
        self.assertLess(lines.index("CERN Lab | located in | Zurich"), lines.index("Second paragraph after table."))
        self.assertIn("Merged Header | Value", lines)

        facts = self.extractor.extract_facts(content.raw_text, document_id=5)
        self.assertIn(("cern lab", "located in", "zurich"), {(f.subject.lower(), f.predicate.lower(), f.object.lower()) for f in facts})

    # ------------------------------------------------------------------
    # LIM-009: Multi-Hop Backward Chaining + Specificity
    # ------------------------------------------------------------------
    def test_lim009_multihop_backward_chaining(self):
        facts = [
            ReasoningFact(fact_id=1, subject="CapCity", predicate="capital of", object="StateY", source_sentence="CapCity is the capital of StateY."),
            ReasoningFact(fact_id=2, subject="StateY", predicate="is a state in", object="CountryZ", source_sentence="StateY is a state in CountryZ."),
            ReasoningFact(fact_id=3, subject="CountryZ", predicate="located in", object="ContinentW", source_sentence="CountryZ is located in ContinentW."),
        ]
        wm = WorkingMemory()
        for f in facts:
            wm.add_fact(f)
        res = BackwardChainer().prove(("CapCity", "located in", "ContinentW"), wm)
        self.assertTrue(res.is_proven)
        self.assertGreaterEqual(len(res.supporting_fact_ids), 3)

    # ------------------------------------------------------------------
    # LIM-010 & LIM-015: Boolean Questions, Answer Templates & Conflict Format
    # ------------------------------------------------------------------
    def test_lim010_and_lim015_boolean_passive_and_templates(self):
        classifier = QuestionClassifier()
        parser = QuestionParser()
        for q, expected_pred in [
            ("Is Paris the capital of France?", "capital of"),
            ("Does Brazil produce coffee?", "produces"),
            ("Was Python developed by Guido van Rossum?", "developed by"),
            ("Did Guido van Rossum develop Python?", "developed by"),
            ("Does Honnesh work at KPMG?", "works at"),
            ("Is Valoria a district in Nordland?", "is a district in"),
        ]:
            q_type = classifier.classify(q)
            self.assertIsNotNone(q_type, f"Classifier returned None for {q}")
            sq = parser.parse(q)
            self.assertEqual(sq.predicate, expected_pred, f"Failed for {q}: got {sq.predicate}")

        self._upload_text("conflict_cap.txt", "Talon is the capital of Vortex. Boreas is the capital of Vortex.\n")
        ans = self.service.answer_question("What is the capital of Vortex?")
        self.assertEqual(ans["answer_status"], "answered")
        self.assertIn("Conflicting information", ans["answer_text"])
        self.assertIn("Talon", ans["answer_text"])
        self.assertIn("Boreas", ans["answer_text"])

    # ------------------------------------------------------------------
    # LIM-012, LIM-013, LIM-014: DB Metadata, Flask Pagination, Diagnostics & UI
    # ------------------------------------------------------------------
    def test_lim012_repository_select_preserves_canonical_metadata(self):
        self._upload_text("meta.txt", "Tokyo is the capital city of Japan.\n")
        all_facts = self.service.repo.get_all_facts()
        self.assertEqual(len(all_facts), 1)
        self.assertEqual(all_facts[0].canonical_predicate, "capital of")
        self.assertEqual(all_facts[0].fact_status, "asserted")
        self.assertIsNotNone(all_facts[0].subject_entity_id)

        conn = get_connection(self.db_path)
        try:
            mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
            self.assertEqual(mode.lower(), "wal")
        finally:
            conn.close()

    def test_lim013_lim014_flask_routes_pagination_diagnostics_and_ui_rule_count(self):
        app = create_app(TestingConfig)
        app.service = DocuMindService(db_path=self.db_path, upload_folder=self.upload_dir)
        client = app.test_client()

        expected_rule_count = len(get_all_rules())
        home_resp = client.get("/")
        self.assertEqual(home_resp.status_code, 200)
        html = home_resp.data.decode("utf-8")
        self.assertIn(f"{expected_rule_count} Rules Active", html)
        self.assertIn(f"R1 to R{expected_rule_count} Rules", html)

        # Verify pagination clamping on /api/facts and /api/history
        facts_resp = client.get("/api/facts?limit=99999&offset=-5")
        self.assertEqual(facts_resp.status_code, 200)
        self.assertLessEqual(facts_resp.get_json()["limit"], 500)
        self.assertEqual(facts_resp.get_json()["offset"], 0)

        hist_resp = client.get("/api/history?limit=-10&offset=-3")
        self.assertEqual(hist_resp.status_code, 200)

        # Verify 0-fact non-empty upload returns extraction warning + diagnostics
        up_resp = client.post(
            "/upload",
            data={"file": (io.BytesIO(b"The sky looks dramatic before twilight."), "unsupported_prose.txt")},
            content_type="multipart/form-data",
        )
        self.assertEqual(up_resp.status_code, 200)
        payload = up_resp.get_json()
        self.assertEqual(payload["facts_extracted"], 0)
        self.assertIn("warning", payload)
        self.assertIn("extraction_diagnostics", payload)
        self.assertGreaterEqual(payload["extraction_diagnostics"]["skipped_sentences"], 1)

        # Verify static main.js has escapeHtml on reasoning & cases and no inline onclick history injection
        with open("static/js/main.js", "r", encoding="utf-8") as jsf:
            js_src = jsf.read()
        self.assertNotIn("onclick=\"loadQuestionHistory('${", js_src)
        self.assertIn("escapeHtml(qInfo.subject || '?')", js_src)
        self.assertIn("escapeHtml(catDisplay)", js_src)

    # ------------------------------------------------------------------
    # Targeted Remediation Regressions (Introductory, Copular, Comparative, Connect, Backup/Restart)
    # ------------------------------------------------------------------
    def test_targeted_introductory_phrases_and_attribution_guard(self):
        text = (
            "Under the revised treaty, Bern is the capital of Switzerland. "
            "Across the valley, SolarMill produces turbines. "
            "According to a rejected hypothesis, MoonPool produces helium."
        )
        facts = self.extractor.extract_facts(text, document_id=6)
        triples = {(f.subject.lower(), f.predicate.lower(), f.object.lower()) for f in facts}
        self.assertIn(("bern", "capital of", "switzerland"), triples)
        self.assertIn(("solarmill", "produces", "turbines"), triples)
        self.assertNotIn(("moonpool", "produces", "helium"), triples)

    def test_targeted_copular_definition_connectivity_and_comparative_qa(self):
        self._upload_text(
            "tech_prose.txt",
            "An integer is whole number. "
            "The residual blocks also connect the input layer and output layer through skip links. "
            "Sparse models are faster to evaluate. "
            "The weather in Boston is very sunny today."
        )
        facts = self.service.repo.get_all_facts()
        triples = {(f.subject.lower(), f.predicate.lower(), f.object.lower()) for f in facts}
        self.assertIn(("integer", "is", "whole number"), triples)
        self.assertIn(("residual blocks", "connect", "input layer and output layer through skip links"), triples)
        self.assertIn(("sparse models", "are", "faster to evaluate"), triples)
        self.assertFalse(any("boston" in s or "sunny" in o for s, _, o in triples))

        a_def = self.service.answer_question("What is an integer?")
        self.assertEqual(a_def["answer_status"], "answered")
        self.assertIn("whole number", a_def["answer_text"])

        a_conn = self.service.answer_question("What do the residual blocks connect?")
        self.assertEqual(a_conn["answer_status"], "answered")
        self.assertIn("input layer", a_conn["answer_text"])
        self.assertIn("output layer", a_conn["answer_text"])

        a_comp = self.service.answer_question("What is faster to evaluate?")
        self.assertEqual(a_comp["answer_status"], "answered")
        self.assertIn("Sparse models", a_comp["answer_text"])

    def test_targeted_backup_restore_consistency_and_restart_persistence(self):
        from scripts.backup_restore import backup_workspace, verify_bundle, restore_workspace
        data_dir = os.path.join(self.tmp_dir, "data_root")
        db_p = os.path.join(data_dir, "database", "documind.db")
        up_p = os.path.join(data_dir, "uploads")
        os.makedirs(os.path.dirname(db_p), exist_ok=True)
        os.makedirs(up_p, exist_ok=True)
        init_db(db_p)

        svc1 = DocuMindService(db_path=db_p, upload_folder=up_p)
        fs = FileStorage(stream=io.BytesIO(b"Bern is the capital of Switzerland.\n"), filename="swiss.txt")
        svc1.process_uploaded_file(fs)
        svc1.answer_question("What is the capital of Switzerland?")

        # Restart simulation: fresh service pointing at same persistent paths
        svc2 = DocuMindService(db_path=db_p, upload_folder=up_p)
        ans = svc2.answer_question("What is the capital of Switzerland?")
        self.assertEqual(ans["answer_status"], "answered")
        self.assertIn("Bern", ans["answer_text"])

        from pathlib import Path
        bak_dir = os.path.join(self.tmp_dir, "backup_snap")
        bak_res = backup_workspace(Path(data_dir), Path(bak_dir))
        self.assertTrue(bak_res["integrity_ok"])
        self.assertTrue(bak_res["uploads_consistent"])
        self.assertEqual(bak_res["documents_count"], 1)
        self.assertEqual(bak_res["facts_count"], 1)

        restore_dir = os.path.join(self.tmp_dir, "restored_root")
        rest_res = restore_workspace(Path(bak_dir), Path(restore_dir))
        self.assertTrue(rest_res["integrity_ok"])
        self.assertTrue(rest_res["uploads_consistent"])

        svc3 = DocuMindService(
            db_path=os.path.join(restore_dir, "database", "documind.db"),
            upload_folder=os.path.join(restore_dir, "uploads"),
        )
        ans3 = svc3.answer_question("What is the capital of Switzerland?")
        self.assertEqual(ans3["answer_status"], "answered")
        self.assertIn("Bern", ans3["answer_text"])
        ver = verify_bundle(Path(restore_dir))
        self.assertEqual(ver["missing_upload_filenames"], [])


if __name__ == "__main__":
    unittest.main()
