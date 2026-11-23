# Phase 5 – Quality Evaluation of the Re-engineered Architecture

We measured the legacy system (commit 01) and the final system (commit 06)
with the same tools, so the numbers are directly comparable.

**Tools**
* `tools/metrics.py` (our script, Python `ast` module): LOC, number of
  functions and classes, cyclomatic complexity (CC) counted with the same
  rules as the radon tool, and DB-dependency counts.
* `flake8` with the `mccabe` plug-in: an independent check of cyclomatic
  complexity (`flake8 --max-complexity 5 --select C901`).
* `ruff` linter (pyflakes, pycodestyle, pylint, bugbear, naming rules) for
  code-smell detection.
* Commands: see "How to reproduce" below. Raw outputs:
  `metrics/legacy_metrics.txt`, `metrics/final_metrics.txt`.

## 5.1 Before / after measurements

| Metric | Legacy | Final – whole system | Final – business + UI layers¹ |
|---|---|---|---|
| Modules (files) | 1 | 11 | 6 |
| LOC – physical | 214 | 815 | 352 |
| LOC – source (SLOC) | 170 | 642 | 278 |
| Number of functions / methods | 5 | 100 | 28 |
| Number of classes | 0 | 22 | 10 |
| Cyclomatic complexity – average per function | 3.80 | 1.71 | 1.96 |
| Cyclomatic complexity – maximum | 6 (`borrow`, `main`) | 5 | 5 |
| Functions with CC ≥ 6 (flake8/mccabe threshold 5) | 2 | 0 | 0 |
| Longest function (lines) | 67 (`borrow`) | 19 (`ConsoleUI.run`) | 19 |
| `borrow()` – LOC / CC | 67 / 6 | 7 / 2 | 7 / 2 |
| Code smells (design catalogue, §1.7) | 11 | 0 of the 11 remain | – |
| Linter findings (ruff) | 1 (magic value `3`) | 0 | 0 |
| **DB dependencies** | | | |
| Modules importing a DB library | 1 of 1 | 1 of 11 (`sqlite_backend.py`) | 0 |
| Functions with direct DB access | 4 of 5 (80 %) | 18, **all inside the storage layer** | 0 |
| SQL statements outside the storage layer | 17 | 0 | 0 |
| Storage implementations | 1 (hard-wired) | 2 (selected in `config.ini`) | – |
| Automated tests | 0 | 95 | – |

¹ `services.py`, `cli.py`, `policy.py`, `models.py`, `database.py`, `main.py`
– everything except the storage layer.

## 5.2 Interpretation

**Size grew – on purpose.** The system is about 3.8 × larger. The growth comes from:
* new functionality: multiple copies, a stored fine, adding copies, data
  migration, input validation;
* two interchangeable storage implementations (MR-02): 363 lines together;
* explicit interfaces (`storage/base.py`: 19 abstract methods, 98 lines),
  which contain no logic.

Larger but simpler is the usual trade-off of re-engineering: code is split
into many small, named units, each with one responsibility.

**Complexity fell.** Average CC per function more than halved (3.80 → 1.71).
No function reaches CC 6 any more (legacy had two), confirmed by flake8. The
longest function dropped from 67 to 19 lines. The refactored `borrow()` is
7 lines with CC 2.

**Code smells removed.** Status of the 11 smells found in Phase 1:

| Smell | Status | How |
|---|---|---|
| S1 Long Method (`borrow`) | removed | R1 |
| S2 Mixed responsibilities | removed | R3 – three layers |
| S3 Direct DB access everywhere | removed | MR-02 – repositories |
| S4 Magic numbers/strings | removed | R2 – `LoanPolicy`, `MemberStatus` |
| S5 Primitive obsession (tuples, 0/1) | removed | dataclasses, booleans, datetimes |
| S6 Duplicated query pattern | removed | repositories |
| S7 Hard-coded configuration/seed | removed | `config.ini`, `seed_demo_data` |
| S8 No transaction safety | removed | `Database.transaction()` |
| S9 Fine lost | removed | `Loan.fine`, `Loan.return_date` |
| S10 Crash on bad input | removed | `ConsoleUI._read_book_id` |
| S11 No integrity constraints | removed | foreign keys, NOT NULL |

Remaining minor issues we accept: domain names are still library-specific
(`Book`, `BookCopy`) – Phase 4 proposes generic names for reuse; and a few
tests read private helpers of the storage classes to inspect stored rows.

**DB dependencies isolated.** In the legacy code 80 % of the functions ran
SQL, so any database change touched almost the whole program. Now all SQL
lives in one module, and the business and UI layers have zero database
dependencies. Replacing the database is a configuration change, which we
demonstrate by running the same 19 behaviour tests on SQLite and on the
JSON file.

**Behaviour preserved.** The 19 characterization tests written against the
legacy system pass unchanged on the final system with both storage
implementations.

## 5.3 How to reproduce

```bash
python tools/metrics.py legacy/library_legacy.py      # before
python tools/metrics.py lms main.py                    # after
flake8 --max-complexity 5 --select C901 legacy lms main.py
ruff check --select E,W,F,B,SIM,PL,C90,N,RET,ARG legacy lms main.py
python -m pytest
```
With radon installed (`pip install radon`) the CC values can also be
checked with `radon cc legacy lms -a -s`.
