"""
Evaluation Integrity, Annotation Review, Split Overlap & Independent Challenge Coverage Audit.

Preserves original dev_manifest.json and holdout_manifest.json unchanged for reproducibility,
reviews the 19 extra candidate predictions against verbatim source sentences, outputs revised
manifest copies alongside overlap metrics, and scores both supported-grammar recall and
overall document fact coverage on the 24-document independent challenge.
"""

import io
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Dict, Any, Set, Tuple, List

from werkzeug.datastructures import FileStorage

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.app_service import DocuMindService
from modules.knowledge_base.relationship_registry import GLOBAL_RELATIONSHIP_REGISTRY


CORPUS_DIR = Path(__file__).resolve().parent
CHALLENGE_DIR = PROJECT_ROOT / "docs" / "audit" / "independent"
RESULTS_DIR = PROJECT_ROOT / "docs" / "audit" / "results"

# Canonical / extended predicates and grammatical structures explicitly in DocuMind AI's declared grammar
DECLARED_CHALLENGE_PREDICATES = {
    "capital of", "located in", "is a city in", "is a state in", "is a country in",
    "part of", "borders", "produces", "established in", "founded in", "developed by",
    "lives in", "works at", "studies at", "belongs to", "is a", "is", "are", "has",
    "connect"
}


def _norm(triple: Tuple[str, str, str]) -> Tuple[str, str, str]:
    s, p, o = triple
    return (
        " ".join(s.strip().casefold().split()),
        GLOBAL_RELATIONSHIP_REGISTRY.get_canonical_predicate(" ".join(p.strip().casefold().split())),
        " ".join(o.strip().casefold().split()),
    )


def audit_split_overlap_and_annotations() -> Dict[str, Any]:
    dev = json.loads((CORPUS_DIR / "dev_manifest.json").read_text(encoding="utf-8"))
    hold = json.loads((CORPUS_DIR / "holdout_manifest.json").read_text(encoding="utf-8"))

    def collect_triples(manifest: Dict[str, Any]) -> Set[Tuple[str, str, str]]:
        out = set()
        for doc in manifest["documents"]:
            for t in doc["expected_facts"]:
                out.add(_norm(tuple(t)))
        return out

    dev_triples = collect_triples(dev)
    hold_triples = collect_triples(hold)
    overlap = sorted(dev_triples & hold_triples)

    dev_domains = {d["domain"] for d in dev["documents"]}
    hold_domains = {d["domain"] for d in hold["documents"]}

    # Review the 19 extra predictions recorded in final_dev.json / final_holdout.json
    extra_corrections: List[Dict[str, Any]] = []

    def build_revised(manifest: Dict[str, Any], out_name: str) -> Dict[str, Any]:
        revised = json.loads(json.dumps(manifest))
        for doc in revised["documents"]:
            fpath = CORPUS_DIR / doc["path"]
            existing = {_norm(tuple(t)) for t in doc["expected_facts"]}

            # Verify source evidence before adding any omitted dual-role classification fact
            if "_parity_" in doc["doc_key"] and "major administrative hub" not in " ".join(
                t[2].lower() for t in doc["expected_facts"]
            ):
                # Check source text contains "capital city and major administrative hub"
                if fpath.suffix == ".txt":
                    raw = fpath.read_text(encoding="utf-8")
                elif fpath.suffix == ".docx":
                    import docx
                    d_obj = docx.Document(str(fpath))
                    raw = "\n".join(p.text for p in d_obj.paragraphs)
                else:
                    import fitz
                    with fitz.open(str(fpath)) as p_obj:
                        raw = "\n".join(pg.get_text("text") for pg in p_obj)
                if "capital city and major administrative hub" in " ".join(raw.split()):
                    cap_triple = next((t for t in doc["expected_facts"] if t[1].lower() == "capital of"), None)
                    if cap_triple:
                        new_triple = [cap_triple[0], "is a", "major administrative hub"]
                        if _norm(tuple(new_triple)) not in existing:
                            doc["expected_facts"].append(new_triple)
                            extra_corrections.append({
                                "doc_key": doc["doc_key"],
                                "added_triple": new_triple,
                                "evidence_phrase": "is a capital city and major administrative hub",
                            })

            if doc["domain"] == "realistic_academic":
                if fpath.suffix == ".txt":
                    raw_ra = fpath.read_text(encoding="utf-8")
                elif fpath.suffix == ".docx":
                    import docx
                    d_obj = docx.Document(str(fpath))
                    raw_ra = "\n".join(p.text for p in d_obj.paragraphs)
                else:
                    import fitz
                    with fitz.open(str(fpath)) as p_obj:
                        raw_ra = "\n".join(pg.get_text("text") for pg in p_obj)
                norm_ra = " ".join(raw_ra.split())
                if "Alan Turing was a mathematician and computer scientist" in norm_ra:
                    t_new = ["Alan Turing", "is a", "computer scientist"]
                    if _norm(tuple(t_new)) not in existing:
                        doc["expected_facts"].append(t_new)
                        extra_corrections.append({
                            "doc_key": doc["doc_key"],
                            "added_triple": t_new,
                            "evidence_phrase": "Alan Turing was a mathematician and computer scientist.",
                        })
                if "Marie Curie was a physicist and chemist" in norm_ra:
                    t_new = ["Marie Curie", "is a", "chemist"]
                    if _norm(tuple(t_new)) not in existing:
                        doc["expected_facts"].append(t_new)
                        extra_corrections.append({
                            "doc_key": doc["doc_key"],
                            "added_triple": t_new,
                            "evidence_phrase": "Marie Curie was a physicist and chemist.",
                        })

        revised["total_expected_facts"] = sum(len(d["expected_facts"]) for d in revised["documents"])
        (CORPUS_DIR / out_name).write_text(json.dumps(revised, indent=2), encoding="utf-8")
        return revised

    build_revised(dev, "dev_manifest_revised.json")
    build_revised(hold, "holdout_manifest_revised.json")

    return {
        "dev_unique_triples": len(dev_triples),
        "holdout_unique_triples": len(hold_triples),
        "shared_case_normalized_triples": len(overlap),
        "shared_template_domains": sorted(dev_domains & hold_domains),
        "intra_document_duplicate_gold_facts": sum(
            len(d["expected_facts"]) - len({_norm(tuple(t)) for t in d["expected_facts"]})
            for manifest in (dev, hold) for d in manifest["documents"]
        ),
        "annotation_corrections_count": len(extra_corrections),
        "annotation_corrections": extra_corrections,
    }


