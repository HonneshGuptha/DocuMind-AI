import io
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from werkzeug.datastructures import FileStorage

from modules.app_service import DocuMindService
from modules.knowledge_base.fact_extractor import FactExtractor
from scripts.backup_restore import backup_workspace, restore_workspace


def test_scoped_intro_and_evaluative_copula():
    extractor = FactExtractor()
    text = ("Without electric power, Swan Works produces heat. "
            "In a simulation, Marshland borders Riverton. A concert is deeply inspiring. "
            "Beside the river, Clover Mill produces cloth.")
    facts = extractor.extract_facts(text, 1)
    assert [f.triple for f in facts] == [("Clover Mill", "produces", "cloth")]
    assert facts[0].source_sentence == "Beside the river, Clover Mill produces cloth."


def test_connectivity_requires_an_asserted_subject():
    text = ("Travel can proceed because a leaflet lists links to harbours. "
            "The causeway links Gull Bay and Low Isle.")
    assert [f.triple for f in FactExtractor().extract_facts(text, 1)] == [
        ("causeway", "links", "Gull Bay and Low Isle")]


def test_backup_waits_for_upload_and_validates_before_publishing(tmp_path):
    root = tmp_path / "data"
    service = DocuMindService(str(root / "database/documind.db"), str(root / "uploads"))
    started, resume = threading.Event(), threading.Event()

    class PausedUpload(FileStorage):
        def save(self, dst, *args, **kwargs):
            super().save(dst, *args, **kwargs)
            started.set()
            assert resume.wait(10)

    file = PausedUpload(io.BytesIO(b"Ash Mill produces ink."), filename="ash.txt")
    bundle = tmp_path / "backup"
    with ThreadPoolExecutor(max_workers=2) as pool:
        upload = pool.submit(service.process_uploaded_file, file)
        assert started.wait(10)
        backup = pool.submit(backup_workspace, root, bundle)
        try:
            assert not backup.done()
        finally:
            resume.set()
        assert upload.result()["status"] == "success"
        assert backup.result()["documents_count"] == 1
    with pytest.raises(ValueError):
        restore_workspace(bundle, root)
    with pytest.raises(ValueError):
        backup_workspace(root, root / "nested")
    saved = next((bundle / "uploads").glob("*_ash.txt"))
    saved.write_bytes(b"Different contents")
    with pytest.raises(ValueError):
        restore_workspace(bundle, tmp_path / "restored")
    assert not (tmp_path / "restored").exists()
    saved.unlink()
    with pytest.raises(ValueError):
        restore_workspace(bundle, tmp_path / "restored")
