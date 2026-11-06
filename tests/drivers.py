"""Test drivers.

A *driver* wraps one version of the system behind the same small interface,
so that exactly the same behaviour tests (tests/test_behaviour.py) can be run
against every version of the code. If a test passes on the legacy driver and
on the new driver, the externally observable behaviour has been preserved.

Interface every driver provides:
    search(text)              -> list of (id, title, author, available: bool)
    borrow(member_id, book_id) -> bool
    return_book(member_id, book_id) -> bool
    add_member(member_id, name, status)
    add_book(book_id, title, author)          # one available copy
    make_loan_overdue(member_id, book_id, days)
"""
import importlib.util
import pathlib
from datetime import datetime, timedelta

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _load_legacy_module():
    spec = importlib.util.spec_from_file_location(
        "library_legacy", ROOT / "legacy" / "library_legacy.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class LegacyDriver:
    """Drives the original procedural script (legacy/library_legacy.py)."""

    name = "legacy"

    def __init__(self, tmp_path):
        self.legacy = _load_legacy_module()
        self.legacy.DB = str(tmp_path / "legacy_library.db")
        self.db = self.legacy.setup()

    # --- operations under test -------------------------------------------
    def search(self, text):
        rows = self.legacy.search_books(self.db, text)
        return [(r[0], r[1], r[2], bool(r[3])) for r in rows]

    def borrow(self, member_id, book_id):
        return self.legacy.borrow(self.db, member_id, book_id)

    def return_book(self, member_id, book_id):
        return self.legacy.return_book(self.db, member_id, book_id)

    # --- test set-up helpers ---------------------------------------------
    def add_member(self, member_id, name, status):
        self.db.execute("INSERT INTO members VALUES (?,?,?)",
                        (member_id, name, status))
        self.db.commit()

    def add_book(self, book_id, title, author):
        self.db.execute("INSERT INTO books VALUES (?,?,?,1)",
                        (book_id, title, author))
        self.db.commit()

    def make_loan_overdue(self, member_id, book_id, days):
        due = datetime.now() - timedelta(days=days, hours=1)
        self.db.execute(
            "UPDATE loans SET due_date=? "
            "WHERE member_id=? AND book_id=? AND returned=0",
            (due.isoformat(), member_id, book_id))
        self.db.commit()

    def close(self):
        self.db.close()


class NewSystemDriver:
    """Drives the re-engineered system (package `lms`).

    It starts from the same data set as the legacy setup() – 2 members and
    3 books with ONE copy each – so results are directly comparable.
    Subclasses choose the storage implementation (MR-02).
    """

    name = "new"

    def __init__(self, tmp_path):
        from lms.cli import ConsoleUI
        from lms.models import Member
        from lms.services import LibraryService
        self.db = self.open_storage(tmp_path)
        self.service = LibraryService(self.db)
        self.ui = ConsoleUI(self.service)
        with self.db.transaction():
            for member in (("S1", "Ali", "ACTIVE"), ("S2", "Sara", "ACTIVE")):
                self.db.members.add(Member(*member))
        for book in ((1, "Clean Code", "Robert Martin"),
                     (2, "Refactoring", "Martin Fowler"),
                     (3, "Design Patterns", "Gamma et al.")):
            self.add_book(*book)
        self._Member = Member

    def open_storage(self, tmp_path):
        raise NotImplementedError

    # --- operations under test -------------------------------------------
    def search(self, text):
        results = self.ui.show_search(text)
        return [(r.book.id, r.book.title, r.book.author, r.is_available)
                for r in results]

    def borrow(self, member_id, book_id):
        return self.ui.show_borrow(member_id, book_id)

    def return_book(self, member_id, book_id):
        return self.ui.show_return(member_id, book_id)

    def add_copy(self, book_id):
        return self.ui.show_add_copy(book_id)

    # --- test set-up helpers ---------------------------------------------
    def add_member(self, member_id, name, status):
        with self.db.transaction():
            self.db.members.add(self._Member(member_id, name, status))

    def add_book(self, book_id, title, author, copies=1):
        from lms.models import Book
        with self.db.transaction():
            self.db.books.add(Book(book_id, title, author))
            for _ in range(copies):
                self.db.books.add_copy(book_id)

    def make_loan_overdue(self, member_id, book_id, days):
        with self.db.transaction():
            loan = self.db.loans.find_active(member_id, book_id)
            loan.due_date = datetime.now() - timedelta(days=days, hours=1)
            self.db.loans.save(loan)

    def close(self):
        self.db.close()


class SqliteDriver(NewSystemDriver):
    name = "new-sqlite"

    def open_storage(self, tmp_path):
        from lms.database import open_database
        return open_database({"backend": "sqlite",
                              "sqlite_path": str(tmp_path / "lms.db")})


class JsonDriver(NewSystemDriver):
    name = "new-json"

    def open_storage(self, tmp_path):
        from lms.database import open_database
        return open_database({"backend": "json",
                              "json_path": str(tmp_path / "lms.json")})


DRIVERS = [LegacyDriver, SqliteDriver, JsonDriver]
NEW_DRIVERS = [SqliteDriver, JsonDriver]
