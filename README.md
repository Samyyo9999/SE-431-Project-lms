# SE431 – Library Management System (Maintenance & Evolution Project)

Team: Samy Benghanem, Omar

This repository records the evolution of a ~100 LOC legacy Library Management
System through program comprehension, maintenance, refactoring, reuse analysis
and quality evaluation.

## Version 01 – Initial legacy system

* `legacy/library_legacy.py` – the original system, unchanged in behaviour.
  (The copy we received had lost its indentation and the `__name__` guard when
  pasted as text; both were restored so the program runs. No logic changed.)
* `tests/test_behaviour.py` – characterization tests that pin down what the
  legacy system currently does, mapped to requirements R1–R6.
* `tests/test_legacy_defects.py` – defects found while reading the code.

Run the system: `python legacy/library_legacy.py`
Run the tests:  `python -m pytest`

## Version 02 – Program comprehension analysis

* `docs/phase1_comprehension.md` – requirements trace, business rules,
  schema, architecture, responsibility table, dependency analysis, code
  smells, defects and baseline metrics.
* `docs/diagrams/` – Mermaid sources (`.mmd`) and rendered images.
* `tools/metrics.py` – metrics script (LOC, functions, classes, cyclomatic
  complexity, DB dependencies). Baseline: `docs/metrics/legacy_metrics.txt`.

## Version 03 – Maintenance requests MR-01 and MR-02

* **MR-01 (multiple copies)** – a book (title) now has one or more physical
  copies (`book_copies`); a loan is for one copy; the fine is stored.
* **MR-02 (replace the database implementation)** – all data access moved
  behind repository interfaces (`lms/storage/base.py`) with two
  interchangeable implementations: SQLite (`lms.db`) and a JSON file
  (`lms.json`). Choose one line in `config.ini`: `backend = sqlite | json`.
* `tools/migrate_legacy_db.py` copies data from the legacy `library.db`.
* Analysis and design: `docs/phase2_maintenance.md`.


## Version 04 – Refactored borrowing module

* R1 `borrow()` decomposed into small steps (`lms/services.py`)
* R2 rules as named values: `LoanPolicy`, `MemberStatus` (`lms/policy.py`)
* R3 business logic separated from the console UI (`lms/cli.py`);
  non-numeric input no longer crashes the program
* R4 `LibraryService(db, policy, clock)` with injected dependencies
* Details: `docs/phase3_refactoring.md`

Run the system: `python main.py`

## Version 05 – Equipment Borrowing System analysis for reuse

* `docs/phase4_reuse.md` – common and variable features of the LMS and an
  Equipment Borrowing System, feature model, and a reusable domain
  architecture (Borrowing Core + variation points).
