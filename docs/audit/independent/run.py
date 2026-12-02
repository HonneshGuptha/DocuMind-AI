"""Render separately authored challenge documents and retain raw service responses."""
import io
import json
import sys
import tempfile
from pathlib import Path

import docx
import fitz
from werkzeug.datastructures import FileStorage

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[2]))
from modules.app_service import DocuMindService


def render(path, text):
    if path.suffix == ".txt":
        path.write_text(text, encoding="utf8")
    elif path.suffix == ".docx":
        document = docx.Document()
        paragraph, _, cells = text.partition(" [TABLE] ")
        document.add_paragraph(paragraph)
        if cells:
            row = document.add_table(rows=1, cols=3).rows[0]
            for cell, value in zip(row.cells, cells.split("~")):
                cell.text = value
        document.save(path)
    else:
        with fitz.open() as document:
            page = document.new_page()
            assert page.insert_textbox((50, 50, 500, 750), text) >= 0
            document.save(path)


def run():
    results = []
    folder = ROOT / "documents"
    folder.mkdir(exist_ok=True)
    for index, line in enumerate((ROOT / "labels.txt").read_text(encoding="utf-8-sig").splitlines()[1:], 1):
        fmt, text, facts, question, status, values, evidence = line.split(";")
        path = folder / f"challenge-{index:02d}.{fmt}"
        render(path, text)
        with tempfile.TemporaryDirectory() as scratch:
            service = DocuMindService(db_path=scratch + "/db.sqlite", upload_folder=scratch + "/uploads")
            upload = service.process_uploaded_file(FileStorage(io.BytesIO(path.read_bytes()), filename=path.name))
            actual = [[f.subject, f.predicate, f.object] for f in service.repo.get_all_facts(limit=None)]
            answer = service.answer_question(question)
            results.append(dict(document=path.name, upload=upload.get("status"), expected=[t.split("~") for t in facts.split("/") if t],
                                actual=actual, question=question, status=status, values=values, evidence=evidence, response=answer))
    (ROOT / "observations.json").write_text(json.dumps(results, indent=2), encoding="utf8")


if __name__ == "__main__":
    run()
