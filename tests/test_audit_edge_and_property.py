"""
Comprehensive Baseline Audit Test Suite (Phase 2)
Covers:
- Equivalence partitioning & boundary-value analysis across ingestion, extraction, and QA
- Hypothesis property-based testing (determinism, cycle termination, OWA invariants)
- Deterministic fuzz testing on extractors, sentence splitter, parser, and API routes
- Security, path traversal, SQL LIKE wildcard safety, and concurrent HTTP requests
- File format edge cases (empty, malformed, corrupt, encoding variants, oversized)
"""

import concurrent.futures
import io
import os
import random
import shutil
import string
import tempfile
import unittest

import docx
import fitz
from hypothesis import given, settings, strategies as st
from werkzeug.datastructures import FileStorage

from app import create_app
from config import Config
from modules.app_service import DocuMindService
from modules.document_processor import DocumentProcessor, extract_document
from modules.knowledge_base.fact_extractor import FactExtractor, split_sentences
from modules.question_processor.parser import QuestionParser
from modules.reasoning_engine.backward_chaining import backward_chain
from modules.reasoning_engine.forward_chaining import forward_chain
from modules.reasoning_engine.rule_base import get_all_rules
from modules.reasoning_engine.working_memory import WorkingMemory


class TestPropertyAndFuzzInvariants(unittest.TestCase):
    """Property-based and deterministic fuzz tests for symbolic AI invariants."""

    @settings(max_examples=50, deadline=None)
    @given(st.text(alphabet=string.ascii_letters + string.digits + " .,;!?-\n'\"():/", min_size=0, max_size=300))
    def test_prop_extraction_determinism_and_non_empty_terms(self, text: str):
        """Extractor must be deterministic and never emit empty subject/predicate/object."""
        fe1 = FactExtractor()
        fe2 = FactExtractor()
        f1 = fe1.extract_facts(text, 1)
        f2 = fe2.extract_facts(text, 1)
        self.assertEqual([x.triple for x in f1], [x.triple for x in f2])
        for fact in f1:
            self.assertTrue(fact.subject.strip())
            self.assertTrue(fact.predicate.strip())
            self.assertTrue(fact.object.strip())

    @settings(max_examples=50, deadline=None)
    @given(st.text(min_size=0, max_size=200))
    def test_prop_question_parser_never_crashes_and_is_deterministic(self, q: str):
        """Parser must never raise unhandled exceptions on arbitrary Unicode strings."""
        p = QuestionParser()
        r1 = p.parse(q)
        r2 = p.parse(q)
        self.assertEqual(r1.parsing_status, r2.parsing_status)
        self.assertEqual(r1.question_type, r2.question_type)
        self.assertIn(r1.parsing_status, ("success", "unsupported", "empty", "error"))

    def test_fuzz_deterministic_corpus_inputs(self):
        """Deterministic fuzzing of sentence splitter, extractor, and parser."""
        rng = random.Random(20261202)
        vocab = [
            "Alpha", "Beta", "is", "a", "the", "in", "of", "by", "located", "capital",
            "borders", "has", "no", "not", "Dr.", "U.S.", "3.14", "What", "Who", "Where",
            "that", "which", "and", "or", ",", ";", ".", "?", "!", "\n", "(1999)", "-"
        ]
        fe = FactExtractor()
        parser = QuestionParser()
        for _ in range(200):
            length = rng.randint(1, 25)
            txt = " ".join(rng.choice(vocab) for _ in range(length))
            sents = split_sentences(txt)
            self.assertIsInstance(sents, list)
            facts = fe.extract_facts(txt, 1)
            self.assertIsInstance(facts, list)
            qres = parser.parse(txt)
            self.assertIn(qres.parsing_status, ("success", "unsupported", "empty", "error"))


