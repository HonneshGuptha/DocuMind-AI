"""
Automated End-to-End Document Corpus Benchmark Runner for DocuMind AI.

Exercises the complete pipeline from document upload (TXT, DOCX, PDF) through
text extraction, fact extraction, SQLite storage, question parsing, symbolic
reasoning, answer generation, and provenance tracking.

Outputs machine-readable JSON and CSV reports without mutating production data.
"""

import argparse
import csv
import io
import json
import os
import shutil
import sys
import tempfile
import time
import tracemalloc
from typing import Any, Dict, List, Set, Tuple
from werkzeug.datastructures import FileStorage

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from modules.app_service import DocuMindService
from modules.knowledge_base.relationship_registry import GLOBAL_RELATIONSHIP_REGISTRY


CORPUS_ROOT = os.path.dirname(os.path.abspath(__file__))

CLAUSE_LEAK_MARKERS = (" that ", " which ", " because ", " although ", " whereas ", " while ")


def _norm_triple(s: str, p: str, o: str, canonicalize_pred: bool = True) -> Tuple[str, str, str]:
    s_n = " ".join(str(s).strip().lower().split())
    p_raw = " ".join(str(p).strip().lower().split())
    p_n = GLOBAL_RELATIONSHIP_REGISTRY.get_canonical_predicate(p_raw) if canonicalize_pred else p_raw
    o_n = " ".join(str(o).strip().lower().split())
    return (s_n, p_n, o_n)


