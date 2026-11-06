"""MR-01: the system must support more than one available copy of a book.

These tests only make sense on the new system (the legacy schema cannot
represent a second copy), so they run on both new storage backends.
"""
import pytest

from drivers import NEW_DRIVERS


@pytest.fixture(params=NEW_DRIVERS, ids=lambda d: d.name)
def system(request, tmp_path):
    driver = request.param(tmp_path)
    driver.add_book(20, "Clean Architecture", "Robert Martin", copies=2)
    yield driver
    driver.close()


def test_two_members_can_borrow_copies_of_the_same_book(system):
    assert system.borrow("S1", 20) is True
    assert system.borrow("S2", 20) is True


def test_book_stays_available_while_a_copy_is_left(system):
    system.borrow("S1", 20)
    assert system.search("Clean Architecture")[0][3] is True


def test_book_unavailable_when_all_copies_are_out(system, capsys):
    system.add_member("S3", "Omar", "ACTIVE")
    system.borrow("S1", 20)
    system.borrow("S2", 20)
    assert system.borrow("S3", 20) is False
    assert capsys.readouterr().out.strip().splitlines()[-1] == \
        "Book is unavailable"


def test_returning_a_copy_makes_the_book_available_again(system):
    system.add_member("S3", "Omar", "ACTIVE")
    system.borrow("S1", 20)
    system.borrow("S2", 20)
    system.return_book("S1", 20)
    assert system.borrow("S3", 20) is True


def test_each_loan_is_for_a_different_physical_copy(system):
    system.borrow("S1", 20)
    system.borrow("S2", 20)
    first = system.db.loans.find_active("S1", 20)
    second = system.db.loans.find_active("S2", 20)
    assert first.copy_id != second.copy_id


def test_search_shows_copy_counts(system, capsys):
    system.borrow("S1", 20)
    capsys.readouterr()
    system.search("Clean Architecture")
    assert capsys.readouterr().out.strip() == (
        "20 Clean Architecture - Robert Martin Available: True "
        "(1 of 2 copies)")


def test_librarian_can_add_a_new_copy(system, capsys):
    system.add_member("S3", "Omar", "ACTIVE")
    system.borrow("S1", 20)
    system.borrow("S2", 20)
    assert system.app.add_copy(system.db, 20) is True
    assert "Copy 3 added" in capsys.readouterr().out
    assert system.borrow("S3", 20) is True


def test_fine_is_now_stored_with_the_loan(system):
    system.borrow("S1", 20)
    system.make_loan_overdue("S1", 20, days=4)
    loan_id = system.db.loans.find_active("S1", 20).id
    system.return_book("S1", 20)
    assert system.db.loans.find_active("S1", 20) is None
    assert system.db.loans.count_active("S1") == 0
    # the closed loan keeps the fine and the return date (fixes smell S9)
    stored = _find_loan(system.db, loan_id)
    assert stored.fine == 4 and stored.returned and stored.return_date


def _find_loan(db, loan_id):
    # read back through the storage the driver uses
    if hasattr(db, "conn"):
        return db.loans._loan(db.conn.execute(
            "SELECT id, member_id, copy_id, borrow_date, due_date, returned, "
            "return_date, fine FROM loans WHERE id = ?", (loan_id,)).fetchone())
    row = next(r for r in db.data["loans"] if r["id"] == loan_id)
    return db.loans._to_loan(row)
