"""Tests made possible by the Phase 3 refactorings.

The behaviour tests (test_behaviour.py) prove that the refactoring did not
change what users see. These tests check the new structure itself:
  R1 – borrow() steps can be checked one by one,
  R2 – rules are named values in LoanPolicy,
  R3 – the service returns results instead of printing; the UI validates input,
  R4 – storage, policy and clock are injected (exact, repeatable dates).
"""
from datetime import datetime, timedelta

import pytest

from lms.cli import ConsoleUI
from lms.database import open_database
from lms.models import Book, Member
from lms.policy import LoanPolicy, MemberStatus
from lms.services import LibraryService

START = datetime(2026, 11, 1, 10, 0)


class FakeClock:
    def __init__(self, now):
        self.now = now

    def __call__(self):
        return self.now


@pytest.fixture
def db(tmp_path):
    database = open_database({"backend": "json",
                              "json_path": str(tmp_path / "t.json")})
    with database.transaction():
        database.members.add(Member("S1", "Ali", MemberStatus.ACTIVE))
        for book_id in (1, 2, 3, 4):
            database.books.add(Book(book_id, f"Book {book_id}", "Author"))
            database.books.add_copy(book_id)
    return database


# ------------------------------------------------------------------ R2
def test_policy_defaults_are_the_original_rules():
    policy = LoanPolicy()
    assert (policy.max_active_loans, policy.loan_period_days,
            policy.fine_per_day) == (3, 14, 1)


def test_policy_computes_due_date_and_fine():
    policy = LoanPolicy()
    assert policy.due_date(START) == START + timedelta(days=14)
    assert policy.fine_for(START, START + timedelta(days=5)) == 5
    assert policy.fine_for(START, START - timedelta(days=2)) == 0


def test_a_different_policy_changes_the_rules_without_code_changes(db):
    generous = LibraryService(db, LoanPolicy(max_active_loans=4))
    for book_id in (1, 2, 3, 4):
        assert generous.borrow("S1", book_id).ok


# ------------------------------------------------------------- R3 + R4
def test_service_returns_results_and_prints_nothing(db, capsys):
    result = LibraryService(db, clock=FakeClock(START)).borrow("S1", 1)
    assert result.ok and result.message == "Book borrowed. Due: 2026-11-15"
    assert capsys.readouterr().out == ""


def test_fine_with_injected_clock_is_exact(db):
    clock = FakeClock(START)
    service = LibraryService(db, clock=clock)
    service.borrow("S1", 1)
    clock.now = START + timedelta(days=14 + 6)        # six days late
    result = service.return_book("S1", 1)
    assert result.ok and result.fine == 6


def test_return_on_due_date_has_no_fine(db):
    clock = FakeClock(START)
    service = LibraryService(db, clock=clock)
    service.borrow("S1", 1)
    clock.now = START + timedelta(days=14)
    assert service.return_book("S1", 1).fine == 0


# ------------------------------------------------------------------ R1
def test_borrow_steps_report_the_first_broken_rule(db):
    service = LibraryService(db)
    assert service._member_error("X") == "Member not found"
    assert service._member_error("S1") is None
    assert service._book_error(99) == "Book not found"
    assert service._book_error(1) is None
    assert service._limit_error("S1") is None


# ------------------------------------------------------------------ R3
def run_ui(db, answers):
    output = []
    inputs = iter(answers)
    ui = ConsoleUI(LibraryService(db), read=lambda _p="": next(inputs),
                   write=lambda *a: output.append(" ".join(map(str, a))))
    ui.run()
    return output


def test_menu_is_the_legacy_menu_plus_add_copy(db):
    output = run_ui(db, ["4"])
    assert output == ["\nLIBRARY", "1 Search", "2 Borrow", "3 Return",
                      "4 Exit", "5 Add book copy"]


def test_non_numeric_book_id_no_longer_crashes(db):
    output = run_ui(db, ["2", "S1", "abc", "4"])
    assert "Book ID must be a number" in output


def test_full_session_through_the_menu(db):
    output = run_ui(db, ["2", "S1", "1", "3", "S1", "1", "9", "4"])
    assert any(line.startswith("Book borrowed. Due:") for line in output)
    assert "Book returned" in output
    assert "Invalid choice" in output
