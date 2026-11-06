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
