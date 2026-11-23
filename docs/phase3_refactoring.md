# Phase 3 – Refactoring

Goal: make the code, starting with `borrow()`, easy to maintain **without
changing externally observable behaviour** (the same menu, prompts,
messages, return values and data effects).

**Safety net.** Before refactoring we already had 19 characterization tests
(commit 01) that pin the legacy behaviour. They were run after every step
and pass, unchanged, on the refactored code with both storage
implementations. Refactorings follow Fowler's catalogue (*Refactoring*,
2nd ed., 2018).

Starting point: the code after the maintenance requests (commit 03),
`lms/library.py` – still the legacy structure (data access was already
moved to repositories by MR-02).

| # | Refactoring (Fowler name) | Smell removed | Where |
|---|---|---|---|
| R1 | Extract Function / Decompose Conditional | S1 Long Method | `borrow()` → `LibraryService` steps |
| R2 | Replace Magic Literal + Introduce Parameter Object | S4 Magic numbers, S5 Primitive obsession | `lms/policy.py` |
| R3 | Separate Query from Presentation (Extract Class) + input validation | S2 Mixed responsibilities, S10 Missing validation | `lms/services.py` ↔ `lms/cli.py` |
| R4 | Combine Functions into Class + inject dependencies | hidden globals (`datetime.now`, module-level `db`), untestable time logic | `LibraryService(db, policy, clock)` |

---

## R1 – Decompose the long `borrow()` method (required)

**Problem.** `borrow()` did five things in one 39-line block (67 lines in
the original legacy version): check the member, check the book, check the
limit, create the loan, and print the outcome. Each new rule would make it
longer.

**Before** (commit 03, `lms/library.py`):
```python
def borrow(db, member_id, book_id):
    with db.transaction():
        member = db.members.find(member_id)
        if not member:
            print("Member not found"); return False
        if member.status != "ACTIVE":
            print("Member is not active"); return False
        book = db.books.find(book_id)
        if not book:
            print("Book not found"); return False
        copy = db.books.find_available_copy(book_id)
        if copy is None:
            print("Book is unavailable"); return False
        if db.loans.count_active(member_id) >= 3:
            print("Borrowing limit reached"); return False
        today = datetime.now()
        due = today + timedelta(days=14)
        db.loans.add(Loan(None, member_id, copy.id, today, due))
        copy.available = False
        db.books.save_copy(copy)
    print("Book borrowed. Due:", due.date())
    return True
```

**After** (`lms/services.py`):
```python
def borrow(self, member_id, book_id):
    with self.db.transaction():
        error = self._borrowing_error(member_id, book_id)
        if error:
            return Result.failure(error)
        loan = self._lend_available_copy(member_id, book_id)
    return Result(True, f"Book borrowed. Due: {loan.due_date.date()}")

def _borrowing_error(self, member_id, book_id):
    """First broken rule, checked in the legacy order (BR-07)."""
    return (self._member_error(member_id)
            or self._book_error(book_id)
            or self._limit_error(member_id))
```
`_member_error`, `_book_error` and `_limit_error` each check one rule and
return its message, or `None`. `_lend_available_copy` creates the loan.

**Behaviour preserved.** The `or` chain stops at the first error, so the
checks keep the legacy order (tests `test_member_is_checked_before_book`,
`test_availability_is_checked_before_limit`).

| `borrow()` | LOC | CC | SQL | prints |
|---|---|---|---|---|
| Legacy (commit 01) | 67 | 6 | 5 | yes |
| After MR-02 (commit 03) | 39 | 6 | 0 | yes |
| Refactored (commit 04) | 7 | 2 | 0 | no |

![borrow() before and after](diagrams/08_borrow_before_after.png)

(editable source: `diagrams/08_borrow_before_after.drawio`)

---

## R2 – Replace magic numbers and strings with a named policy

**Problem.** The business rules were hidden as literals: `3`, `14`, the
implicit fine rate `1`, and the string `"ACTIVE"` – a typo would silently
break a rule, and the meaning of `3` must be guessed.

**Change.** `lms/policy.py` introduces `MemberStatus.ACTIVE` and an
immutable parameter object:
```python
@dataclass(frozen=True)
class LoanPolicy:
    max_active_loans: int = 3
    loan_period_days: int = 14
    fine_per_day: int = 1
    def due_date(self, borrowed): ...
    def fine_for(self, due, returned): ...
```
The due-date and fine calculations moved here too (they were duplicated
inline before). Defaults equal the original rules, so behaviour is
unchanged; a different policy can be passed in without editing code – the
basis of reuse in Phase 4.

---

## R3 – Separate business logic from presentation

**Problem.** Every business function printed its own messages, so the rules
could not be reused (e.g. by a web or mobile front end) or tested without
capturing console output. The menu also crashed on a non-numeric book id.

**Change.**
* `LibraryService` (business layer) returns `Result(ok, message, fine)`
  objects and `BookAvailability` objects; it never prints or reads input.
* `ConsoleUI` (`lms/cli.py`, presentation layer) owns the menu, input
  reading and all printing. It prints exactly the legacy texts.
* `ConsoleUI._read_book_id()` validates numeric input and shows
  "Book ID must be a number" instead of crashing (legacy defect 1).

**Behaviour preserved.** All 19 behaviour tests now go through `ConsoleUI`
and see identical output. The only visible change made by the refactoring
is the fixed crash. (The copy counts in search results and menu option 5
were added earlier, on purpose, by MR-01.)

---

## R4 – Gather the functions into a class with injected dependencies

**Problem.** Module-level functions received the database as a parameter
and silently called `datetime.now()`. Time-dependent rules (due date, fine)
could only be tested by editing dates in the database.

**Change.** `LibraryService(db, policy=LIBRARY_POLICY, clock=datetime.now)`
receives everything it needs. `main.py` wires the layers together: storage
→ service → console UI. Tests pass a fake clock and check exact fines
(`tests/test_refactoring.py::test_fine_with_injected_clock_is_exact`).

---

## Verification

| Check | Result |
|---|---|
| Behaviour tests (19) on legacy / new-SQLite / new-JSON | all pass (57) |
| MR-01 and MR-02 tests | all pass (25) |
| New refactoring tests (`tests/test_refactoring.py`) | all pass (10) |
| Total | 95 tests pass |

![Final layered architecture](diagrams/07_final_architecture.png)

(editable source: `diagrams/07_final_architecture.drawio`)
