"""SQLite implementation of the repositories.

This module is now the ONLY place in the system that contains SQL.
Compared with the legacy schema it adds foreign keys and NOT NULL
constraints (smell S11) and the MR-01 table `book_copies`.
"""
import sqlite3
from datetime import datetime

from lms.models import Book, BookCopy, Loan, Member
from lms.storage.base import (BookRepository, Database, LoanRepository,
                              MemberRepository)

SCHEMA = """
CREATE TABLE IF NOT EXISTS members(
    id      TEXT PRIMARY KEY,
    name    TEXT NOT NULL,
    status  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS books(
    id      INTEGER PRIMARY KEY,
    title   TEXT NOT NULL,
    author  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS book_copies(
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id     INTEGER NOT NULL REFERENCES books(id),
    copy_number INTEGER NOT NULL,
    available   INTEGER NOT NULL DEFAULT 1,
    UNIQUE (book_id, copy_number)
);
CREATE TABLE IF NOT EXISTS loans(
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id   TEXT    NOT NULL REFERENCES members(id),
    copy_id     INTEGER NOT NULL REFERENCES book_copies(id),
    borrow_date TEXT    NOT NULL,
    due_date    TEXT    NOT NULL,
    returned    INTEGER NOT NULL DEFAULT 0,
    return_date TEXT,
    fine        INTEGER NOT NULL DEFAULT 0
);
"""


def _date(text):
    return datetime.fromisoformat(text) if text else None


class SqliteMemberRepository(MemberRepository):
    def __init__(self, conn):
        self.conn = conn

    def find(self, member_id):
        row = self.conn.execute(
            "SELECT id, name, status FROM members WHERE id = ?",
            (member_id,)).fetchone()
        return Member(*row) if row else None

    def add(self, member):
        self.conn.execute("INSERT INTO members VALUES (?, ?, ?)",
                          (member.id, member.name, member.status))


class SqliteBookRepository(BookRepository):
    def __init__(self, conn):
        self.conn = conn

    def find(self, book_id):
        row = self.conn.execute(
            "SELECT id, title, author FROM books WHERE id = ?",
            (book_id,)).fetchone()
        return Book(*row) if row else None

    def search(self, text):
        pattern = f"%{text}%"
        rows = self.conn.execute(
            "SELECT id, title, author FROM books "
            "WHERE title LIKE ? OR author LIKE ? ORDER BY id",
            (pattern, pattern)).fetchall()
        return [Book(*row) for row in rows]

    def add(self, book):
        self.conn.execute("INSERT INTO books VALUES (?, ?, ?)",
                          (book.id, book.title, book.author))

    def add_copy(self, book_id):
        number = self.conn.execute(
            "SELECT COALESCE(MAX(copy_number), 0) + 1 FROM book_copies "
            "WHERE book_id = ?", (book_id,)).fetchone()[0]
        cursor = self.conn.execute(
            "INSERT INTO book_copies (book_id, copy_number, available) "
            "VALUES (?, ?, 1)", (book_id, number))
        return BookCopy(cursor.lastrowid, book_id, number, True)

    def _copy(self, row):
        return BookCopy(row[0], row[1], row[2], bool(row[3])) if row else None

    def find_copy(self, copy_id):
        return self._copy(self.conn.execute(
            "SELECT id, book_id, copy_number, available FROM book_copies "
            "WHERE id = ?", (copy_id,)).fetchone())

    def find_available_copy(self, book_id):
        return self._copy(self.conn.execute(
            "SELECT id, book_id, copy_number, available FROM book_copies "
            "WHERE book_id = ? AND available = 1 ORDER BY copy_number LIMIT 1",
            (book_id,)).fetchone())

    def count_copies(self, book_id):
        available, total = self.conn.execute(
            "SELECT COALESCE(SUM(available), 0), COUNT(*) FROM book_copies "
            "WHERE book_id = ?", (book_id,)).fetchone()
        return available, total

    def save_copy(self, copy):
        self.conn.execute(
            "UPDATE book_copies SET available = ? WHERE id = ?",
            (int(copy.available), copy.id))


class SqliteLoanRepository(LoanRepository):
    def __init__(self, conn):
        self.conn = conn

    def _loan(self, row):
        if not row:
            return None
        return Loan(row[0], row[1], row[2], _date(row[3]), _date(row[4]),
                    bool(row[5]), _date(row[6]), row[7])

    def add(self, loan):
        cursor = self.conn.execute(
            "INSERT INTO loans (member_id, copy_id, borrow_date, due_date, "
            "returned, return_date, fine) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (loan.member_id, loan.copy_id, loan.borrow_date.isoformat(),
             loan.due_date.isoformat(), int(loan.returned),
             loan.return_date.isoformat() if loan.return_date else None,
             loan.fine))
        loan.id = cursor.lastrowid
        return loan

    def save(self, loan):
        self.conn.execute(
            "UPDATE loans SET due_date = ?, returned = ?, return_date = ?, "
            "fine = ? WHERE id = ?",
            (loan.due_date.isoformat(), int(loan.returned),
             loan.return_date.isoformat() if loan.return_date else None,
             loan.fine, loan.id))

    def count_active(self, member_id):
        return self.conn.execute(
            "SELECT COUNT(*) FROM loans WHERE member_id = ? AND returned = 0",
            (member_id,)).fetchone()[0]

    def find_active(self, member_id, book_id):
        return self._loan(self.conn.execute(
            "SELECT l.id, l.member_id, l.copy_id, l.borrow_date, l.due_date, "
            "l.returned, l.return_date, l.fine "
            "FROM loans l JOIN book_copies c ON c.id = l.copy_id "
            "WHERE l.member_id = ? AND c.book_id = ? AND l.returned = 0 "
            "ORDER BY l.id LIMIT 1", (member_id, book_id)).fetchone())


class SqliteDatabase(Database):
    def __init__(self, path):
        self.conn = sqlite3.connect(path)
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()
        self.members = SqliteMemberRepository(self.conn)
        self.books = SqliteBookRepository(self.conn)
        self.loans = SqliteLoanRepository(self.conn)

    def is_empty(self):
        return self.conn.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 0

    def _commit(self):
        self.conn.commit()

    def _rollback(self):
        self.conn.rollback()

    def close(self):
        self.conn.close()