def evaluate_manifest(manifest_path: str, out_prefix: str, check_determinism: bool = False) -> Dict[str, Any]:
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    os.makedirs(os.path.dirname(os.path.abspath(out_prefix)), exist_ok=True)
    doc_records: List[Dict[str, Any]] = []
    qa_records: List[Dict[str, Any]] = []
    parity_groups: Dict[str, Dict[str, Set[Tuple[str, str, str]]]] = {}

    total_tp = 0
    total_fp = 0
    total_fn = 0
    total_oversized = 0
    total_question_subjects = 0
    total_duplicate_facts = 0

    total_qa = 0
    qa_correct = 0
    qa_parse_ok = 0
    qa_prov_ok = 0
    qa_prov_applicable = 0
    qa_inf_ok = 0
    qa_inf_total = 0

    tracemalloc.start()
    t_suite_start = time.perf_counter()

    for doc_entry in manifest["documents"]:
        tmpdir = tempfile.mkdtemp(prefix="documind_bench_")
        try:
            db_path = os.path.join(tmpdir, "bench.db")
            upload_dir = os.path.join(tmpdir, "uploads")
            os.makedirs(upload_dir, exist_ok=True)
            service = DocuMindService(db_path=db_path, upload_folder=upload_dir)

            doc_file_path = os.path.join(CORPUS_ROOT, doc_entry["path"])
            with open(doc_file_path, "rb") as fh:
                raw_bytes = fh.read()

            t0 = time.perf_counter()
            fs = FileStorage(stream=io.BytesIO(raw_bytes), filename=doc_entry["filename"])
            up_res = service.process_uploaded_file(fs, force=True)
            ingest_ms = round((time.perf_counter() - t0) * 1000.0, 2)

            stored_facts = service.repo.get_all_facts(limit=None)
            extracted_list = [(f.subject, f.predicate, f.object) for f in stored_facts]
            extracted_norm = [_norm_triple(s, p, o) for s, p, o in extracted_list]
            extracted_set = set(extracted_norm)
            expected_set = {_norm_triple(s, p, o) for s, p, o in doc_entry["expected_facts"]}

            # Duplicate count within extracted set
            dup_count = len(extracted_norm) - len(extracted_set)
            total_duplicate_facts += dup_count

            # Oversized objects & question-word subjects
            oversized = [
                (s, p, o) for s, p, o in extracted_list
                if len(o.split()) > 12 or any(m in f" {o.lower()} " for m in CLAUSE_LEAK_MARKERS)
            ]
            q_subjects = [
                (s, p, o) for s, p, o in extracted_list
                if s.strip().lower() in {"what", "who", "where", "when", "why", "how", "which", "whose", "whom"}
            ]
            total_oversized += len(oversized)
            total_question_subjects += len(q_subjects)

            tp_set = extracted_set & expected_set
            fp_set = extracted_set - expected_set
            fn_set = expected_set - extracted_set

            tp = len(tp_set)
            fp = len(fp_set)
            fn = len(fn_set)
            total_tp += tp
            total_fp += fp
            total_fn += fn

            prec = round(tp / (tp + fp), 4) if (tp + fp) > 0 else (1.0 if len(expected_set) == 0 else 0.0)
            rec = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 1.0
            f1 = round(2 * prec * rec / (prec + rec), 4) if (prec + rec) > 0 else 0.0

            # Track format parity groups
            if "_parity_" in doc_entry["doc_key"]:
                base_key = "_".join(doc_entry["doc_key"].split("_")[:-1])
                parity_groups.setdefault(base_key, {})[doc_entry["format"]] = extracted_set

            # QA evaluation on this document
            doc_qa_passed = 0
            doc_qa_latencies: List[float] = []
            for q_idx, qc in enumerate(doc_entry["qa_cases"]):
                total_qa += 1
                qt0 = time.perf_counter()
                ans = service.answer_question(qc["question"])
                q_ms = round((time.perf_counter() - qt0) * 1000.0, 2)
                doc_qa_latencies.append(q_ms)

                actual_status = ans.get("answer_status")
                actual_text = ans.get("answer_text") or ""
                actual_type = ans.get("answer_type")
                q_info = ans.get("query_info") or {}
                parse_ok = (q_info.get("parsing_status") == "success") if qc["expected_status"] != "unsupported" else (actual_status == "unsupported")
                if parse_ok:
                    qa_parse_ok += 1

                status_ok = (actual_status == qc["expected_status"])
                contains_ok = all(sub.lower() in actual_text.lower() for sub in qc.get("expected_contains", []))
                is_qa_pass = status_ok and contains_ok
                if is_qa_pass:
                    qa_correct += 1
                    doc_qa_passed += 1

                # Provenance check
                exp_text = ans.get("explanation") or ""
                if qc["expected_status"] == "answered":
                    qa_prov_applicable += 1
                    has_fact_ids = len(ans.get("supporting_fact_ids") or []) > 0
                    has_sources = len(ans.get("sources") or []) > 0
                    prov_ok = has_fact_ids and has_sources and all(
                        (s.get("filename") == doc_entry["filename"] and bool(s.get("source_sentence")))
                        for s in (ans.get("sources") or [])
                    )
                    if prov_ok:
                        qa_prov_ok += 1
                else:
                    # Unknown / unsupported must NOT fabricate Document # provenance
                    qa_prov_applicable += 1
                    prov_ok = ("Document #" not in exp_text)
                    if prov_ok:
                        qa_prov_ok += 1

                # Inference check
                if qc.get("expected_type") == "inferred":
                    qa_inf_total += 1
                    applied_rules = ans.get("applied_rule_ids") or []
                    exp_rules = qc.get("expected_rules") or []
                    rules_ok = (len(applied_rules) > 0) and (all(r in applied_rules for r in exp_rules) if exp_rules else True)
                    if is_qa_pass and actual_type == "inferred" and rules_ok:
                        qa_inf_ok += 1

                qa_records.append({
                    "doc_key": doc_entry["doc_key"],
                    "format": doc_entry["format"],
                    "question": qc["question"],
                    "category": qc["category"],
                    "expected_status": qc["expected_status"],
                    "actual_status": actual_status,
                    "expected_type": qc.get("expected_type"),
                    "actual_type": actual_type,
                    "actual_answer": actual_text,
                    "expected_contains": qc.get("expected_contains", []),
                    "applied_rule_ids": ans.get("applied_rule_ids", []),
                    "supporting_fact_ids": ans.get("supporting_fact_ids", []),
                    "prov_ok": prov_ok,
                    "passed": is_qa_pass,
                    "latency_ms": q_ms,
                })

            doc_records.append({
                "doc_key": doc_entry["doc_key"],
                "filename": doc_entry["filename"],
                "format": doc_entry["format"],
                "domain": doc_entry["domain"],
                "upload_status": up_res.get("status"),
                "expected_count": len(expected_set),
                "extracted_count": len(extracted_set),
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "precision": prec,
                "recall": rec,
                "f1": f1,
                "oversized_count": len(oversized),
                "question_subject_count": len(q_subjects),
                "duplicate_count": dup_count,
                "qa_total": len(doc_entry["qa_cases"]),
                "qa_passed": doc_qa_passed,
                "ingest_ms": ingest_ms,
                "avg_qa_ms": round(sum(doc_qa_latencies) / len(doc_qa_latencies), 2) if doc_qa_latencies else 0.0,
                "missing_facts": [list(x) for x in sorted(fn_set)],
                "spurious_facts": [list(x) for x in sorted(fp_set)],
            })
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    total_elapsed_ms = round((time.perf_counter() - t_suite_start) * 1000.0, 2)
    _, peak_mem_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    micro_prec = round(total_tp / (total_tp + total_fp), 4) if (total_tp + total_fp) > 0 else 0.0
    micro_rec = round(total_tp / (total_tp + total_fn), 4) if (total_tp + total_fn) > 0 else 0.0
    micro_f1 = round(2 * micro_prec * micro_rec / (micro_prec + micro_rec), 4) if (micro_prec + micro_rec) > 0 else 0.0

    # Format parity agreement
    parity_matches = 0
    for base_key, fmt_map in parity_groups.items():
        sets = list(fmt_map.values())
        if sets and all(s == sets[0] for s in sets):
            parity_matches += 1
    parity_rate = round(parity_matches / len(parity_groups), 4) if parity_groups else 1.0

    # Determinism check on first 10 docs if requested
    deterministic_ok = True
    if check_determinism and manifest["documents"]:
        from modules.knowledge_base.fact_extractor import FactExtractor
        from modules.document_processor import extract_document
        for d_entry in manifest["documents"][:10]:
            p = os.path.join(CORPUS_ROOT, d_entry["path"])
            c1 = extract_document(p)
            c2 = extract_document(p)
            fe1 = FactExtractor().extract_facts(c1.raw_text, 1)
            fe2 = FactExtractor().extract_facts(c2.raw_text, 1)
            t1 = [(f.subject, f.predicate, f.object) for f in fe1]
            t2 = [(f.subject, f.predicate, f.object) for f in fe2]
            if t1 != t2:
                deterministic_ok = False
                break

    summary = {
        "split": manifest["split"],
        "document_count": len(doc_records),
        "total_expected_facts": total_tp + total_fn,
        "total_extracted_facts": total_tp + total_fp,
        "true_positives": total_tp,
        "false_positives": total_fp,
        "false_negatives": total_fn,
        "extraction_precision": round(micro_prec * 100.0, 2),
        "extraction_recall": round(micro_rec * 100.0, 2),
        "extraction_f1": round(micro_f1 * 100.0, 2),
        "oversized_objects": total_oversized,
        "question_word_subjects": total_question_subjects,
        "duplicate_facts": total_duplicate_facts,
        "format_parity_groups": len(parity_groups),
        "format_parity_matches": parity_matches,
        "format_parity_rate": round(parity_rate * 100.0, 2),
        "total_qa_cases": total_qa,
        "qa_passed": qa_correct,
        "qa_accuracy": round((qa_correct / total_qa) * 100.0, 2) if total_qa else 0.0,
        "query_parse_accuracy": round((qa_parse_ok / total_qa) * 100.0, 2) if total_qa else 0.0,
        "provenance_accuracy": round((qa_prov_ok / qa_prov_applicable) * 100.0, 2) if qa_prov_applicable else 0.0,
        "inference_total": qa_inf_total,
        "inference_passed": qa_inf_ok,
        "inference_accuracy": round((qa_inf_ok / qa_inf_total) * 100.0, 2) if qa_inf_total else 0.0,
        "deterministic": deterministic_ok,
        "total_elapsed_ms": total_elapsed_ms,
        "peak_memory_mb": round(peak_mem_bytes / (1024 * 1024), 2),
    }

    report = {
        "summary": summary,
        "documents": doc_records,
        "qa_results": qa_records,
    }

    with open(f"{out_prefix}.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    with open(f"{out_prefix}.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "doc_key", "filename", "format", "domain", "upload_status",
                "expected_count", "extracted_count", "tp", "fp", "fn",
                "precision", "recall", "f1", "oversized_count",
                "question_subject_count", "duplicate_count",
                "qa_total", "qa_passed", "ingest_ms", "avg_qa_ms",
            ],
        )
        writer.writeheader()
        for rec in doc_records:
            writer.writerow({k: rec[k] for k in writer.fieldnames})

    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "holdout", "both"], default="both")
    parser.add_argument("--tag", default="baseline")
    parser.add_argument("--out-dir", default=os.path.join(PROJECT_ROOT, "docs", "audit", "results"))
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    if args.split in ("dev", "both"):
        dev_rep = evaluate_manifest(
            os.path.join(CORPUS_ROOT, "dev_manifest.json"),
            os.path.join(args.out_dir, f"{args.tag}_dev"),
            check_determinism=True,
        )
        print("DEV SUMMARY:", json.dumps(dev_rep["summary"], indent=2))

    if args.split in ("holdout", "both"):
        hold_rep = evaluate_manifest(
            os.path.join(CORPUS_ROOT, "holdout_manifest.json"),
            os.path.join(args.out_dir, f"{args.tag}_holdout"),
            check_determinism=True,
        )
        print("HOLDOUT SUMMARY:", json.dumps(hold_rep["summary"], indent=2))