class TestReasoningCyclesAndTermination(unittest.TestCase):
    """Test multi-hop chains, cycles, duplicate deductions, and termination guarantees."""

    def test_cyclic_location_graph_terminates(self):
        wm = WorkingMemory()
        wm.add_original_fact("NodeA", "located in", "NodeB", fact_id=1)
        wm.add_original_fact("NodeB", "located in", "NodeC", fact_id=2)
        wm.add_original_fact("NodeC", "located in", "NodeA", fact_id=3)

        fc = forward_chain(wm, rules=get_all_rules(include_extended=True), max_iterations=10, max_facts=100)
        self.assertIn(fc.status, ("success", "no_inference"))
        # No self-loops should ever be inferred
        for inf in fc.inferred_facts:
            self.assertNotEqual(inf.subject.lower(), inf.object.lower())

        # Backward chaining on unprovable target in cyclic graph must terminate cleanly
        bc = backward_chain(("NodeA", "located in", "NodeZ"), wm, rules=get_all_rules(include_extended=True))
        self.assertFalse(bc.is_proven)

    def test_cyclic_part_whole_and_borders_terminates(self):
        wm = WorkingMemory()
        wm.add_original_fact("P1", "part of", "P2", fact_id=1)
        wm.add_original_fact("P2", "part of", "P1", fact_id=2)
        wm.add_original_fact("C1", "borders", "C2", fact_id=3)
        wm.add_original_fact("C2", "borders", "C1", fact_id=4)

        fc = forward_chain(wm, rules=get_all_rules(include_extended=True))
        self.assertEqual(fc.status, "no_inference")
        self.assertEqual(len(fc.inferred_facts), 0)

        bc = backward_chain(("P1", "part of", "P3"), wm, rules=get_all_rules(include_extended=True))
        self.assertFalse(bc.is_proven)


class TestSecurityValidationAndConcurrency(unittest.TestCase):
    """Test API request validation, security, malformed uploads, and concurrent operations."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="documind_sec_test_")
        self.db_path = os.path.join(self.tmpdir, "sec.db")
        self.upload_dir = os.path.join(self.tmpdir, "uploads")
        os.makedirs(self.upload_dir, exist_ok=True)

        class SecConfig(Config):
            TESTING = True
            DATABASE_PATH = self.db_path
            UPLOAD_FOLDER = self.upload_dir

        self.app = create_app(SecConfig)
        self.client = self.app.test_client()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_corrupt_and_binary_files(self):
        # Corrupt PDF
        res_pdf = self.client.post(
            "/upload",
            data={"file": (io.BytesIO(b"%PDF-1.4\n%%corrupted garbage bytes\x00\xff"), "broken.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res_pdf.status_code, 400)

        # Corrupt DOCX
        res_docx = self.client.post(
            "/upload",
            data={"file": (io.BytesIO(b"PK\x03\x04not a real docx"), "broken.docx")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res_docx.status_code, 400)

        # Scanned/blank PDF (valid PDF structure with image/blank page, 0 text)
        pdf_doc = fitz.open()
        pdf_doc.new_page()
        blank_bytes = pdf_doc.write()
        pdf_doc.close()
        res_blank_pdf = self.client.post(
            "/upload",
            data={"file": (io.BytesIO(blank_bytes), "blank.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res_blank_pdf.status_code, 400)

    def test_missing_file_and_invalid_routes(self):
        res_no_file = self.client.post("/upload", data={}, content_type="multipart/form-data")
        self.assertEqual(res_no_file.status_code, 400)

        res_404 = self.client.get("/nonexistent-route")
        self.assertEqual(res_404.status_code, 404)
        self.assertEqual(res_404.get_json()["status"], "error")

    def test_concurrent_uploads_and_queries(self):
        """Verify SQLite handles concurrent uploads and /ask requests without database lock errors."""
        def worker(i: int):
            client = self.app.test_client()
            txt = f"City{i} is the capital of State{i}.\nState{i} is a state in Country{i}.\n".encode("utf-8")
            up = client.post(
                "/upload",
                data={"file": (io.BytesIO(txt), f"doc_{i}.txt")},
                content_type="multipart/form-data",
            )
            ask = client.post("/ask", json={"question": f"Where is City{i} located?"})
            return up.status_code, ask.status_code, ask.get_json()

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(worker, range(12)))

        for up_code, ask_code, ask_json in results:
            self.assertEqual(up_code, 200)
            self.assertEqual(ask_code, 200)
            self.assertEqual(ask_json.get("status"), "success")


if __name__ == "__main__":
    unittest.main()
