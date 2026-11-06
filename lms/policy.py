"""Borrowing rules as named values (Refactoring R2).

Replaces the magic numbers and strings of the legacy code (`3`, `14`, the
implicit fine rate `1` and `"ACTIVE"`) with named constants grouped in one
parameter object. Changing a rule now means changing one value here.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta


class MemberStatus:
    """Allowed values of Member.status (stored as text, as before)."""
    ACTIVE = "ACTIVE"


@dataclass(frozen=True)
class LoanPolicy:
    max_active_loans: int = 3       # R2: maximum books per member
    loan_period_days: int = 14      # R4: normal borrowing period
    fine_per_day: int = 1           # R5: fine per whole day late

    def due_date(self, borrowed: datetime) -> datetime:
        return borrowed + timedelta(days=self.loan_period_days)

    def fine_for(self, due: datetime, returned: datetime) -> int:
        days_late = (returned - due).days
        return max(days_late, 0) * self.fine_per_day


LIBRARY_POLICY = LoanPolicy()
