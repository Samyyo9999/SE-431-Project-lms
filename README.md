# SE431 – Library Management System: Maintenance & Evolution

Team: **Samy Benghanem**, **Omar** – SE431 Software Maintenance and
Evolution, Fall 2026.

This repository records how a ~100 LOC legacy Library Management System was
understood, maintained, refactored, analysed for reuse and evaluated. Each
project phase is one commit (and one tag), so the history shows the
evolution step by step.

| Commit | Tag | Content |
|---|---|---|
| 01 – Initial legacy system | `v1-legacy` | original code + characterization tests |
| 02 – Program comprehension analysis | `v2-analysis` | `docs/phase1_comprehension.md`, diagrams, baseline metrics |
| 03 – Maintenance Request incorporation | `v3-maintenance` | MR-01 multiple copies, MR-02 replaceable storage |
| 04 – Refactor borrowing module | `v4-refactor` | `borrow()` and 3 more refactorings |
| 05 – Equipment Borrowing System analysis for re-use | `v5-reuse-analysis` | `docs/phase4_reuse.md` |
| 06 – Final reengineered system | `v6-final` | quality evaluation, final clean-up, diagrams in draw.io |

Look at any version with `git checkout v3-maintenance` (back with
`git checkout main`).

## Running the system

Requires Python 3.8+ only – no extra packages.

```bash
python main.py                      # final system
python legacy/library_legacy.py     # original legacy system
```

Choose the storage implementation in `config.ini`:
`backend = sqlite` (file `lms.db`) or `backend = json` (file `lms.json`).

Migrate data from a legacy `library.db`:
`python tools/migrate_legacy_db.py library.db`

## Tests and metrics

```bash
pip install pytest
python -m pytest                                  # 95 tests
python tools/metrics.py legacy/library_legacy.py  # legacy metrics
python tools/metrics.py lms main.py               # final metrics
```

## Structure

```
legacy/library_legacy.py   original system (kept for comparison)
main.py                    starts the final system
config.ini                 storage selection (MR-02)
lms/
  cli.py                   presentation layer – ConsoleUI
  services.py              business layer – LibraryService
  policy.py                rules – LoanPolicy, MemberStatus
  models.py                domain objects – Member, Book, BookCopy, Loan
  database.py              opens the configured storage, demo data
  storage/
    base.py                repository interfaces
    sqlite_backend.py      SQLite implementation (only module with SQL)
    json_backend.py        JSON-file implementation
tools/
  metrics.py               LOC, functions, classes, CC, DB dependencies
  migrate_legacy_db.py     legacy data -> new storage
tests/
  drivers.py               runs the same tests on every version
  test_behaviour.py        19 characterization tests (R1-R6)
  test_legacy_defects.py   defects found in the legacy code
  test_mr01_copies.py      MR-01
  test_mr02_storage.py     MR-02
  test_refactoring.py      Phase 3
docs/
  phase1_comprehension.md  phase2_maintenance.md  phase3_refactoring.md
  phase4_reuse.md          phase5_quality.md
  diagrams/                draw.io sources (.drawio) + exported .png
  metrics/                 raw metric outputs
```
