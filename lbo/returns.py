"""
lbo/returns.py
==============
Sensitivity analysis on top of the core LBO model.

Two sensitivity tables are supported:
  1. Entry multiple (rows) vs Exit multiple (cols) — the classic PE sensitivity
  2. Senior leverage (rows) vs EBITDA growth (cols) — operational / capital structure sensitivity

Both return DataFrames where each cell is either IRR (as a decimal) or MOIC.
These feed directly into Plotly heatmaps in dashboard.py.
"""

from __future__ import annotations

from dataclasses import replace
from typing import List, Literal

import numpy as np
import pandas as pd

from .model import DealAssumptions, run_lbo


MetricType = Literal["irr", "moic"]


def sensitivity_table(
    base: DealAssumptions,
    row_values: List[float],
    col_values: List[float],
    row_param: str = "entry_multiple",
    col_param: str = "exit_multiple",
    metric: MetricType = "irr",
) -> pd.DataFrame:
    """
    Generic 2-D sensitivity grid.  Varies `row_param` across rows and
    `col_param` across columns, holding everything else equal to `base`.

    Parameters
    ----------
    base        : DealAssumptions baseline
    row_values  : list of values for the row parameter
    col_values  : list of values for the column parameter
    row_param   : field name on DealAssumptions for rows
    col_param   : field name on DealAssumptions for columns
    metric      : "irr" or "moic"

    Returns
    -------
    DataFrame with row_values as index, col_values as columns.
    Values are floats (IRR as decimal; MOIC as ratio).
    """
    data = []
    for rv in row_values:
        row = []
        for cv in col_values:
            a = replace(base, **{row_param: rv, col_param: cv})
            result = run_lbo(a)
            row.append(result["returns"][metric])
        data.append(row)

    # Format index / column labels
    def _fmt(param: str, vals: List[float]) -> List[str]:
        if "pct" in param or "rate" in param or "cagr" in param or "sweep" in param:
            return [f"{v:.0%}" for v in vals]
        if "years" in param:
            return [f"{int(v)}yr" for v in vals]
        return [f"{v:.1f}x" for v in vals]

    df = pd.DataFrame(
        data,
        index=pd.Index(_fmt(row_param, row_values), name=row_param),
        columns=pd.Index(_fmt(col_param, col_values), name=col_param),
    )
    return df


def entry_exit_sensitivity(
    base: DealAssumptions,
    entry_range: List[float] | None = None,
    exit_range: List[float] | None = None,
    metric: MetricType = "irr",
) -> pd.DataFrame:
    """
    Classic PE sensitivity: entry multiple (rows) vs exit multiple (cols).
    Defaults to 5.0x – 12.0x in 0.5x steps for both axes.
    """
    if entry_range is None:
        entry_range = [round(x, 1) for x in np.arange(5.0, 12.5, 0.5)]
    if exit_range is None:
        exit_range = [round(x, 1) for x in np.arange(5.0, 12.5, 0.5)]

    return sensitivity_table(
        base,
        row_values=entry_range,
        col_values=exit_range,
        row_param="entry_multiple",
        col_param="exit_multiple",
        metric=metric,
    )


def leverage_growth_sensitivity(
    base: DealAssumptions,
    leverage_range: List[float] | None = None,
    growth_range: List[float] | None = None,
    metric: MetricType = "irr",
) -> pd.DataFrame:
    """
    Leverage (senior turns, rows) vs EBITDA growth CAGR (cols).
    Shows how much of returns come from financial engineering vs operations.
    """
    if leverage_range is None:
        leverage_range = [round(x, 1) for x in np.arange(2.0, 6.5, 0.5)]
    if growth_range is None:
        growth_range = [round(x, 3) for x in np.arange(0.02, 0.18, 0.02)]

    return sensitivity_table(
        base,
        row_values=leverage_range,
        col_values=growth_range,
        row_param="senior_turns",
        col_param="ebitda_cagr",
        metric=metric,
    )


def hold_period_sensitivity(
    base: DealAssumptions,
    hold_range: List[int] | None = None,
    exit_range: List[float] | None = None,
    metric: MetricType = "irr",
) -> pd.DataFrame:
    """
    Hold period (rows) vs exit multiple (cols).
    Useful for comparing 3yr vs 5yr vs 7yr exit strategies.
    """
    if hold_range is None:
        hold_range = [3, 4, 5, 6, 7]
    if exit_range is None:
        exit_range = [round(x, 1) for x in np.arange(6.0, 12.5, 0.5)]

    data = []
    for h in hold_range:
        row = []
        for xm in exit_range:
            a = replace(base, hold_years=h, exit_multiple=xm)
            result = run_lbo(a)
            row.append(result["returns"][metric])
        data.append(row)

    df = pd.DataFrame(
        data,
        index=pd.Index([f"{h}yr" for h in hold_range], name="hold_years"),
        columns=pd.Index([f"{xm:.1f}x" for xm in exit_range], name="exit_multiple"),
    )
    return df
