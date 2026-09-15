"""
lbo/model.py
============
Core LBO model — transaction structure, debt schedule, operating projections,
and returns. All inputs live in DealAssumptions; call run_lbo() to execute.

Financial logic:
  Entry EV = Entry EBITDA × Entry Multiple
  Sources: Senior Debt + Mezz Debt + Equity Check
  Uses:    Entry EV + Transaction Fees + Financing Fees
  FCF each year → mandatory amortization first, then cash sweep against senior
  Exit EV = Exit Year EBITDA × Exit Multiple
  IRR computed on [-equity_check, 0, ..., equity_proceeds] cash flow vector
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Dict, List

import numpy as np
import numpy_financial as npf
import pandas as pd


# ─────────────────────────────────────────────────────────────────────────────
# Deal Assumptions
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class DealAssumptions:
    """
    All inputs to the LBO model.  Change any field and re-run run_lbo()
    to get updated results instantly — this is what powers the Streamlit sliders.
    """

    # ── Entry ─────────────────────────────────────────────────────────────────
    entry_ebitda: float = 50.0          # LTM EBITDA at close ($M)
    entry_multiple: float = 8.0         # Entry EV / EBITDA multiple
    transaction_fees_pct: float = 0.020 # % of entry EV (M&A advisory, legal, accounting)
    financing_fees_pct: float = 0.015   # % of total debt (OID, arrangement fees)

    # ── Capital Structure ─────────────────────────────────────────────────────
    senior_turns: float = 3.5           # Senior debt / EBITDA
    mezz_turns: float = 0.5            # Mezz / 2L debt / EBITDA (0 = none)
    senior_rate: float = 0.080          # All-in cash interest rate on senior
    mezz_rate: float = 0.120            # All-in rate on mezz (assumed cash pay)
    senior_amort_pct: float = 0.010     # Mandatory amortization, % of original balance / yr
    cash_sweep: float = 1.00            # Fraction of FCF applied to senior debt paydown

    # ── Operating Model ───────────────────────────────────────────────────────
    ebitda_cagr: float = 0.080          # Annual EBITDA growth rate (constant)
    da_pct_ebitda: float = 0.120        # D&A as % of EBITDA (drives EBIT)
    capex_pct_ebitda: float = 0.100     # Maintenance + growth capex as % of EBITDA
    nwc_build_pct: float = 0.005        # NWC increase per year as % of revenue
    ebitda_margin: float = 0.200        # EBITDA / Revenue (to back into revenue for NWC)
    tax_rate: float = 0.250             # Effective corporate tax rate

    # ── Exit ─────────────────────────────────────────────────────────────────
    hold_years: int = 5
    exit_multiple: float = 9.0          # Exit EV / EBITDA

    # ── Derived properties ────────────────────────────────────────────────────
    @property
    def entry_ev(self) -> float:
        return self.entry_ebitda * self.entry_multiple

    @property
    def senior_debt(self) -> float:
        return self.senior_turns * self.entry_ebitda

    @property
    def mezz_debt(self) -> float:
        return self.mezz_turns * self.entry_ebitda

    @property
    def total_debt(self) -> float:
        return self.senior_debt + self.mezz_debt

    @property
    def transaction_fees(self) -> float:
        return self.entry_ev * self.transaction_fees_pct

    @property
    def financing_fees(self) -> float:
        return self.total_debt * self.financing_fees_pct

    @property
    def equity_check(self) -> float:
        """Equity invested at close (Uses minus Debt)."""
        return self.entry_ev + self.transaction_fees + self.financing_fees - self.total_debt


# ─────────────────────────────────────────────────────────────────────────────
# Core Model
# ─────────────────────────────────────────────────────────────────────────────

def run_lbo(a: DealAssumptions) -> Dict:
    """
    Execute the LBO model for a given set of assumptions.

    Returns a dict with:
        assumptions  – the DealAssumptions object
        ops          – DataFrame: P&L and FCF by year
        debt         – DataFrame: debt balances by year (Year 0 = entry)
        amort        – DataFrame: debt service detail by year
        sources_uses – dict of Sources & Uses scalars
        exit         – dict: exit_ebitda, exit_ev, net_debt_exit, equity_proceeds
        returns      – dict: irr, moic, equity_check, equity_proceeds
    """
    years = list(range(1, a.hold_years + 1))

    # ── Operating Projections ─────────────────────────────────────────────────
    ebitda = [a.entry_ebitda * (1 + a.ebitda_cagr) ** y for y in years]
    revenue = [e / a.ebitda_margin for e in ebitda]
    da = [e * a.da_pct_ebitda for e in ebitda]
    capex = [e * a.capex_pct_ebitda for e in ebitda]
    nwc_change = [r * a.nwc_build_pct for r in revenue]

    # ── Debt Schedule ─────────────────────────────────────────────────────────
    # Senior: mandatory amort + cash sweep from FCF
    # Mezz:   bullet at exit (no scheduled amort)
    senior_bal = [0.0] * (a.hold_years + 1)
    mezz_bal = [0.0] * (a.hold_years + 1)
    senior_bal[0] = a.senior_debt
    mezz_bal[0] = a.mezz_debt

    senior_interest: List[float] = []
    mezz_interest: List[float] = []
    mandatory_amort: List[float] = []
    cash_sweep_paydown: List[float] = []
    fcf_list: List[float] = []

    for i, _ in enumerate(years):
        # Interest accrues on beginning-of-year balance
        si = senior_bal[i] * a.senior_rate
        mi = mezz_bal[i] * a.mezz_rate
        senior_interest.append(si)
        mezz_interest.append(mi)

        # Mandatory amortization (can't exceed remaining balance)
        mand = min(a.senior_amort_pct * a.senior_debt, senior_bal[i])
        mandatory_amort.append(mand)

        # Income statement
        ebit = ebitda[i] - da[i]
        ebt = ebit - si - mi
        taxes = max(0.0, ebt * a.tax_rate)
        net_income = ebt - taxes

        # Unlevered FCF available for debt service (after mand amort)
        fcf = net_income + da[i] - capex[i] - nwc_change[i] - mand
        fcf_list.append(fcf)

        # Cash sweep: residual FCF goes to senior principal, then stops
        available_sweep = max(0.0, fcf) * a.cash_sweep
        senior_remaining = senior_bal[i] - mand
        sweep = min(available_sweep, senior_remaining)
        cash_sweep_paydown.append(sweep)

        senior_bal[i + 1] = senior_bal[i] - mand - sweep
        mezz_bal[i + 1] = mezz_bal[i]  # bullet — repaid at exit

    # ── Exit Analysis ─────────────────────────────────────────────────────────
    exit_ebitda = ebitda[-1]
    exit_ev = exit_ebitda * a.exit_multiple
    net_debt_exit = senior_bal[a.hold_years] + mezz_bal[a.hold_years]
    equity_proceeds = max(0.0, exit_ev - net_debt_exit)

    # ── Returns ───────────────────────────────────────────────────────────────
    moic = equity_proceeds / a.equity_check if a.equity_check > 0 else 0.0

    # IRR: invest equity at t=0, receive proceeds at t=hold_years
    cf_vector = [-a.equity_check] + [0.0] * (a.hold_years - 1) + [equity_proceeds]
    irr = float(npf.irr(cf_vector))

    # ── Value Creation Bridge ─────────────────────────────────────────────────
    ebitda_growth_value = (exit_ebitda - a.entry_ebitda) * a.exit_multiple
    multiple_expansion = a.entry_ebitda * (a.exit_multiple - a.entry_multiple)
    debt_paydown_value = a.total_debt - net_debt_exit
    fees_drag = -(a.transaction_fees + a.financing_fees)

    # ── Build DataFrames ──────────────────────────────────────────────────────
    ebit_list = [e - d for e, d in zip(ebitda, da)]
    ebt_list = [
        ebitda[i] - da[i] - senior_interest[i] - mezz_interest[i]
        for i in range(a.hold_years)
    ]
    taxes_list = [max(0.0, e * a.tax_rate) for e in ebt_list]
    ni_list = [e - t for e, t in zip(ebt_list, taxes_list)]

    ops_df = pd.DataFrame({
        "Revenue":            revenue,
        "EBITDA":             ebitda,
        "EBITDA Margin":      [e / r for e, r in zip(ebitda, revenue)],
        "D&A":               [-d for d in da],
        "EBIT":              ebit_list,
        "Interest (Senior)": [-i for i in senior_interest],
        "Interest (Mezz)":   [-i for i in mezz_interest],
        "EBT":               ebt_list,
        "Taxes":             [-t for t in taxes_list],
        "Net Income":        ni_list,
        "D&A (add-back)":    da,
        "Capex":             [-c for c in capex],
        "NWC Change":        [-n for n in nwc_change],
        "Mand. Amort":       [-m for m in mandatory_amort],
        "FCF (pre-sweep)":   fcf_list,
    }, index=pd.Index(years, name="Year"))

    debt_df = pd.DataFrame({
        "Senior Balance":    senior_bal,
        "Mezz Balance":      mezz_bal,
        "Total Debt":        [s + m for s, m in zip(senior_bal, mezz_bal)],
        "Net Leverage":      [
            (s + m) / ebitda[max(0, i - 1)] if i > 0 else (s + m) / a.entry_ebitda
            for i, (s, m) in enumerate(zip(senior_bal, mezz_bal))
        ],
    }, index=pd.Index(range(a.hold_years + 1), name="Year"))

    amort_df = pd.DataFrame({
        "Senior Interest":   senior_interest,
        "Mezz Interest":     mezz_interest,
        "Total Interest":    [s + m for s, m in zip(senior_interest, mezz_interest)],
        "Mandatory Amort":   mandatory_amort,
        "Cash Sweep":        cash_sweep_paydown,
        "Total Sr. Paydown": [a + s for a, s in zip(mandatory_amort, cash_sweep_paydown)],
    }, index=pd.Index(years, name="Year"))

    return {
        "assumptions": a,
        "ops":   ops_df,
        "debt":  debt_df,
        "amort": amort_df,
        "sources_uses": {
            "entry_ev":         a.entry_ev,
            "transaction_fees": a.transaction_fees,
            "financing_fees":   a.financing_fees,
            "total_uses":       a.entry_ev + a.transaction_fees + a.financing_fees,
            "senior_debt":      a.senior_debt,
            "mezz_debt":        a.mezz_debt,
            "equity_check":     a.equity_check,
        },
        "exit": {
            "exit_ebitda":    exit_ebitda,
            "exit_ev":        exit_ev,
            "net_debt_exit":  net_debt_exit,
            "equity_proceeds": equity_proceeds,
        },
        "bridge": {
            "ebitda_growth":      ebitda_growth_value,
            "multiple_expansion": multiple_expansion,
            "debt_paydown":       debt_paydown_value,
            "fees_drag":          fees_drag,
        },
        "returns": {
            "irr":             irr,
            "moic":            moic,
            "equity_check":    a.equity_check,
            "equity_proceeds": equity_proceeds,
        },
    }