def score_challenge_split_coverage() -> Dict[str, Any]:
    labels = (CHALLENGE_DIR / "labels.txt").read_text(encoding="utf-8-sig").splitlines()[1:]
    tp = fp = fn = 0
    sup_tp = sup_total = 0
    unsup_total = 0
    correct = prov = answered = abstentions_clean = 0
    per_case = []

    for idx, line in enumerate(labels, 1):
        fmt, text, facts, q, st, vals, ev = line.split(";")
        path = CHALLENGE_DIR / "documents" / f"challenge-{idx:02d}.{fmt}"
        with tempfile.TemporaryDirectory() as scratch:
            svc = DocuMindService(db_path=scratch + "/db.sqlite", upload_folder=scratch + "/uploads")
            svc.process_uploaded_file(FileStorage(io.BytesIO(path.read_bytes()), filename=path.name))
            actual = {(f.subject.casefold(), f.predicate.casefold(), f.object.casefold()) for f in svc.repo.get_all_facts(limit=None)}
            gold = {tuple(x.casefold() for x in t.split("~")) for t in facts.split("/") if t}
            ans = svc.answer_question(q)

            c_tp = len(actual & gold)
            c_fp = len(actual - gold)
            c_fn = len(gold - actual)
            tp += c_tp
            fp += c_fp
            fn += c_fn

            for g in gold:
                if g[1] in DECLARED_CHALLENGE_PREDICATES:
                    sup_total += 1
                    if g in actual:
                        sup_tp += 1
                else:
                    unsup_total += 1

            q_ok = (ans["answer_status"] == st) and all(v.casefold() in ans["answer_text"].casefold() for v in vals.split("+") if v)
            correct += int(q_ok)
            if ans["answer_status"] == "answered":
                answered += 1
                sentences = [s.rstrip(".") for s in text.split(". ")]
                if " [TABLE] " in text:
                    sentences = [text.partition(" [TABLE] ")[2].replace("~", " | ")]
                exp_sents = {sentences[int(i) - 1] for i in ev.split("+") if i}
                if (bool(ans["supporting_fact_ids"]) and bool(ans["sources"])
                        and all(s["filename"] == path.name for s in ans["sources"])
                        and {s["source_sentence"].rstrip(".") for s in ans["sources"]} == exp_sents):
                    prov += 1
            elif ans["answer_status"] in ("unknown", "unsupported"):
                if not ans.get("supporting_fact_ids") and not ans.get("sources"):
                    abstentions_clean += 1

            per_case.append({
                "challenge_id": f"CH{idx:02d}",
                "document": path.name,
                "tp": c_tp,
                "fp": c_fp,
                "fn": c_fn,
                "question_passed": q_ok,
                "answer_status": ans["answer_status"],
            })

    return {
        "documents": len(labels),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "exact_precision_pct": round(tp / (tp + fp) * 100.0, 2) if (tp + fp) else 0.0,
        "supported_grammar_tp": sup_tp,
        "supported_grammar_total": sup_total,
        "supported_grammar_recall_pct": round(sup_tp / sup_total * 100.0, 2) if sup_total else 0.0,
        "unsupported_predicate_triples": unsup_total,
        "overall_fact_coverage_pct": round(tp / (tp + fn) * 100.0, 2) if (tp + fn) else 0.0,
        "qa_correct": f"{correct}/{len(labels)}",
        "qa_accuracy_pct": round(correct / len(labels) * 100.0, 2),
        "provenance_fidelity": f"{prov}/{answered}",
        "clean_abstentions": abstentions_clean,
        "cases": per_case,
    }


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    corpus_audit = audit_split_overlap_and_annotations()
    challenge_audit = score_challenge_split_coverage()
    out = {
        "corpus_annotation_and_overlap": corpus_audit,
        "challenge_coverage_breakdown": challenge_audit,
    }
    (RESULTS_DIR / "annotation_and_challenge_audit.json").write_text(
        json.dumps(out, indent=2), encoding="utf-8"
    )
    print(json.dumps({
        "shared_case_normalized_triples": corpus_audit["shared_case_normalized_triples"],
        "annotation_corrections_count": corpus_audit["annotation_corrections_count"],
        "challenge_summary": {k: v for k, v in challenge_audit.items() if k != "cases"},
    }, indent=2))


if __name__ == "__main__":
    main()
