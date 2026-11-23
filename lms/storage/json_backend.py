"""JSON-file implementation of the repositories (MR-02).

A completely different storage technology – a single JSON document instead
of a relational database – behind exactly the same interfaces as the SQLite
version. Selecting `backend = json` in config.ini replaces the database
implementation; the business functions do not change at all.

Transactions: changes are made on the in-memory document; `_commit` writes
the file, `_rollback` restores the last saved state.
"""
import copy as copy_module
import json
import os
from datetime import datetime

from lms.models import Book, BookCopy, Loan, Member
from lms.storage.base import (BookRepository, Database, LoanRepository,
                              MemberRepository)

EMPTY = {"members": [], "books": [], "copies": [], "loans": []}


def _date(text):
    return datetime.fromisoformat(text) if text else None


def _next_id(rows):
    return max((r["id"] for r in rows), default=0) + 1


class JsonMemberRepository(MemberRepository):
    def __init__(self, store):
        self.store = store

    def find(self, member_id):
        for row in self.store.data["members"]:
            if row["id"] == member_id:
                return Member(**row)
        return None

    def add(self, member):
        if self.find(member.id):
            raise ValueError(f"member {member.id} already exists")
        self.store.data["members"].append(vars(member).copy())


class JsonBookRepository(BookRepository):
    def __init__(self, store):
        self.store = store

    def find(self, book_id):
        for row in self.store.data["books"]:
            if row["id"] == book_id:
                return Book(**row)
        return None

    def search(self, text):
        needle = text.lower()
        return [Book(**row) for row in sorted(self.store.data["books"],
                                              key=lambda r: r["id"])
                if needle in row["title"].lower()
                or needle in row["author"].lower()]

    def add(self, book):
        if self.find(book.id):
            raise ValueError(f"book {book.id} already exists")
        self.store.data["books"].append(vars(book).copy())

    def _copies_of(self, book_id):
        return sorted((r for r in self.store.data["copies"]
                       if r["book_id"] == book_id),
                      key=lambda r: r["copy_number"])

    def add_copy(self, book_id):
        if not self.find(book_id):
            raise ValueError(f"book {book_id} does not exist")
        copies = self.store.data["copies"]
        number = len(self._copies_of(book_id)) + 1
        new = BookCopy(_next_id(copies), book_id, number, True)
        copies.append(vars(new).copy())
        return new

    def find_copy(self, copy_id):
        for row in self.store.data["copies"]:
            if row["id"] == copy_id:
                return BookCopy(**row)
        return None

    def find_available_copy(self, book_id):
        for row in self._copies_of(book_id):
            if row["available"]:
                return BookCopy(**row)
        return None

    def count_copies(self, book_id):
        copies = self._copies_of(book_id)
        return sum(1 for r in copies if r["available"]), len(copies)

    def save_copy(self, copy):
        for row in self.store.data["copies"]:
            if row["id"] == copy.id:
                row["available"] = copy.available


class JsonLoanRepository(LoanRepository):
    def __init__(self, store):
        self.store = store

    @staticmethod
    def _to_row(loan):
        row = vars(loan).copy()
        for key in ("borrow_date", "due_date", "return_date"):
            row[key] = row[key].isoformat() if row[key] else None
        return row

    @staticmethod
    def _to_loan(row):
        values = dict(row)
        for key in ("borrow_date", "due_date", "return_date"):
            values[key] = _date(values[key])
        return Loan(**values)

    def add(self, loan):
        loans = self.store.data["loans"]
        loan.id = _next_id(loans)
        loans.append(self._to_row(loan))
        return loan

    def save(self, loan):
        loans = self.store.data["loans"]
        for i, row in enumerate(loans):
            if row["id"] == loan.id:
                loans[i] = self._to_row(loan)

    def _open_loans_of(self, member_id):
        """Unreturned loans of a member, oldest first."""
        return [r for r in sorted(self.store.data["loans"], key=lambda r: r["id"])
                if r["member_id"] == member_id and not r["returned"]]

    def count_active(self, member_id):
        return len(self._open_loans_of(member_id))

    def find_active(self, member_id, book_id):
        copy_ids = {r["id"] for r in self.store.data["copies"]
                    if r["book_id"] == book_id}
        for row in self._open_loans_of(member_id):
            if row["copy_id"] in copy_ids:
                return self._to_loan(row)
        return None


class JsonDatabase(Database):
    def __init__(self, path):
        self.path = path
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                self.data = json.load(f)
        else:
            self.data = copy_module.deepcopy(EMPTY)
        self._saved = copy_module.deepcopy(self.data)
        self.members = JsonMemberRepository(self)
        self.books = JsonBookRepository(self)
        self.loans = JsonLoanRepository(self)

    def is_empty(self):
        return not self.data["books"]

    def _commit(self):
        temp = self.path + ".tmp"
        with open(temp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2)
        os.replace(temp, self.path)          # atomic: never a half-written file
        self._saved = copy_module.deepcopy(self.data)

    def _rollback(self):
        self.data = copy_module.deepcopy(self._saved)

    def close(self):
        pass
