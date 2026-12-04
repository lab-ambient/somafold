"""SQLite implementation of the repository port; one transaction per operation."""

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path


class SQLiteTransaction:
    def __init__(self, connection, subject):
        self.connection, self.subject = connection, subject

    def get(self, collection, key):
        row = self.connection.execute(
            "SELECT payload FROM records WHERE subject=? AND collection=? AND id=?",
            (self.subject, collection, key),
        ).fetchone()
        return json.loads(row[0]) if row else None

    def list(self, collection):
        return [
            json.loads(row[0])
            for row in self.connection.execute(
                "SELECT payload FROM records WHERE subject=? AND collection=? ORDER BY id",
                (self.subject, collection),
            )
        ]

    def put(self, collection, key, value):
        self.connection.execute(
            "INSERT INTO records VALUES (?,?,?,?) ON CONFLICT(subject,collection,id) "
            "DO UPDATE SET payload=excluded.payload",
            (self.subject, collection, key, json.dumps(value, ensure_ascii=False, allow_nan=False)),
        )

    def delete(self, collection, key):
        self.connection.execute(
            "DELETE FROM records WHERE subject=? AND collection=? AND id=?", (self.subject, collection, key)
        )

    def clear(self, collection):
        self.connection.execute(
            "DELETE FROM records WHERE subject=? AND collection=?", (self.subject, collection)
        )


class SQLiteRepository:
    def __init__(self, path):
        self.path = str(Path(path).resolve())
        Path(self.path).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self.connect() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
            version = connection.execute("SELECT version FROM schema_version").fetchone()
            if version and version[0] != 1:
                raise RuntimeError("Unsupported database schema; explicit migration required")
            if not version:
                connection.execute("INSERT INTO schema_version VALUES (1)")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS records (subject TEXT NOT NULL, "
                "collection TEXT NOT NULL, id TEXT NOT NULL, payload TEXT NOT NULL, "
                "PRIMARY KEY(subject,collection,id))"
            )
        os.chmod(self.path, 0o600)

    def connect(self):
        connection = sqlite3.connect(self.path, timeout=30)
        connection.execute("PRAGMA secure_delete=ON")
        return connection

    @contextmanager
    def transaction(self, subject):
        connection = self.connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            yield SQLiteTransaction(connection, subject)
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    def subjects(self):
        with self.connect() as connection:
            return [r[0] for r in connection.execute("SELECT DISTINCT subject FROM records")]

    def backup(self, destination):
        with self.connect() as source, sqlite3.connect(destination) as target:
            source.backup(target)
