# Phase 4 – Reuse & Domain Engineering

**Request.** The university wants an Equipment Borrowing System (EBS) for
laptops, projectors, cameras and laboratory instruments. Instead of writing
a second system from scratch, we analyse what it shares with the Library
Management System (LMS) and propose one reusable domain architecture for
both – a small **software product line**.

Method: domain analysis in the style of FODA (Feature-Oriented Domain
Analysis, Kang et al., 1990): list the features of both systems, classify
them as **common** (same in every product) or **variable** (differs between
products), mark each variable feature as *optional* or *alternative*, and
design **variation points** where products plug in their own behaviour.
Domain engineering then builds the reusable core once; application
engineering builds each product from it (Clements & Northrop, *Software
Product Lines*, 2002).

## 4.1 Common features

| # | Feature | LMS | EBS | Already in our code |
|---|---|---|---|---|
| C1 | Register borrowers with a status; only *active* borrowers may borrow | members, `ACTIVE` | students/staff, `ACTIVE` | `Member`, `MemberStatus`, `_member_error` |
| C2 | Catalogue of resource **types** with individual physical **items** | book title → copies | equipment model → serial-numbered units | `Book` → `BookCopy` (thanks to MR-01) |
| C3 | Search the catalogue | title/author | name/category | `search()` |
| C4 | Borrow an available item, subject to a per-borrower limit | yes | yes | `borrow()`, `_book_error`, `_limit_error` |
| C5 | Due date computed from a loan period | yes | yes | `LoanPolicy.due_date` |
| C6 | Return an item; fine for late returns | yes | yes | `return_book()`, `LoanPolicy.fine_for` |
| C7 | Loan history kept (date, return date, fine) | yes | yes | `Loan` |
| C8 | Transactions; replaceable storage | yes | yes | `Database.transaction`, repositories (MR-02) |
| C9 | User interface separated from rules | yes | yes | `ConsoleUI` vs `LibraryService` (R3) |

## 4.2 Variable features

| # | Feature | LMS | EBS | Kind | Variation mechanism |
|---|---|---|---|---|---|
| V1 | Borrowing limit | 3 books in total | e.g. 1 per category (one laptop, one camera) | parameter / alternative | `BorrowingPolicy` (Strategy) |
| V2 | Loan period | 14 days | hours to a few days, depends on category | parameter | `BorrowingPolicy.loan_period(type)` |
| V3 | Fine rule | 1 unit per day late | per hour late + damage fee | alternative | `BorrowingPolicy.fine(loan, returned, condition)` |
| V4 | Eligibility | active member | active **and** right role (staff for lab instruments) / safety training | optional rules | list of `EligibilityRule` objects |
| V5 | Approval before lending | no | supervisor approval for expensive instruments | optional | `ApprovalRule` (an eligibility rule) |
| V6 | Reservation in advance | no | book a projector for a lecture | optional | separate `ReservationService` module |
| V7 | Item attributes | title, author | category, brand, model, serial number, condition | alternative | `ResourceType` / `ResourceItem` with product-specific attributes |
| V8 | Return inspection | none | check condition and accessories, record damage | optional | `ReturnCheck` hook |
| V9 | Item out of service (repair) | no | yes | optional | item status value `IN_REPAIR` |
| V10 | Storage technology | SQLite / JSON | any | alternative | repository implementations (MR-02) |
| V11 | User interface | console | web or console | alternative | UI layer (R3) |

Feature model: `diagrams/09_feature_model.mmd`.

**Observation.** Roughly 9 of the 20 features are common, and every variable
feature can be expressed as a *value* or a *pluggable object* – none needs
the core algorithm to change. The two systems are therefore good candidates
for a shared core.

## 4.3 Proposed reusable domain architecture

```mermaid
flowchart TB
    subgraph APPS["Application engineering"]
        LMS["LMS product<br/>LibraryPolicy · ConsoleUI"]
        EBS["EBS product<br/>EquipmentPolicy · RoleRule · ApprovalRule · ConditionCheck"]
    end
    subgraph CORE["Domain engineering – Borrowing Core"]
        SVC["BorrowingService"] --> VP1{{"VP1 BorrowingPolicy"}} & VP2{{"VP2 EligibilityRules"}} & VP3{{"VP3 ReturnCheck"}}
        SVC --> REPO["Repository interfaces"] -.-> VP4{{"VP4 Storage"}}
        SVC -.-> MODEL["Borrower · ResourceType · ResourceItem · Loan"]
    end
    LMS --> CORE
    EBS --> CORE
```
(`diagrams/10_domain_architecture.mmd`)

**Borrowing Core (built once)**
* *Domain model* – `Borrower`, `ResourceType` (book title / equipment
  model), `ResourceItem` (book copy / equipment unit), `Loan`. These are our
  `Member`, `Book`, `BookCopy`, `Loan` with generic names.
* *BorrowingService* – the fixed algorithm we already have in
  `LibraryService`: check eligibility rules in order → find an available
  item → check the limit → create the loan; on return → run the return check
  → compute the fine → free the item.
* *Repository interfaces* and their storage implementations – reused
  unchanged from MR-02.

**Variation points (filled in by each product)**

| VP | Interface | LMS implementation | EBS implementation |
|---|---|---|---|
| VP1 | `BorrowingPolicy`: `max_loans(borrower, type)`, `loan_period(type)`, `fine(loan, returned_at)` | `LoanPolicy(3, 14 days, 1/day)` | `EquipmentPolicy`: 1 per category, 3 days (laptop) / 4 hours (projector), 5 per hour + damage fee |
| VP2 | `EligibilityRule.check(borrower, type) -> error or None` | `ActiveMemberRule` | `ActiveMemberRule`, `RoleRule("STAFF")` for lab instruments, `ApprovalRule` |
| VP3 | `ReturnCheck.inspect(item) -> condition` | `NoCheck` | `ConditionCheck` (records damage, may set `IN_REPAIR`) |
| VP4 | Repository implementations | SQLite or JSON | SQLite or JSON (or a server database) |

Design patterns used: **Strategy** (VP1, VP3), **Chain of Responsibility**
(VP2 – our `_borrowing_error` `or`-chain generalised into a list of rules),
**Repository** (VP4), and **Template Method** (the fixed algorithm in
`BorrowingService`).

## 4.4 How much of the current code is reusable?

| Module | Reuse in EBS | Note |
|---|---|---|
| `lms/storage/*` (base, SQLite, JSON) | as is, after renaming Book→ResourceType, BookCopy→ResourceItem | already technology-independent |
| `lms/models.py` | as is after renaming; EBS adds attributes | MR-01 already introduced the type/item split |
| `lms/policy.py` | interface reused; new `EquipmentPolicy` values | R2 made the rules a replaceable object |
| `lms/services.py` | the algorithm is reused; the three checks become pluggable rules | R1 already split it into rule-sized steps |
| `lms/cli.py` | pattern reused; texts differ | R3 separated it from the rules |
| `tests/test_behaviour.py` + drivers | the driver approach is reused for the EBS | |

In other words, the maintenance and refactoring work of Phases 2–3 is
exactly what makes this reuse possible: before them, the legacy script mixed
UI, rules and SQL, and had a one-copy-per-book assumption, so almost nothing
could have been reused.

## 4.5 Recommended next steps
1. Rename the domain classes to the generic names and move them into a
   `borrowing_core` package.
2. Turn the three `_..._error` methods into `EligibilityRule` objects passed
   to the service.
3. Extend `LoanPolicy` into the `BorrowingPolicy` interface.
4. Build the EBS as a second product on the core, with its own behaviour
   tests.
