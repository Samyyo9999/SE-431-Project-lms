"""Characterization (behaviour) tests.

These tests were written against the LEGACY system first, to pin down what it
actually does (its externally observable behaviour: return values, printed
messages and the effect on availability). They are then re-run, unchanged,
against every later version. This is how we show that maintenance and
refactoring preserved the business behaviour (Phases 2, 3 and 5).

Each test maps to one of the six original requirements (R1-R6).
"""
from datetime import datetime, timedelta


def last_line(capsys):
    lines = capsys.readouterr().out.strip().splitlines()
    return lines[-1] if lines else ""


# ---------------------------------------------------------------- R6 search
def test_search_by_title_lists_matching_book(system, capsys):
    rows = system.search("clean")
    assert rows == [(1, "Clean Code", "Robert Martin", True)]
    assert capsys.readouterr().out.startswith(
        "1 Clean Code - Robert Martin Available: True")


def test_search_by_author(system):
    rows = system.search("Fowler")
    assert [r[1] for r in rows] == ["Refactoring"]


def test_search_without_match_returns_nothing(system, capsys):
    assert system.search("Harry Potter") == []
    assert capsys.readouterr().out == ""


def test_search_is_open_to_anyone(system):
    # R6: searching needs no member id at all.
    assert len(system.search("")) == 3


# ------------------------------------------------- R1, R3, R4 successful loan
def test_active_member_borrows_available_book(system, capsys):
    assert system.borrow("S1", 1) is True
    due = (datetime.now() + timedelta(days=14)).date()
    assert last_line(capsys) == f"Book borrowed. Due: {due}"


def test_borrowed_book_becomes_unavailable(system):
    system.borrow("S1", 1)
    assert system.search("Clean Code")[0][3] is False


# ------------------------------------------------------- R1 member checks
def test_unknown_member_cannot_borrow(system, capsys):
    assert system.borrow("X9", 1) is False
    assert last_line(capsys) == "Member not found"


def test_inactive_member_cannot_borrow(system, capsys):
    system.add_member("S3", "Omar", "SUSPENDED")
    assert system.borrow("S3", 1) is False
    assert last_line(capsys) == "Member is not active"


# ---------------------------------------------------------- R3 availability
def test_unknown_book_cannot_be_borrowed(system, capsys):
    assert system.borrow("S1", 999) is False
    assert last_line(capsys) == "Book not found"


def test_unavailable_book_cannot_be_borrowed(system, capsys):
    system.add_book(10, "Single Copy Book", "Some Author")
    assert system.borrow("S1", 10) is True
    assert system.borrow("S2", 10) is False
    assert last_line(capsys) == "Book is unavailable"


# -------------------------------------------------------- R2 limit of 3
def test_member_cannot_exceed_three_active_loans(system, capsys):
    system.add_book(4, "Book Four", "Author Four")
    for book_id in (1, 2, 3):
        assert system.borrow("S1", book_id) is True
    assert system.borrow("S1", 4) is False
    assert last_line(capsys) == "Borrowing limit reached"


def test_returned_books_do_not_count_towards_limit(system):
    system.add_book(4, "Book Four", "Author Four")
    for book_id in (1, 2, 3):
        system.borrow("S1", book_id)
    system.return_book("S1", 1)
    assert system.borrow("S1", 4) is True


# ---------------------------------------------------- order of the checks
def test_member_is_checked_before_book(system, capsys):
    system.add_member("S3", "Omar", "SUSPENDED")
    system.borrow("S3", 999)
    assert last_line(capsys) == "Member is not active"


def test_availability_is_checked_before_limit(system, capsys):
    system.add_book(4, "Book Four", "Author Four")
    system.add_book(5, "Book Five", "Author Five")
    for book_id in (1, 2, 3):
        system.borrow("S1", book_id)
    system.borrow("S2", 4)
    system.borrow("S1", 4)
    assert last_line(capsys) == "Book is unavailable"


# ------------------------------------------------------- returns and R5 fine
def test_return_on_time_has_no_fine(system, capsys):
    system.borrow("S1", 1)
    capsys.readouterr()
    assert system.return_book("S1", 1) is True
    assert capsys.readouterr().out.strip() == "Book returned"


def test_returned_book_is_available_again(system):
    system.borrow("S1", 1)
    system.return_book("S1", 1)
    assert system.search("Clean Code")[0][3] is True


def test_late_return_charges_one_unit_per_day(system, capsys):
    system.borrow("S1", 1)
    system.make_loan_overdue("S1", 1, days=3)
    capsys.readouterr()
    assert system.return_book("S1", 1) is True
    assert capsys.readouterr().out.strip().splitlines() == [
        "Book returned", "Fine: 3"]


def test_return_without_active_loan_fails(system, capsys):
    assert system.return_book("S1", 1) is False
    assert last_line(capsys) == "Active loan not found"


def test_book_cannot_be_returned_twice(system, capsys):
    system.borrow("S1", 1)
    system.return_book("S1", 1)
    assert system.return_book("S1", 1) is False
    assert last_line(capsys) == "Active loan not found"
