# investplan

`investplan` provides a deterministic DCA projection API. Create a typed
`DCARequest` and pass it to `project_dca`; the result includes the nominal
ending balance, total invested, and recurring contributions.

```python
from investplan import DCARequest, project_dca

result = project_dca(
    DCARequest(
        duration_years=20,
        annual_return=0.07,
        recurring_contribution=500,
        initial_investment=10_000,
        annual_inflation_rate=0.025,
        inflation_adjust_contributions=True,
    )
)

for yearly_result in result.annual_results:
    print(
        yearly_result.year,
        yearly_result.total_invested,
        yearly_result.ending_balance,
        yearly_result.investment_gain,
    )
```

Rates are decimal effective annual rates. Contributions are invested at the end
of each month; the initial investment is invested at the start. This is a
monthly, constant-return projection, not a historical backtest or a forecast.

## Withdrawal projections

`WithdrawalRequest` uses one constant annual return for bonds and one for the
index throughout the requested duration. The `bonds_to_index_ratio` is ordered
as `(bonds, index)`, expressed as decimals, and determines the initial
allocation; holdings drift afterward. Returns are applied before year-end
withdrawals. Spending is based on the initial balance and withdrawal rate,
with optional inflation increases.
The withdrawal order can be proportional or bond-first. If a planned withdrawal
cannot be fully funded, the remaining balance is withdrawn and the projection
stops in that year. The result has `success=False`, and its last annual result
identifies the first year that could not be fully funded. An exactly funded
final withdrawal is successful even if it leaves a zero balance. Constant
returns simplify the projection and do not model volatility or sequence risk.

```python
from investplan import WithdrawalRequest, project_withdrawal

result = project_withdrawal(
    WithdrawalRequest(
        initial_balance=1_000_000,
        annual_withdrawal_rate=0.04,
        duration_years=30,
        annual_bond_return=0.03,
        annual_index_return=0.08,
        bonds_to_index_ratio=(0.4, 0.6),
        withdrawal_order="bond_first",
    )
)
```

## Tests

Install development tools with `uv sync --extra dev`. The VS Code workspace uses the `ms-python.autopep8` formatter and formats
Python files on save with a 120-character line limit.

CI checks PEP 8 formatting for `src` and `tests` before running the test suite.

Run all unit and UI tests with:

```sh
uv run --extra ui python -m unittest discover -s tests -p "test_*.py"
```

Run the interactive DCA and withdrawal projections with:

```sh
uv run --extra ui streamlit run src/ui/app.py
```

Both projections appear immediately and update whenever an input changes.
UI result values use two decimal places, with `K`, `M`, and `B` suffixes for
large amounts.
