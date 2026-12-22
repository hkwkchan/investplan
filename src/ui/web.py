"""Interactive interface for deterministic investment projections."""

import pandas as pd
import streamlit as st
from ui.charts import _format_amount, _render_dca_chart, _render_withdrawal_chart

from investplan import (
    DCARequest,
    WithdrawalAnnualResult,
    WithdrawalRequest,
    project_dca,
    project_withdrawal,
)


def _format_withdrawal(annual: WithdrawalAnnualResult) -> str:
    withdrawal = _format_amount(annual.withdrawal)
    if annual.withdrawal < annual.requested_withdrawal:
        remaining = annual.requested_withdrawal - annual.withdrawal
        return f"{withdrawal} ({_format_amount(remaining)} remaining)"
    return withdrawal


def _render_dca() -> None:
    st.subheader("Dollar-cost averaging projection")
    st.caption(
        "A constant-return projection, not a forecast or historical "
        "backtest. Amounts are nominal and contributions are made at "
        "the end of each month."
    )

    inputs, results = st.columns([3, 7])
    with inputs:
        initial_investment = st.number_input(
            "Initial investment",
            min_value=0.0,
            max_value=1_000_000_000.0,
            value=10_000.0,
            step=1000.0,
        )
        recurring_contribution = st.number_input(
            "Monthly contribution",
            min_value=0.0,
            max_value=1_000_000_000.0,
            value=500.0,
            step=100.0,
        )
        duration_years = st.number_input(
            "Duration (years)", min_value=1, max_value=100, value=20, step=1
        )
        annual_return = st.number_input(
            "Annual return (%)",
            min_value=-100.0,
            max_value=100.0,
            value=7.0,
            step=0.5,
        )
        annual_inflation_rate = st.number_input(
            "Annual inflation (%)",
            min_value=-99.9,
            max_value=100.0,
            value=2.5,
            step=0.5,
        )
        inflation_adjust_contributions = st.checkbox(
            "Adjust contributions for inflation each year", value=False
        )
    try:
        result = project_dca(
            DCARequest(
                duration_years=duration_years,
                annual_return=annual_return / 100,
                recurring_contribution=recurring_contribution,
                initial_investment=initial_investment,
                annual_inflation_rate=annual_inflation_rate / 100,
                inflation_adjust_contributions=inflation_adjust_contributions,
            )
        )
    except (ValueError, OverflowError) as error:
        results.error(f"Could not calculate the projection: {error}")
        return

    balance, invested, gain = results.columns(3)
    balance.metric(
        "Ending balance",
        _format_amount(result.ending_balance),
        delta=(
            f"Present Value: "
            f"{_format_amount(result.ending_balance_pv)}"
        ),
        delta_color="off",
    )
    invested.metric("Total invested", _format_amount(result.total_invested))
    gain.metric(
        "Investment gain / loss",
        _format_amount(result.ending_balance - result.total_invested),
    )

    _render_dca_chart(
        result,
        {"initial_investment": initial_investment},
        container=results,
    )


