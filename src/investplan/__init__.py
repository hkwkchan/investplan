from investplan.dca import (
    DCAAnnualResult,
    DCARequest,
    DCAResult,
    project_dca,
)
from investplan.withdrawal import (
    WithdrawalAnnualResult,
    WithdrawalRequest,
    WithdrawalResult,
    project_withdrawal,
)


def main() -> None:
    print("Hello from investplan!")


__all__ = [
    "DCAAnnualResult",
    "DCARequest",
    "DCAResult",
    "WithdrawalAnnualResult",
    "WithdrawalRequest",
    "WithdrawalResult",
    "main",
    "project_dca",
    "project_withdrawal",
]
