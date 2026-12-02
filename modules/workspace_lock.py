"""Serialize filesystem mutations with backup across local SQLite service processes."""
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path


@contextmanager
def workspace_files(uploads):
    directory = Path(uploads).absolute()
    lock = directory.with_name("." + directory.name + ".lock.sqlite")
    with closing(sqlite3.connect(str(lock), timeout=30)) as connection:
        connection.execute("BEGIN IMMEDIATE")
        yield
