"""Known defects of the legacy system, recorded during program comprehension.

These tests document problems we found; they are NOT requirements to keep.
They pass on the legacy code because they assert the faulty behaviour.
"""
import pytest

from drivers import LegacyDriver


def test_cli_crashes_on_non_numeric_book_id(tmp_path, monkeypatch):
    driver = LegacyDriver(tmp_path)
    answers = iter(["2", "S1", "abc"])        # Borrow, member S1, book "abc"
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(answers))
    monkeypatch.setattr(driver.legacy, "setup", lambda: driver.db)
    with pytest.raises(ValueError):
        driver.legacy.main()


def test_fine_is_printed_but_never_stored(tmp_path, capsys):
    driver = LegacyDriver(tmp_path)
    driver.borrow("S1", 1)
    driver.make_loan_overdue("S1", 1, days=2)
    driver.return_book("S1", 1)
    columns = [row[1] for row in
               driver.db.execute("PRAGMA table_info(loans)").fetchall()]
    assert "fine" not in columns              # the fine is lost after printing
    driver.close()


def test_loans_table_has_no_foreign_keys(tmp_path):
    driver = LegacyDriver(tmp_path)
    driver.db.execute(
        "INSERT INTO loans (member_id, book_id, borrow_date, due_date, returned)"
        " VALUES ('NOBODY', 12345, 'x', 'y', 0)")   # accepted: no integrity
    count = driver.db.execute("SELECT COUNT(*) FROM loans").fetchone()[0]
    assert count == 1
    driver.close()
