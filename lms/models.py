"""Domain data objects (MR-02).

Named fields replace the positional tuples of the legacy code
(`member.status` instead of `member[1]`), fixing smell S5.

MR-01 splits a *title* (Book) from the *physical item* (BookCopy):
one Book has one or more BookCopy objects, and a Loan is for one copy.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Member:
    id: str
    name: str
    status: str


@dataclass
class Book:
    id: int
    title: str
    author: str


@dataclass
class BookCopy:
    id: Optional[int]          # None until the storage assigns an id
    book_id: int
    copy_number: int
    available: bool = True


@dataclass
class Loan:
    id: Optional[int]
    member_id: str
    copy_id: int
    borrow_date: datetime
    due_date: datetime
    returned: bool = False
    return_date: Optional[datetime] = None
    fine: int = 0              # fine is now stored (legacy only printed it)
