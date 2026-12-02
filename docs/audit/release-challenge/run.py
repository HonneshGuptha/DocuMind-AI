"""Render distinct prelabelled documents in a scratch directory and score raw service output."""
import argparse
import io
import json
import runpy
import tempfile
from pathlib import Path

from werkzeug.datastructures import FileStorage

ROOT = Path(__file__).resolve().parent
prior = runpy.run_path(str(ROOT.parent / "independent" / "run.py"))
render = prior["render"]
Service = prior["DocuMindService"]


def triples(raw):
    return [s.split("~") for s in raw.split("/") if s]


def norm(triple):
    return tuple(s.casefold() for s in triple)


def evaluate(label_path):
    rows = []
    for i, line in enumerate(label_path.read_text(encoding="utf-8-sig").splitlines()[1:], 1):
        fmt, source, text, supported, other, q, eligible, status, value, evidence = line.split("|")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / f"study-{i:02}.{fmt}"
            render(path, text)
            svc = Service(db_path=temp + "/study.db", upload_folder=temp + "/uploads")
            up = svc.process_uploaded_file(FileStorage(io.BytesIO(path.read_bytes()), filename=path.name))
            assert up["status"] == "success", up
            stored = svc.repo.get_all_facts(limit=None)
            ans = svc.answer_question(q)
            facts = [list(f.triple) for f in stored]
            actual = set(map(norm, facts))
            supported_set = set(map(norm, triples(supported)))
            gold = supported_set | set(map(norm, triples(other)))
            sentences = text.replace(" [TABLE] ", ". ").replace("~", " | ").rstrip(".").split(". ")
            if "[TABLE]" in text:
                sentences = sentences[1:]
            premises = {sentences[int(n)-1] for n in evidence.split("+") if n}
            sources = ans["sources"]
            source_by_id = {f.fact_id: f.source_sentence for f in stored}
            cited = {s["source_sentence"].rstrip(".") for s in sources}
            grounded = cited == premises and all(s["filename"] == path.name and
                       source_by_id.get(s["fact_id"]) == s["source_sentence"] for s in sources)
            grounded &= set(ans["supporting_fact_ids"]) == {s["fact_id"] for s in sources}
            qa = ans["answer_status"] == status and all(v.casefold() in ans["answer_text"].casefold() for v in value.split("+"))
            rows.append(dict(id=i, fmt=fmt, eligible=int(eligible), tp=len(actual & gold), predicted=len(actual),
                             gold=len(gold), supported=len(supported_set), recovered=len(actual & supported_set),
                             extra=sorted(actual-gold), missing=sorted(gold-actual), qa=qa, grounded=grounded,
                             facts=facts, answer=ans["answer_text"], status=ans["answer_status"],
                             rules=ans["applied_rule_ids"], sources=sources))
    return rows


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("labels", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    rows = evaluate(args.labels)
    args.output.write_text(json.dumps(rows, indent=2), encoding="utf8")
    for r in rows:
        if r["extra"] or not r["qa"] or r["missing"]:
            print(r["id"], r["extra"], r["missing"], r["status"], r["answer"])
    print({k: sum(r[k] for r in rows) for k in ("tp","predicted","gold","recovered","supported","eligible")})
    print("supported QA",sum(r["eligible"]*r["qa"] for r in rows))
