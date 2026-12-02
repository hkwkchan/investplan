"""Interactive interface for deterministic investment projections."""

import plotly.graph_objects as go
import pandas as pd
import streamlit as st

from investplan import (
    DCARequest,
    WithdrawalAnnualResult,
    WithdrawalRequest,
    project_dca,
    project_withdrawal,
)


def _format_amount(amount: float) -> str:
    magnitude = abs(amount)
    if magnitude >= 999_995_000:
        return f"{amount / 1_000_000_000:,.2f}B"
    if magnitude >= 999_995:
        return f"{amount / 1_000_000:,.2f}M"
    if magnitude >= 999.995:
        return f"{amount / 1_000:,.2f}K"
    return f"{amount:,.2f}"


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
    balance.metric("Ending balance", _format_amount(result.ending_balance))
    invested.metric("Total invested", _format_amount(result.total_invested))
    gain.metric(
        "Investment gain / loss",
        _format_amount(result.ending_balance - result.total_invested),
    )

    years = [0, *(annual.year for annual in result.annual_results)]
    balance_values = [
        initial_investment,
        *(annual.ending_balance for annual in result.annual_results),
    ]
    invested_values = [
        initial_investment,
        *(annual.total_invested for annual in result.annual_results),
    ]
    figure = go.Figure()
    figure.add_scatter(
        x=years,
        y=balance_values,
        customdata=[[_format_amount(value)] for value in balance_values],
        name="Ending balance",
        mode="lines",
        hovertemplate=(
            "Year %{x}<br>%{customdata[0]}"
            "<extra>%{fullData.name}</extra>"
        ),
    )
    figure.add_scatter(
        x=years,
        y=invested_values,
        customdata=[[_format_amount(value)] for value in invested_values],
        name="Total invested",
        mode="lines",
        hovertemplate=(
            "Year %{x}<br>%{customdata[0]}"
            "<extra>%{fullData.name}</extra>"
        ),
    )
    figure.update_layout(
        title="Projection over time",
        xaxis_title="Year",
        yaxis_title="Nominal amount",
        hovermode="x unified",
    )
    figure.update_yaxes(tickformat=".3s")
    results.plotly_chart(figure)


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
        annual_withdrawal_rate = st.number_input(
            "Initial withdrawal rate (%)",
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
    ending.metric("Ending balance", _format_amount(result.ending_balance))
    withdrawn.metric("Total withdrawn", _format_amount(result.total_withdrawn))
    if result.success:
        results.success("All planned withdrawals were funded.")
    else:
        results.warning(
            f"The portfolio cannot fund the planned withdrawal in year "
            f"{result.annual_results[-1].year}; the balance is zero."
        )

    years = [0, *(annual.year for annual in result.annual_results)]
    initial_bonds = initial_balance * bonds_percent / 100
    initial_index = initial_balance - initial_bonds
    bond_values = [
        initial_bonds,
        *(annual.bonds_balance for annual in result.annual_results),
    ]
    index_values = [
        initial_index,
        *(annual.index_balance for annual in result.annual_results),
    ]
    portfolio_values = [
        initial_balance,
        *(annual.ending_balance for annual in result.annual_results),
    ]
    figure = go.Figure()
    figure.add_scatter(
        x=years,
        y=bond_values,
        customdata=[[_format_amount(value)] for value in bond_values],
        name="Bonds",
        mode="lines",
        hovertemplate=(
            "Year %{x}<br>%{customdata[0]}"
            "<extra>%{fullData.name}</extra>"
        ),
    )
    figure.add_scatter(
        x=years,
        y=index_values,
        customdata=[[_format_amount(value)] for value in index_values],
        name="Index",
        mode="lines",
        hovertemplate=(
            "Year %{x}<br>%{customdata[0]}"
            "<extra>%{fullData.name}</extra>"
        ),
    )
    figure.add_scatter(
        x=years,
        y=portfolio_values,
        customdata=[[_format_amount(value)] for value in portfolio_values],
        name="Total portfolio",
        mode="lines",
        hovertemplate=(
            "Year %{x}<br>%{customdata[0]}"
            "<extra>%{fullData.name}</extra>"
        ),
    )
    figure.update_layout(
        title="Portfolio balances over time",
        xaxis_title="Year",
        yaxis_title="Nominal amount",
        hovermode="x unified",
    )
    figure.update_yaxes(tickformat=".3s")
    results.plotly_chart(figure)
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


st.set_page_config(page_title="Investment projections", layout="wide")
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
