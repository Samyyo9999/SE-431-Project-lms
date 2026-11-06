"""Migrate data from the legacy library.db into the new storage (MR-01/MR-02).

Usage:  python tools/migrate_legacy_db.py [legacy_db_path]

Every legacy book becomes a Book with exactly ONE copy, whose availability
is the legacy `available` flag; every legacy loan is attached to that copy.
The target storage is whatever config.ini selects (SQLite or JSON).
"""
import pathlib
import sqlite3
import sys
from datetime import datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from lms.database import open_database          # noqa: E402
from lms.models import Book, Loan, Member      # noqa: E402


def migrate(legacy_path, target_db):
    legacy = sqlite3.connect(legacy_path)
    copy_of_book = {}
    with target_db.transaction():
        for member_id, name, status in legacy.execute(
                "SELECT id, name, status FROM members"):
            target_db.members.add(Member(member_id, name, status))
        for book_id, title, author, available in legacy.execute(
                "SELECT id, title, author, available FROM books"):
            target_db.books.add(Book(book_id, title, author))
            copy = target_db.books.add_copy(book_id)
            copy.available = bool(available)
            target_db.books.save_copy(copy)
            copy_of_book[book_id] = copy.id
        for member_id, book_id, borrowed, due, returned in legacy.execute(
                "SELECT member_id, book_id, borrow_date, due_date, returned "
                "FROM loans ORDER BY id"):
            target_db.loans.add(Loan(
                None, member_id, copy_of_book[book_id],
                datetime.fromisoformat(borrowed), datetime.fromisoformat(due),
                bool(returned)))
    legacy.close()


if __name__ == "__main__":
    source = sys.argv[1] if len(sys.argv) > 1 else "library.db"
    database = open_database()
    migrate(source, database)
    database.close()
    print(f"Migrated {source} into the configured storage.")
