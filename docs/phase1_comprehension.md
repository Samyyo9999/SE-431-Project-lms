# Phase 1 – Program Comprehension of the Legacy LMS

Analysed file: `legacy/library_legacy.py` (214 physical lines, 170 source lines).
Techniques used: code reading (top-down from `main()`), call-graph and
table-access reverse engineering, characterization tests
(`tests/test_behaviour.py`), and static metrics (`tools/metrics.py`).

## 1.1 Requirements confirmed from the code

| ID | Original requirement | Where it is implemented | Confirmed? | Observation |
|----|----|----|----|----|
| R1 | Active members can borrow books | `borrow()` lines 78–91: member is looked up, `status != "ACTIVE"` is rejected | Yes | Status is a free-text string compared case-sensitively |
| R2 | Maximum of 3 books | `borrow()` lines 108–116: `COUNT(*) ... returned=0`, rejected when `>= 3` | Yes | Limit is the magic number `3` |
| R3 | Borrow only when available | `borrow()` lines 93–106: `available == 0` is rejected | Yes | One flag per title ⇒ only **one copy** per book is possible |
| R4 | Normal period is 14 days | `borrow()` line 119: `today + timedelta(days=14)` | Yes | Magic number `14`; due date keeps the time of day |
| R5 | Fine for late returns | `return_book()` lines 161–162 and 178–179 | Partly | Rate (1 unit/day) is implicit; fine is printed but **never stored** |
| R6 | Members can search books | `search_books()` lines 60–75: `LIKE` on title **or** author | Yes | No member check – anyone can search; case-insensitive (SQLite `LIKE`) |

All six requirements are covered by at least one characterization test.

## 1.2 Business rules (explicit and implicit)

| ID | Rule | Source |
|----|----|----|
| BR-01 | A borrower must exist in `members` | `borrow()` |
| BR-02 | Only members whose status is exactly `ACTIVE` may borrow | `borrow()` |
| BR-03 | A book must exist in `books` | `borrow()` |
| BR-04 | A book can be lent only when `available = 1`; lending sets it to `0` | `borrow()` |
| BR-05 | A member may hold at most 3 unreturned loans | `borrow()` |
| BR-06 | Due date = borrow date + 14 days | `borrow()` |
| BR-07 | The checks run in a fixed order: member exists → active → book exists → available → limit. The first failure decides the message | `borrow()` |
| BR-08 | A book can be returned only by the member holding an active loan for it | `return_book()` |
| BR-09 | Returning marks the loan `returned = 1` and the book `available = 1` | `return_book()` |
| BR-10 | Fine = number of whole days late × 1; no fine when on time | `return_book()` |
| BR-11 | Search matches any part of the title or author, case-insensitively | `search_books()` |
| BR-12 | On start-up the system creates its tables and seeds 2 members and 3 books | `setup()` |

## 1.3 Database schema

Three tables, no foreign keys, dates stored as ISO text, booleans as 0/1
integers (see `diagrams/02_legacy_schema.mmd`).

```mermaid
erDiagram
    MEMBERS { TEXT id PK
              TEXT name
              TEXT status }
    BOOKS   { INTEGER id PK
              TEXT title
              TEXT author
              INTEGER available }
    LOANS   { INTEGER id PK
              TEXT member_id
              INTEGER book_id
              TEXT borrow_date
              TEXT due_date
              INTEGER returned }
    MEMBERS ||..o{ LOANS : "implied only"
    BOOKS   ||..o{ LOANS : "implied only"
```

## 1.4 Current architecture

The system is a single procedural module with no layers: every operation
mixes **presentation** (`print`/`input`), **business rules** and **data
access** (raw SQL). See `diagrams/01_legacy_architecture.mmd`.

```mermaid
flowchart TB
    U([User at console]) --> MAIN["main() – menu loop"]
    MAIN --> SETUP["setup()"] & SEARCH["search_books()"] & BORROW["borrow()"] & RETURN["return_book()"]
    SETUP & SEARCH & BORROW & RETURN -- "raw SQL" --> DB[(library.db)]
```

## 1.5 Module / function responsibility table

| Function | Responsibilities | Layer(s) mixed | Tables | LOC | CC |
|----|----|----|----|----|----|
| `setup()` | Open connection, create schema, seed data | Data + configuration | all (create/insert) | 55 | 1 |
| `search_books()` | Query books, format and print results | Data + UI | books (R) | 16 | 2 |
| `borrow()` | Validate member, book, availability, limit; compute due date; create loan; update book; print | Data + logic + UI | members (R), books (R/W), loans (R/W) | 67 | 6 |
| `return_book()` | Find loan, compute fine, close loan, free book; print | Data + logic + UI | loans (R/W), books (W) | 39 | 4 |
| `main()` | Menu, read and convert input, dispatch, close DB | UI + control | – | 31 | 6 |

