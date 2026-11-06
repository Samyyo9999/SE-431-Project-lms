"""Choosing and preparing the storage implementation (MR-02).

Replaces the legacy `setup()` function and the hard-coded `DB` constant:
the storage technology and file names now come from config.ini.
"""
import configparser
import pathlib

from lms.models import Book, Member
from lms.storage.json_backend import JsonDatabase
from lms.storage.sqlite_backend import SqliteDatabase

BACKENDS = {
    "sqlite": lambda cfg: SqliteDatabase(cfg.get("sqlite_path", "lms.db")),
    "json": lambda cfg: JsonDatabase(cfg.get("json_path", "lms.json")),
}

DEFAULT_CONFIG = pathlib.Path(__file__).resolve().parents[1] / "config.ini"

# Demo data: the legacy members and books, now with several copies (MR-01).
DEMO_MEMBERS = [("S1", "Ali", "ACTIVE"), ("S2", "Sara", "ACTIVE")]
DEMO_BOOKS = [(1, "Clean Code", "Robert Martin", 3),
              (2, "Refactoring", "Martin Fowler", 2),
              (3, "Design Patterns", "Gamma et al.", 1)]


def load_config(path=DEFAULT_CONFIG):
    parser = configparser.ConfigParser()
    parser.read(path)
    return dict(parser["database"]) if parser.has_section("database") else {}


def open_database(config=None):
    config = load_config() if config is None else config
    backend = config.get("backend", "sqlite")
    if backend not in BACKENDS:
        raise ValueError(f"Unknown database backend: {backend!r}")
    return BACKENDS[backend](config)


def seed_demo_data(db):
    """Fill an empty database with the demo members, books and copies."""
    if not db.is_empty():
        return
    with db.transaction():
        for member_id, name, status in DEMO_MEMBERS:
            db.members.add(Member(member_id, name, status))
        for book_id, title, author, copies in DEMO_BOOKS:
            db.books.add(Book(book_id, title, author))
            for _ in range(copies):
                db.books.add_copy(book_id)
