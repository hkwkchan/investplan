"""Deterministic retirement-withdrawal projections."""

from dataclasses import dataclass
from math import isfinite
from typing import Literal

__all__ = [
    "WithdrawalAnnualResult",
    "WithdrawalRequest",
    "WithdrawalResult",
    "project_withdrawal",
]


@dataclass(frozen=True)
class WithdrawalRequest:
    """Inputs for an annual withdrawal projection.

    Returns are effective annual rates expressed as decimals and are held
    constant for ``duration_years``. ``bonds_to_index_ratio`` is ordered as
    (bonds, index), expressed as decimals, and sets the initial allocation;
    holdings drift afterward.
    """

    initial_balance: float
    annual_withdrawal_rate: float
    duration_years: int
    annual_bond_return: float
    annual_index_return: float
    bonds_to_index_ratio: tuple[float, float] = (0.4, 0.6)
    annual_inflation_rate: float = 0.0
    withdrawal_order: Literal["proportional", "bond_first"] = "proportional"

    def __post_init__(self) -> None:
        numeric_values = {
            "initial_balance": self.initial_balance,
            "annual_withdrawal_rate": self.annual_withdrawal_rate,
            "annual_bond_return": self.annual_bond_return,
            "annual_index_return": self.annual_index_return,
            "annual_inflation_rate": self.annual_inflation_rate,
        }
        for name, value in numeric_values.items():
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(value)
            ):
                raise ValueError(f"{name} must be a finite number")

        if self.initial_balance < 0:
            raise ValueError("initial_balance must be non-negative")
        if (
            isinstance(self.duration_years, bool)
            or not isinstance(self.duration_years, int)
            or self.duration_years <= 0
        ):
            raise ValueError("duration_years must be a positive integer")
        if self.annual_withdrawal_rate < 0:
            raise ValueError("annual_withdrawal_rate must be non-negative")
        if self.annual_bond_return < -1:
            raise ValueError("annual_bond_return must be at least -1")
        if self.annual_index_return < -1:
            raise ValueError("annual_index_return must be at least -1")
        if self.annual_inflation_rate <= -1:
            raise ValueError("annual_inflation_rate must be greater than -1")
        if self.withdrawal_order not in ("proportional", "bond_first"):
            raise ValueError(
                "withdrawal_order must be 'proportional' or 'bond_first'"
            )

        if (
            not isinstance(self.bonds_to_index_ratio, tuple)
            or len(self.bonds_to_index_ratio) != 2
        ):
            raise ValueError(
                "bonds_to_index_ratio must be a (bonds, index) pair")
        for value in self.bonds_to_index_ratio:
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(value)
                or value < 0
            ):
                raise ValueError(
                    "bonds_to_index_ratio values must be finite "
                    "and non-negative"
                )
        if sum(self.bonds_to_index_ratio) <= 0:
            raise ValueError("bonds_to_index_ratio must have a positive total")


@dataclass(frozen=True)
class WithdrawalAnnualResult:
    """Portfolio and spending results at the end of one year."""

    year: int
    beginning_balance: float
    requested_withdrawal: float
    withdrawal: float
    bonds_balance: float
    index_balance: float
    ending_balance: float
    investment_return: float
    ending_balance_pv: float = 0.0


@dataclass(frozen=True)
class WithdrawalResult:
    """Summary and annual results for a withdrawal projection."""

    total_withdrawn: float
    ending_balance: float
    success: bool
    annual_results: tuple[WithdrawalAnnualResult, ...]
    ending_balance_pv: float = 0.0


def project_withdrawal(request: WithdrawalRequest) -> WithdrawalResult:
    """Project annual withdrawals using a constant return for each asset class.

    The planned withdrawal is taken at the beginning of each year. The
    remaining balance then grows at the asset-class returns for the year.
    Fixed spending is based on the initial balance and withdrawal rate, then
    adjusted each year when annual inflation is non-zero. If a withdrawal
    cannot be fully funded, the available balance is withdrawn and the
    projection stops in that year.
    """
    bond_weight, index_weight = request.bonds_to_index_ratio
    ratio_total = bond_weight + index_weight
    bonds_balance = request.initial_balance * bond_weight / ratio_total
    index_balance = request.initial_balance * index_weight / ratio_total
    base_withdrawal = request.initial_balance * request.annual_withdrawal_rate
    planned_withdrawal = base_withdrawal
    total_withdrawn = 0.0
    annual_results: list[WithdrawalAnnualResult] = []

    for year in range(1, request.duration_years + 1):
        beginning_balance = bonds_balance + index_balance

        if year > 1 and request.annual_inflation_rate != 0:
            planned_withdrawal *= 1 + request.annual_inflation_rate

        actual_withdrawal = min(planned_withdrawal, beginning_balance)
        if actual_withdrawal == beginning_balance:
            bonds_balance = 0.0
            index_balance = 0.0
        elif request.withdrawal_order == "bond_first":
            bond_withdrawal = min(actual_withdrawal, bonds_balance)
            bonds_balance -= bond_withdrawal
            index_balance -= actual_withdrawal - bond_withdrawal
        elif beginning_balance > 0:
            bond_withdrawal = (
                actual_withdrawal * bonds_balance / beginning_balance
            )
            bonds_balance -= bond_withdrawal
            index_balance -= actual_withdrawal - bond_withdrawal

        post_withdrawal_balance = bonds_balance + index_balance
        bonds_balance *= 1 + request.annual_bond_return
        index_balance *= 1 + request.annual_index_return
        ending_balance = bonds_balance + index_balance
        if post_withdrawal_balance > 0:
            portfolio_return = ending_balance / post_withdrawal_balance - 1
        else:
            portfolio_return = 0.0

        total_withdrawn += actual_withdrawal
        annual_results.append(
            WithdrawalAnnualResult(
                year=year,
                beginning_balance=beginning_balance,
                requested_withdrawal=planned_withdrawal,
                withdrawal=actual_withdrawal,
                bonds_balance=bonds_balance,
                index_balance=index_balance,
                ending_balance=ending_balance,
                investment_return=portfolio_return,
                ending_balance_pv=(
                    ending_balance
                    / (1 + request.annual_inflation_rate) ** year
                ),
            )
        )
        if actual_withdrawal < planned_withdrawal:
            return WithdrawalResult(
                total_withdrawn=total_withdrawn,
                ending_balance=ending_balance,
                success=False,
                annual_results=tuple(annual_results),
                ending_balance_pv=(
                    ending_balance
                    / (1 + request.annual_inflation_rate) ** year
                ),
            )

    ending_year = len(annual_results)
    return WithdrawalResult(
        total_withdrawn=total_withdrawn,
        ending_balance=bonds_balance + index_balance,
        success=True,
        annual_results=tuple(annual_results),
        ending_balance_pv=(
            (bonds_balance + index_balance)
            / (1 + request.annual_inflation_rate) ** ending_year
        ),
    )