## 1.6 Dependency analysis

**Call graph and table access** (`diagrams/03_legacy_dependencies.mmd`):

```mermaid
flowchart LR
    MAIN[main] --> SETUP[setup] & SEARCH[search_books] & BORROW[borrow] & RETURN[return_book]
    SEARCH -- R --> B[(books)]
    BORROW -- R --> M[(members)]
    BORROW -- R/W --> B
    BORROW -- R/W --> L[(loans)]
    RETURN -- R/W --> L
    RETURN -- W --> B
```

**Function × table matrix (C = create, R = read, W = write)**

| | members | books | loans |
|---|---|---|---|
| setup | C, W | C, W | C |
| search_books | | R | |
| borrow | R | R, W | R, W |
| return_book | | W | R, W |

**External dependencies**: `sqlite3` (4 of 5 functions), `datetime`
(`borrow`, `return_book`), console I/O (`print` in 4 functions, `input` in
`main`), and the global constant `DB`.

**Findings**
* 4 of 5 functions (80 %) depend directly on the database; 17 SQL statements
  are embedded in business code. Any change to the database touches almost
  the whole program (this is the root cause of MR-02's large impact).
* The `books.available` column is read and written by two different
  functions; any change to how availability works (MR-01) ripples into
  `borrow()`, `return_book()` and `search_books()`.
* Functions communicate through positional tuples (`member[1]`, `loan[0]`),
  so they depend on the exact column order of every `SELECT`.
* Control/data flow of `borrow()`: `diagrams/04_legacy_borrow_sequence.mmd`.

## 1.7 Code smells

| # | Smell | Location | Evidence | Fixed in |
|---|----|----|----|----|
| S1 | Long Method | `borrow()` | 67 lines, 5 SQL statements, 5 exits, 4 responsibilities | Phase 3 (R1) |
| S2 | Mixed responsibilities (no separation of concerns) | `search_books`, `borrow`, `return_book` | UI, rules and SQL in one function | Phase 3 (R3) |
| S3 | Direct database access / shotgun surgery | 4 of 5 functions | 17 raw SQL strings; a DB change edits every function | Phase 2 (MR-02) |
| S4 | Magic numbers and strings | `borrow`, `return_book` | `3`, `14`, `"ACTIVE"`, fine rate `1`, flags `0/1` | Phase 3 (R2) |
| S5 | Primitive obsession | everywhere | tuples indexed by position, status as string, dates as text, booleans as ints | Phase 2 (models) + Phase 3 (R2) |
| S6 | Duplicated code | `borrow`, `return_book` | same cursor → execute → fetch → `if not` → print → return pattern | Phase 2 (repositories) |
| S7 | Hard-coded configuration and seed data | `setup()`, `DB` | DB file name and seed rows inside code | Phase 2 (MR-02) |
| S8 | No transaction safety | `borrow`, `return_book` | INSERT and UPDATE committed without rollback on error | Phase 2 (MR-02) |
| S9 | Lost data | `return_book()` | fine printed, never stored | Phase 2 (MR-01 schema) |
| S10 | Missing input validation | `main()` | `int(input())` crashes on non-numeric input | Phase 3 (R3) |
| S11 | Weak data integrity | schema | no foreign keys, no constraints | Phase 2 (MR-02) |

## 1.8 Defects recorded

Pinned by `tests/test_legacy_defects.py`:
1. The menu crashes with `ValueError` when a book id is not a number.
2. The fine is printed but never saved.
3. `loans` accepts rows referring to members/books that do not exist.

(The `if name == "main"` line and missing indentation in the supplied text
were copy/paste artefacts; they were restored in commit 01.)

## 1.9 Baseline metrics (input to Phase 5)

| Metric | Legacy value |
|---|---|
| LOC (physical / source) | 214 / 170 |
| Functions / classes | 5 / 0 |
| Cyclomatic complexity: total / average / max | 19 / 3.8 / 6 (`borrow`, `main`) |
| Modules importing a DB library | 1 of 1 |
| Functions with direct DB access | 4 of 5 |
| Embedded SQL statements | 17 |
| Code smells identified | 11 |

## 1.10 Decision (CLO 2.1)

The system is small, its rules are correct and it is fully covered by
characterization tests, but its structure blocks change. **Decision:
re-engineer** (keep the behaviour, restructure the design) rather than scrap
or replace it.
