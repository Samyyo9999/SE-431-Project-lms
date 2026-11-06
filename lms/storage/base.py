"""Repository interfaces (MR-02).

The business code talks ONLY to these abstract classes. It never sees SQL,
files or connections. Every storage technology (SQLite, JSON file, ...)
provides its own implementation of the same interfaces, so the database
implementation can be replaced without touching the business functions.

This is the Repository pattern; `Database` also acts as a simple Unit of
Work: `with db.transaction():` either saves everything or nothing.
"""
from abc import ABC, abstractmethod
from contextlib import contextmanager
from typing import List, Optional, Tuple

from lms.models import Book, BookCopy, Loan, Member


class MemberRepository(ABC):
    @abstractmethod
    def find(self, member_id: str) -> Optional[Member]: ...

    @abstractmethod
    def add(self, member: Member) -> None: ...


class BookRepository(ABC):
    @abstractmethod
    def find(self, book_id: int) -> Optional[Book]: ...

    @abstractmethod
    def search(self, text: str) -> List[Book]:
        """Books whose title or author contains `text` (case-insensitive)."""

    @abstractmethod
    def add(self, book: Book) -> None: ...

    @abstractmethod
    def add_copy(self, book_id: int) -> BookCopy:
        """Register one more physical copy of a book (MR-01)."""

    @abstractmethod
    def find_copy(self, copy_id: int) -> Optional[BookCopy]: ...

    @abstractmethod
    def find_available_copy(self, book_id: int) -> Optional[BookCopy]:
        """Lowest-numbered copy of the book that is on the shelf."""

    @abstractmethod
    def count_copies(self, book_id: int) -> Tuple[int, int]:
        """(available copies, total copies) of a book."""

    @abstractmethod
    def save_copy(self, copy: BookCopy) -> None: ...


class LoanRepository(ABC):
    @abstractmethod
    def add(self, loan: Loan) -> Loan: ...

    @abstractmethod
    def save(self, loan: Loan) -> None: ...

    @abstractmethod
    def count_active(self, member_id: str) -> int: ...

    @abstractmethod
    def find_active(self, member_id: str, book_id: int) -> Optional[Loan]:
        """The member's oldest unreturned loan on any copy of the book."""


class Database(ABC):
    """One storage technology = one subclass providing the 3 repositories."""

    members: MemberRepository
    books: BookRepository
    loans: LoanRepository

    @abstractmethod
    def is_empty(self) -> bool: ...

    @abstractmethod
    def _commit(self) -> None: ...

    @abstractmethod
    def _rollback(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    @contextmanager
    def transaction(self):
        """All changes inside the block are saved together or not at all."""
        try:
            yield self
        except Exception:
            self._rollback()
            raise
        self._commit()
