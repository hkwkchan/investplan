"""Shared Plotly charts for investment projection interfaces."""

from dataclasses import asdict, is_dataclass
import json
from collections.abc import Mapping
from typing import Any

import plotly.graph_objects as go
import streamlit as st


def _format_amount(amount: float) -> str:
    magnitude = abs(amount)
    if magnitude >= 999_995_000:
        return f"{amount / 1_000_000_000:,.2f}B"
    if magnitude >= 999_995:
        return f"{amount / 1_000_000:,.2f}M"
    if magnitude >= 999.995:
        return f"{amount / 1_000:,.2f}K"
    return f"{amount:,.2f}"


def _to_dict(value: Any) -> dict[str, Any] | None:
    if isinstance(value, Mapping):
        return dict(value)
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return None
        return parsed if isinstance(parsed, dict) else None
    return None


def _plot(container: Any, figure: go.Figure) -> None:
    container.plotly_chart(figure, width='stretch')


def _render_dca_chart(
    result: Any,
    tool_input: Mapping[str, Any],
    container: Any = None,
) -> None:
    result_dict = _to_dict(result)
    if result_dict is None:
        return

    annual_results = result_dict.get("annual_results", [])
    if not isinstance(annual_results, (list, tuple)):
        return

    initial_investment = float(tool_input.get("initial_investment", 0.0))
    years = [0, *(annual["year"] for annual in annual_results)]
    balance_values = [
        initial_investment,
        *(annual["ending_balance"] for annual in annual_results),
    ]
    invested_values = [
        initial_investment,
        *(annual["total_invested"] for annual in annual_results),
    ]

    figure = go.Figure()
    figure.add_scatter(
        x=years,
        y=balance_values,
        customdata=[[_format_amount(value)] for value in balance_values],
        name="Ending balance",
        mode="lines",
        hovertemplate="Year %{x}<br>%{customdata[0]}<extra>%{fullData.name}</extra>",
    )
    figure.add_scatter(
        x=years,
        y=invested_values,
        customdata=[[_format_amount(value)] for value in invested_values],
        name="Total invested",
        mode="lines",
        hovertemplate="Year %{x}<br>%{customdata[0]}<extra>%{fullData.name}</extra>",
    )
    figure.update_layout(
        title="DCA projection",
        xaxis_title="Year",
        yaxis_title="Nominal amount",
        hovermode="x unified",
        margin={"l": 40, "r": 20, "t": 50, "b": 40},
    )
    figure.update_yaxes(tickformat=".3s")
    _plot(st if container is None else container, figure)


def _render_withdrawal_chart(
    result: Any,
    tool_input: Mapping[str, Any],
    container: Any = None,
) -> None:
    result_dict = _to_dict(result)
    if result_dict is None:
        return

    annual_results = result_dict.get("annual_results", [])
    if not isinstance(annual_results, (list, tuple)):
        return

    initial_balance = float(tool_input.get("initial_balance", 0.0))
    bond_weight = float(tool_input.get("bond_weight", 0.4))
    index_weight = float(tool_input.get("index_weight", 0.6))
    allocation_total = bond_weight + index_weight
    if allocation_total > 0:
        initial_bonds = initial_balance * bond_weight / allocation_total
    else:
        initial_bonds = 0.0
    initial_index = initial_balance - initial_bonds

    years = [0, *(annual["year"] for annual in annual_results)]
    bond_values = [
        initial_bonds,
        *(annual["bonds_balance"] for annual in annual_results),
    ]
    index_values = [
        initial_index,
        *(annual["index_balance"] for annual in annual_results),
    ]
    portfolio_values = [
        initial_balance,
        *(annual["ending_balance"] for annual in annual_results),
    ]

    figure = go.Figure()
    for name, values in (
        ("Bonds", bond_values),
        ("Index", index_values),
        ("Total portfolio", portfolio_values),
    ):
        figure.add_scatter(
            x=years,
            y=values,
            customdata=[[_format_amount(value)] for value in values],
            name=name,
            mode="lines",
            hovertemplate="Year %{x}<br>%{customdata[0]}<extra>%{fullData.name}</extra>",
        )
    figure.update_layout(
        title="Portfolio balances",
        xaxis_title="Year",
        yaxis_title="Nominal amount",
        hovermode="x unified",
        margin={"l": 40, "r": 20, "t": 50, "b": 40},
    )
    figure.update_yaxes(tickformat=".3s")
    _plot(st if container is None else container, figure)
