"""MR-02: the database implementation can be replaced, business unchanged.

* The behaviour tests (test_behaviour.py) already run unchanged on the
  legacy system AND on both new storage implementations.
* These tests check the properties that make the replacement safe:
  configuration-driven choice, transactions, integrity, persistence and
  data migration from the legacy database.
"""
import pytest

from drivers import LegacyDriver
from lms.database import open_database, seed_demo_data
from lms.models import Member
from lms.storage.json_backend import JsonDatabase
from lms.storage.sqlite_backend import SqliteDatabase
from tools.migrate_legacy_db import migrate

BACKENDS = ["sqlite", "json"]


def make(backend, tmp_path):
    return open_database({"backend": backend,
                          "sqlite_path": str(tmp_path / "t.db"),
                          "json_path": str(tmp_path / "t.json")})


def test_configuration_selects_the_implementation(tmp_path):
    assert isinstance(make("sqlite", tmp_path), SqliteDatabase)
    assert isinstance(make("json", tmp_path), JsonDatabase)


def test_unknown_backend_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        make("oracle", tmp_path)


@pytest.mark.parametrize("backend", BACKENDS)
def test_failed_transaction_saves_nothing(backend, tmp_path):
    db = make(backend, tmp_path)
    with pytest.raises(RuntimeError):
        with db.transaction():
            db.members.add(Member("S9", "Temp", "ACTIVE"))
            raise RuntimeError("crash in the middle of an operation")
    assert db.members.find("S9") is None


@pytest.mark.parametrize("backend", BACKENDS)
def test_data_survives_restart(backend, tmp_path):
    db = make(backend, tmp_path)
    seed_demo_data(db)
    db.close()
    reopened = make(backend, tmp_path)
    assert reopened.books.count_copies(1) == (3, 3)
    assert reopened.members.find("S2").name == "Sara"


def test_sqlite_enforces_foreign_keys(tmp_path):
    import sqlite3
    db = make("sqlite", tmp_path)
    with pytest.raises(sqlite3.IntegrityError):
        db.conn.execute(
            "INSERT INTO loans (member_id, copy_id, borrow_date, due_date) "
            "VALUES ('NOBODY', 12345, 'x', 'y')")


@pytest.mark.parametrize("backend", BACKENDS)
def test_legacy_data_can_be_migrated(backend, tmp_path):
    legacy = LegacyDriver(tmp_path)
    legacy.borrow("S1", 2)                       # one book on loan
    legacy.close()
    db = make(backend, tmp_path)
    migrate(str(tmp_path / "legacy_library.db"), db)
    assert db.members.find("S1").status == "ACTIVE"
    assert db.books.count_copies(1) == (1, 1)
    assert db.books.count_copies(2) == (0, 1)   # still on loan
    assert db.loans.count_active("S1") == 1
