# Phase 2 – Maintenance Requests

Maintenance types follow ISO/IEC/IEEE 14764: **corrective** (fix faults),
**adaptive** (adapt to a changed environment), **perfective** (new or
improved functionality) and **preventive** (make future maintenance easier).

Impact analysis method: we start from the *starting impact set* (the code or
data element the request changes directly), then follow the dependency
matrix from Phase 1 (§1.6) to find every function and table that reads or
writes it (the *estimated impact set*). After implementation we compare it
with the files and functions actually changed (the *actual impact set*).

---

## MR-01 – Multiple copies of each book

> The library has purchased multiple copies of each book. The system must
> support more than one available copy.

### Classification
**Perfective.** The users' requirement changed (a title can now have many
physical copies) and the system must gain new functionality. Nothing was
broken (not corrective) and the platform did not change (not adaptive).

### Impact analysis

Starting impact set: the column `books.available` – one 0/1 flag per title,
which makes "one copy per book" a structural assumption.

**Affected components**

| Component | Why it is affected | Change |
|---|---|---|
| `setup()` | creates `books` with `available` and seeds one copy | new table `book_copies`, seed several copies |
| `borrow()` | reads/writes `books.available` (BR-04) | find *any* available copy, lend that copy |
| `return_book()` | writes `books.available`, finds loan by `book_id` | find the member's loan on any copy of the title, free that copy |
| `search_books()` | prints `available` | available = at least one free copy; also show copy counts |
| `main()` | – | **not affected** (still asks for member id + book id) |
| tests | assume one copy | new MR-01 tests; behaviour tests unchanged |

**Affected database tables**

| Table | Impact |
|---|---|
| `books` | `available` column removed (availability is now derived from copies) |
| `book_copies` | **new** – one row per physical copy (`book_id`, `copy_number`, `available`) |
| `loans` | `book_id` replaced by `copy_id` (a loan is for a specific copy) |
| `members` | not affected |

Estimated impact: 4 of 5 functions, 2 of 3 tables + 1 new table.

### Proposed design
* Separate the *title* (`Book`) from the *physical item* (`BookCopy`), a 1-to-many relation.
* A title is available when at least one of its copies is available.
* Borrowing picks the lowest-numbered available copy, so the member still
  borrows "book 1" exactly as before – the borrow and return dialogue does
  not change.
* Two visible additions come with this request: search results now show the
  copy counts (for example "(2 of 3 copies)"), and the menu has a new
  option 5, "Add book copy".
* Returning finds the member's open loan on any copy of that title.
* All other rules (R1, R2, R4, R5, R6) stay identical; the behaviour tests
  from commit 01 must still pass on single-copy books.

![Schema after MR-01](diagrams/05_mr01_schema.png)

(editable source: `diagrams/05_mr01_schema.drawio`)

---

## MR-02 – Replace the database implementation

> The university wants to replace the current database implementation. The
> business functionality should remain unchanged.

### Classification
**Adaptive** – the system is adapted to a different data-storage
implementation while its functionality stays the same. It is also
**preventive**: putting all data access behind one layer removes smell S3
(17 SQL strings spread over 4 functions) so that any *future* database
change touches only that layer.

### Impact analysis

Starting impact set: every use of `sqlite3` and every SQL string.

**Affected components**

| Component | Direct DB use in legacy | Change |
|---|---|---|
| `setup()` | connect, 3 × CREATE, 5 × INSERT | replaced by `lms/database.py` (choose storage from `config.ini`, seed demo data) |
| `search_books()` | 1 SELECT | calls `BookRepository.search()` / `count_copies()` |
| `borrow()` | 3 SELECT, 1 INSERT, 1 UPDATE, commit | calls `MemberRepository`, `BookRepository`, `LoanRepository` inside one transaction |
| `return_book()` | 1 SELECT, 2 UPDATE, commit | calls `LoanRepository`, `BookRepository` inside one transaction |
| `main()` | `setup()`, `db.close()` | opens the configured storage instead of calling `setup()` |
| global `DB` | file name hard-coded | moved to `config.ini` |

**Affected database tables**: all tables (`members`, `books`, `loans`, and
the new `book_copies`). Their meaning is unchanged, but their definitions
move into the storage implementations. The new SQLite schema adds foreign
keys and NOT NULL constraints (fixes S11); the JSON implementation stores
the same four collections as one document.

Estimated impact: 4 of 5 functions + the global constant, 3 of 3 tables.

### Proposed design – Repository pattern with interchangeable implementations
* **Domain objects** (`lms/models.py`): `Member`, `Book`, `BookCopy`, `Loan`
  are small Python dataclasses. Named fields replace positional tuples
  (`member.status` instead of `member[1]`), fixing S5.
* **Repository interfaces** (`lms/storage/base.py`): abstract classes
  `MemberRepository`, `BookRepository`, `LoanRepository` with
  intention-revealing methods (`find`, `find_available_copy`,
  `count_active`, …), plus `Database`, which groups the three repositories
  and offers `transaction()`.
* **Two implementations of the same interfaces**:
  * `lms/storage/sqlite_backend.py` – relational SQLite database (`lms.db`),
    the only module in the system that contains SQL.
  * `lms/storage/json_backend.py` – a JSON document file (`lms.json`).
* **Configuration** (`config.ini` + `lms/database.py`): one line,
  `backend = sqlite` or `backend = json`, selects the implementation.
* **Transactions (unit of work)**: each borrow/return runs inside
  `with db.transaction():` – everything is saved or nothing is, fixing S8.
* **Data migration** (`tools/migrate_legacy_db.py`): copies members, books
  (one copy each) and loans from the legacy `library.db` into the new storage.
* Business functions keep their names, parameters, messages and return
  values – the business functionality is unchanged.

![Architecture after MR-02](diagrams/06_mr02_architecture.png)

(editable source: `diagrams/06_mr02_architecture.drawio`)

**Evidence that the implementation was really replaced and behaviour is
unchanged**: the same 19 behaviour tests pass on the legacy system, on the
new system with SQLite, and on the new system with the JSON file
(`tests/test_behaviour.py`, 57 runs). Swapping to another engine later
(e.g. PostgreSQL or MySQL) needs only one new storage class and one entry in
`BACKENDS` – no business code changes.

### Design decision: why not an ORM?
We first planned to use the SQLAlchemy ORM. It could not be installed in our
build environment, so we implemented the Repository pattern by hand. This
gives the same decoupling, keeps the system free of third-party
dependencies (it runs on plain Python), and lets us demonstrate a real
switch between two different storage technologies.

---

## Implementation summary (commit 03)

| Request | Files added / changed |
|---|---|
| MR-01 | `lms/models.py` (`BookCopy`; `Loan.copy_id`, `fine`, `return_date`), both storage implementations (`book_copies`), `lms/library.py` (borrow/return/search work with copies, new `add_copy` + menu option 5), `lms/database.py` (demo data with 3/2/1 copies) |
| MR-02 | `config.ini`, `lms/database.py`, `lms/models.py`, `lms/storage/base.py`, `lms/storage/sqlite_backend.py`, `lms/storage/json_backend.py`, `lms/library.py` (no SQL left), `tools/migrate_legacy_db.py` |
| Tests | `tests/drivers.py` (two new drivers), `tests/test_mr01_copies.py` (8 tests × 2 backends), `tests/test_mr02_storage.py` (9 tests) |

**Actual vs. estimated impact**: exactly the four predicted functions
changed internally; `main()` changed only to open the configured storage and
to offer the new "Add book copy" option. This confirms the dependency
analysis of Phase 1. All 19 behaviour tests from commit 01 pass unchanged on
both new storage implementations.
