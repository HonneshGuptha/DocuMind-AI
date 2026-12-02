"""Verified directory snapshots. Backup and restore publish only to a new sibling destination."""
import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from modules.workspace_lock import workspace_files

DB = Path("database/documind.db")


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def checked(path):
    for entry in (path, *path.parents):
        if entry.is_symlink() or (entry.exists() and getattr(entry.lstat(), "st_file_attributes", 0)
                                  & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError("Linked paths are not supported")
    return path


def inventory(root):
    files = {}
    for path in checked(root / "uploads").iterdir():
        if not checked(path).is_file():
            raise ValueError("Uploads must be regular files")
        files[path.name] = digest(path)
    return files


def inspect(root):
    path = checked(root / DB)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Database integrity check failed")
        docs = db.execute("SELECT filename FROM documents WHERE extraction_status='success'").fetchall()
        counts = {t + "_count": db.execute("SELECT COUNT(*) FROM " + t).fetchone()[0]
                  for t in ("documents", "facts", "query_history")}
    files = inventory(root)
    available = Counter(re.sub(r"^[0-9a-f]{8}_", "", n) for n in files)
    missing = Counter(n for n, in docs) - available
    if missing:
        raise ValueError("Missing upload files for database records")
    return dict(**counts, integrity_ok=True, integrity_check="ok", uploads_consistent=True,
                missing_upload_filenames=[], db_sha256=digest(path), uploads=files)


def verify_bundle(data_dir):
    root = checked(data_dir.absolute())
    report = inspect(root)
    manifest = checked(root / "backup_manifest.json")
    if manifest.exists() and json.loads(manifest.read_text(encoding="utf8")) != report:
        raise ValueError("Backup manifest mismatch")
    return report


def publish(source, dest, restore):
    source, dest = checked(source.absolute()).resolve(), checked(dest.absolute()).resolve()
    if source == dest or source in dest.parents or dest in source.parents or dest.exists():
        raise ValueError("Choose a new destination outside the source")
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        stage = Path(temp) / "workspace"
        (stage / "database").mkdir(parents=True)
        if restore:
            manifest = checked(source / "backup_manifest.json")
            expected = json.loads(manifest.read_text(encoding="utf8"))
            if set(p.name for p in checked(source / "database").iterdir()) != {DB.name}:
                raise ValueError("Unexpected database files in backup")
            shutil.copyfile(checked(source / DB), stage / DB)
            inventory(source)
            shutil.copytree(source / "uploads", stage / "uploads")
            report = inspect(stage)
            if report != expected:
                raise ValueError("Backup manifest mismatch")
        else:
            with workspace_files(source / "uploads"):
                inventory(source)
                shutil.copytree(source / "uploads", stage / "uploads")
                with closing(sqlite3.connect(checked(source / DB).as_uri() + "?mode=ro", uri=True)) as src:
                    with closing(sqlite3.connect(stage / DB)) as dst:
                        src.backup(dst)
                        dst.execute("PRAGMA journal_mode=DELETE")
            report = inspect(stage)
            (stage / "backup_manifest.json").write_text(json.dumps(report, indent=2), encoding="utf8")
        stage.rename(dest)
        return report


def backup_workspace(source_data_dir, backup_dir):
    return publish(source_data_dir, backup_dir, False)


def restore_workspace(backup_dir, target_data_dir):
    return publish(backup_dir, target_data_dir, True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="cmd", required=True)
    for cmd, source in (("backup", "--source"), ("restore", "--backup"), ("verify", "--target")):
        parser = commands.add_parser(cmd)
        parser.add_argument(source, dest="root", required=True, type=Path)
        if cmd != "verify":
            parser.add_argument("--dest", required=True, type=Path)
    args = cli.parse_args()
    result = verify_bundle(args.root) if args.cmd == "verify" else publish(args.root, args.dest, args.cmd == "restore")
    print(json.dumps(result, indent=2))