def _render_withdrawal() -> None:
    st.subheader("Retirement withdrawal projection")
    st.caption(
        "Constant annual bond and index returns are repeated each year. "
        "This deterministic projection does not model market volatility."
    )

    inputs, results = st.columns([3, 7])
    with inputs:
        initial_balance = st.number_input(
            "Initial portfolio balance",
            min_value=0.0,
            max_value=1_000_000_000.0,
            value=1_000_000.0,
            step=10_000.0,
            key="withdrawal_initial_balance",
        )
        duration_years = st.number_input(
            "Withdrawal duration (years)",
            min_value=1,
            max_value=100,
            value=30,
            step=1,
            key="withdrawal_duration_years",
        )
        withdrawal_rate_hint = st.session_state.get("withdrawal_rate", 4.0)
        annual_withdrawal_rate = st.number_input(
            (
                "Withdrawal rate (%) "
                f"(~{_format_amount(initial_balance * withdrawal_rate_hint / 100 / 12)}/month)"
            ),
            min_value=0.0,
            max_value=100.0,
            value=4.0,
            step=0.25,
            key="withdrawal_rate",
        )
        bonds_percent = st.slider(
            "Initial bonds allocation (%)",
            min_value=0,
            max_value=100,
            value=40,
            key="withdrawal_bonds_percent",
        )
        annual_bond_return = st.number_input(
            "Annual bond return (%)",
            min_value=-100.0,
            max_value=100.0,
            value=3.8,
            step=0.5,
            key="withdrawal_bond_return",
        )
        annual_index_return = st.number_input(
            "Annual index return (%)",
            min_value=-100.0,
            max_value=100.0,
            value=7.0,
            step=0.5,
            key="withdrawal_index_return",
        )
        annual_inflation_rate = st.number_input(
            "Annual inflation (%)",
            min_value=-99.9,
            max_value=100.0,
            value=2.5,
            step=0.5,
            key="withdrawal_inflation",
        )
        withdrawal_order_label = st.selectbox(
            "Withdrawal order",
            ("Proportional", "Bond-first"),
            help=(
                "Proportional takes money from both holdings in proportion "
                "to their current balances. Bond-first uses bonds before "
                "withdrawing from the index holding."
            ),
            key="withdrawal_order",
        )
    withdrawal_order = (
        "bond_first"
        if withdrawal_order_label == "Bond-first"
        else "proportional"
    )
    try:
        result = project_withdrawal(
            WithdrawalRequest(
                initial_balance=initial_balance,
                annual_withdrawal_rate=annual_withdrawal_rate / 100,
                duration_years=duration_years,
                annual_bond_return=annual_bond_return / 100,
                annual_index_return=annual_index_return / 100,
                bonds_to_index_ratio=(
                    bonds_percent / 100,
                    (100 - bonds_percent) / 100,
                ),
                annual_inflation_rate=annual_inflation_rate / 100,
                withdrawal_order=withdrawal_order,
            )
        )
    except (ValueError, OverflowError) as error:
        results.error(
            f"Could not calculate the withdrawal projection: {error}")
        return

    ending, withdrawn = results.columns(2)
    ending.metric(
        "Ending balance",
        _format_amount(result.ending_balance),
        delta=(
            f"Present Value: "
            f"{_format_amount(result.ending_balance_pv)}"
        ),
        delta_color="off",
    )
    withdrawn.metric("Total withdrawn", _format_amount(result.total_withdrawn))
    if result.success:
        results.success("All planned withdrawals were funded.")
    else:
        results.warning(
            f"The portfolio cannot fund the planned withdrawal in year "
            f"{result.annual_results[-1].year}; the balance is zero."
        )

    _render_withdrawal_chart(
        result,
        {
            "initial_balance": initial_balance,
            "bond_weight": bonds_percent / 100,
            "index_weight": (100 - bonds_percent) / 100,
        },
        container=results,
    )
    withdrawal_table = pd.DataFrame(
        [
            {
                "Year": annual.year,
                "Beginning balance": _format_amount(annual.beginning_balance),
                "Withdrawal": _format_withdrawal(annual),
                "Bonds balance": _format_amount(annual.bonds_balance),
                "Index balance": _format_amount(annual.index_balance),
                "Ending balance": _format_amount(annual.ending_balance),
            }
            for annual in result.annual_results
        ]
    )
    withdrawal_table = withdrawal_table.style.apply(
        lambda column: [
            "color: #d62728"
            if annual.withdrawal < annual.requested_withdrawal
            else ""
            for annual in result.annual_results
        ],
        subset=["Withdrawal"],
        axis=0,
    )
    withdrawal_table = withdrawal_table.hide(axis="index")
    results.dataframe(withdrawal_table)


st.set_page_config(
    page_title="Investment projections",
    page_icon="assets/investplan-icon.svg",
    layout="wide",
)
st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.5rem;
    }
    [data-testid="stAppViewContainer"] h1 {
        margin-top: 0;
        padding-top: 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)
st.title("Investment projections")
dca_tab, withdrawal_tab = st.tabs(["DCA", "Withdrawal"])

with dca_tab:
    _render_dca()

with withdrawal_tab:
    _render_withdrawal()
