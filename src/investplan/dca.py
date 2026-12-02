"""Deterministic dollar-cost-averaging projections."""

from dataclasses import dataclass
from math import isfinite
from typing import Final

PERIODS_PER_YEAR: Final = 12

__all__ = [
    "DCAAnnualResult",
    "DCARequest",
    "DCAResult",
    "project_dca",
]


@dataclass(frozen=True)
class DCARequest:
    """Inputs for a constant-return DCA projection.

    Rates are effective annual rates expressed as decimals (for example,
    ``0.07`` for 7%). Contributions are made at the end of each period.
    """

    duration_years: int
    annual_return: float = 0.07
    recurring_contribution: float = 0.0
    initial_investment: float = 0.0
    annual_inflation_rate: float = 0.0
    inflation_adjust_contributions: bool = False

    def __post_init__(self) -> None:
        if (
            isinstance(self.duration_years, bool)
            or not isinstance(self.duration_years, int)
            or self.duration_years <= 0
        ):
            raise ValueError("duration_years must be a positive integer")

        numeric_values = {
            "initial_investment": self.initial_investment,
            "recurring_contribution": self.recurring_contribution,
            "annual_return": self.annual_return,
            "annual_inflation_rate": self.annual_inflation_rate,
        }
        for name, value in numeric_values.items():
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(value)
            ):
                raise ValueError(f"{name} must be a finite number")

        if self.initial_investment < 0:
            raise ValueError("initial_investment must be non-negative")
        if self.recurring_contribution < 0:
            raise ValueError("recurring_contribution must be non-negative")
        if self.annual_return < -1:
            raise ValueError("annual_return must be at least -1")
        if self.annual_inflation_rate <= -1:
            raise ValueError("annual_inflation_rate must be greater than -1")
        if not isinstance(self.inflation_adjust_contributions, bool):
            raise ValueError("inflation_adjust_contributions must be a bool")


@dataclass(frozen=True)
class DCAAnnualResult:
    """Cumulative DCA projection results at the end of one year."""

    year: int
    total_invested: float
    ending_balance: float
    investment_gain: float
    ending_balance_pv: float = 0.0


@dataclass(frozen=True)
class DCAResult:
    """Results for a DCA projection."""

    total_invested: float
    recurring_contributions: float
    ending_balance: float
    annual_results: tuple[DCAAnnualResult, ...]
    ending_balance_pv: float = 0.0


def project_dca(request: DCARequest) -> DCAResult:
    """Project recurring and lump-sum investments under constant annual rates.

    Recurring contributions are added at period end; when inflation
    adjustment is enabled, their nominal amount increases at each year
    boundary.
    """
    total_periods = request.duration_years * PERIODS_PER_YEAR
    period_return = (1 + request.annual_return) ** (1 / PERIODS_PER_YEAR) - 1

    balance = request.initial_investment
    recurring_contributions = 0.0
    total_invested = request.initial_investment
    annual_results: list[DCAAnnualResult] = []

    for period in range(total_periods):
        year_index = period // PERIODS_PER_YEAR
        contribution = request.recurring_contribution
        if request.inflation_adjust_contributions:
            contribution *= (1 + request.annual_inflation_rate) ** year_index

        balance = balance * (1 + period_return) + contribution
        recurring_contributions += contribution
        total_invested += contribution

        if (period + 1) % PERIODS_PER_YEAR == 0:
            annual_results.append(
                DCAAnnualResult(
                    year=year_index + 1,
                    total_invested=total_invested,
                    ending_balance=balance,
                    investment_gain=balance - total_invested,
                    ending_balance_pv=(
                        balance
                        / (1 + request.annual_inflation_rate) ** (year_index + 1)
                    ),
                )
            )

    return DCAResult(
        total_invested=total_invested,
        recurring_contributions=recurring_contributions,
        ending_balance=balance,
        annual_results=tuple(annual_results),
        ending_balance_pv=(
            balance
            / (1 + request.annual_inflation_rate) ** request.duration_years
        ),
    )
