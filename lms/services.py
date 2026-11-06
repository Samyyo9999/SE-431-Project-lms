"""Business logic of the library (Refactorings R1, R3, R4).

`LibraryService` contains ONLY the business rules. It does not print, read
input or know how data is stored:
  * R1 – the long borrow() is decomposed into small, named steps;
  * R3 – results are returned as `Result` objects; the console UI
    (lms/cli.py) decides how to show them;
  * R4 – storage, policy and clock are injected (no hidden globals), so the
    same service runs on any storage and can be tested with a fixed clock.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, List, Optional

from lms.models import Book, Loan
from lms.policy import LIBRARY_POLICY, LoanPolicy, MemberStatus
from lms.storage.base import Database


@dataclass
class Result:
    ok: bool
    message: str
    fine: int = 0

    @classmethod
    def failure(cls, message):
        return cls(False, message)


@dataclass
class BookAvailability:
    book: Book
    available_copies: int
    total_copies: int

    @property
    def is_available(self):
        return self.available_copies > 0


class LibraryService:
    def __init__(self, db: Database, policy: LoanPolicy = LIBRARY_POLICY,
                 clock: Callable[[], datetime] = datetime.now):
        self.db = db
        self.policy = policy
        self.clock = clock

    # ------------------------------------------------------------ search
    def search(self, text: str) -> List[BookAvailability]:
        return [BookAvailability(book, *self.db.books.count_copies(book.id))
                for book in self.db.books.search(text)]

    # ------------------------------------------------------------ borrow
    def borrow(self, member_id: str, book_id: int) -> Result:
        with self.db.transaction():
            error = self._borrowing_error(member_id, book_id)
            if error:
                return Result.failure(error)
            loan = self._lend_available_copy(member_id, book_id)
        return Result(True, f"Book borrowed. Due: {loan.due_date.date()}")

    def _borrowing_error(self, member_id, book_id) -> Optional[str]:
        """First broken rule, checked in the legacy order (BR-07)."""
        return (self._member_error(member_id)
                or self._book_error(book_id)
                or self._limit_error(member_id))

    def _member_error(self, member_id):
        member = self.db.members.find(member_id)
        if member is None:
            return "Member not found"
        if member.status != MemberStatus.ACTIVE:
            return "Member is not active"
        return None

    def _book_error(self, book_id):
        if self.db.books.find(book_id) is None:
            return "Book not found"
        if self.db.books.find_available_copy(book_id) is None:
            return "Book is unavailable"
        return None

    def _limit_error(self, member_id):
        if self.db.loans.count_active(member_id) >= self.policy.max_active_loans:
            return "Borrowing limit reached"
        return None

    def _lend_available_copy(self, member_id, book_id) -> Loan:
        copy = self.db.books.find_available_copy(book_id)
        today = self.clock()
        loan = self.db.loans.add(Loan(None, member_id, copy.id, today,
                                      self.policy.due_date(today)))
        copy.available = False
        self.db.books.save_copy(copy)
        return loan

    # ------------------------------------------------------------ return
    def return_book(self, member_id: str, book_id: int) -> Result:
        with self.db.transaction():
            loan = self.db.loans.find_active(member_id, book_id)
            if loan is None:
                return Result.failure("Active loan not found")
            self._close_loan(loan)
        return Result(True, "Book returned", fine=loan.fine)

    def _close_loan(self, loan: Loan):
        loan.returned = True
        loan.return_date = self.clock()
        loan.fine = self.policy.fine_for(loan.due_date, loan.return_date)
        self.db.loans.save(loan)
        copy = self.db.books.find_copy(loan.copy_id)
        copy.available = True
        self.db.books.save_copy(copy)

    # ------------------------------------------------------------ copies
    def add_copy(self, book_id: int) -> Result:
        if self.db.books.find(book_id) is None:
            return Result.failure("Book not found")
        with self.db.transaction():
            copy = self.db.books.add_copy(book_id)
        return Result(True, f"Copy {copy.copy_number} added")
