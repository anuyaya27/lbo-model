"""
dashboard.py
============
Streamlit LBO model dashboard.  Run with:

    streamlit run dashboard.py

All deal assumptions are controlled via the sidebar.  The model recalculates
on every slider change and updates four tabs:
  1. Summary      — Sources & Uses, key metrics, value creation bridge
  2. Debt Schedule — Debt paydown chart + detailed tables
  3. Cash Flows   — P&L projection and FCF build
  4. Sensitivity  — Two IRR heatmaps (entry/exit multiples; leverage/growth)
"""

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from lbo.model import DealAssumptions, run_lbo
from lbo.returns import entry_exit_sensitivity, leverage_growth_sensitivity

# ─────────────────────────────────────────────────────────────────────────────
# Page config
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="LBO Model",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

BRAND_BLUE  = "#1f77b4"
BRAND_ORG   = "#ff7f0e"
BRAND_GREEN = "#2ca02c"
BRAND_RED   = "#d62728"

# ─────────────────────────────────────────────────────────────────────────────
# Sidebar — all deal inputs
# ─────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("⚙️ Deal Assumptions")

    st.subheader("Entry")
    entry_ebitda      = st.number_input("LTM EBITDA ($M)",          min_value=1.0,  value=50.0,  step=5.0)
    entry_multiple    = st.slider("Entry Multiple (EV/EBITDA)",      5.0, 15.0, 8.0, 0.5)
    transaction_fees  = st.slider("Transaction Fees (% of EV)",      0.5, 4.0,  2.0, 0.25) / 100
    financing_fees    = st.slider("Financing Fees (% of Debt)",      0.5, 3.0,  1.5, 0.25) / 100

    st.subheader("Capital Structure")
    senior_turns      = st.slider("Senior Debt (×EBITDA)",           1.0, 6.0,  3.5, 0.25)
    mezz_turns        = st.slider("Mezz / 2L Debt (×EBITDA)",        0.0, 3.0,  0.5, 0.25)
    senior_rate       = st.slider("Senior All-In Rate (%)",           4.0, 14.0, 8.0, 0.25) / 100
    mezz_rate         = st.slider("Mezz All-In Rate (%)",             8.0, 20.0, 12.0, 0.25) / 100
    senior_amort      = st.slider("Mandatory Amortization (% / yr)", 0.0, 5.0,  1.0, 0.25) / 100
    cash_sweep_pct    = st.slider("Cash Sweep (%)",                   0,   100,  100, 10) / 100

    st.subheader("Operating Model")
    ebitda_cagr       = st.slider("EBITDA Growth (% / yr)",          -5.0, 25.0, 8.0, 0.5) / 100
    da_pct            = st.slider("D&A (% of EBITDA)",               5.0,  30.0, 12.0, 1.0) / 100
    capex_pct         = st.slider("Capex (% of EBITDA)",             2.0,  35.0, 10.0, 1.0) / 100
    nwc_build         = st.slider("NWC Build (% of Revenue / yr)",   0.0,  3.0,  0.5, 0.1) / 100
    ebitda_margin     = st.slider("EBITDA Margin (%)",                5.0,  50.0, 20.0, 1.0) / 100
    tax_rate          = st.slider("Tax Rate (%)",                     15.0, 35.0, 25.0, 1.0) / 100

    st.subheader("Exit")
    hold_years        = st.slider("Hold Period (years)",              3, 7, 5, 1)
    exit_multiple     = st.slider("Exit Multiple (EV/EBITDA)",        5.0, 15.0, 9.0, 0.5)

# ─────────────────────────────────────────────────────────────────────────────
# Run model
# ─────────────────────────────────────────────────────────────────────────────
assumptions = DealAssumptions(
    entry_ebitda      = entry_ebitda,
    entry_multiple    = entry_multiple,
    transaction_fees_pct = transaction_fees,
    financing_fees_pct   = financing_fees,
    senior_turns      = senior_turns,
    mezz_turns        = mezz_turns,
    senior_rate       = senior_rate,
    mezz_rate         = mezz_rate,
    senior_amort_pct  = senior_amort,
    cash_sweep        = cash_sweep_pct,
    ebitda_cagr       = ebitda_cagr,
    da_pct_ebitda     = da_pct,
    capex_pct_ebitda  = capex_pct,
    nwc_build_pct     = nwc_build,
    ebitda_margin     = ebitda_margin,
    tax_rate          = tax_rate,
    hold_years        = hold_years,
    exit_multiple     = exit_multiple,
)

result = run_lbo(assumptions)
a      = result["assumptions"]
ret    = result["returns"]
ext    = result["exit"]
su     = result["sources_uses"]
bridge = result["bridge"]

# ─────────────────────────────────────────────────────────────────────────────
# Header metrics
# ─────────────────────────────────────────────────────────────────────────────
st.title("📊 LBO Model")
st.caption(
    f"Entry: ${a.entry_ev:.0f}M EV at {a.entry_multiple:.1f}x  ·  "
    f"Exit: ${ext['exit_ev']:.0f}M EV at {a.exit_multiple:.1f}x  ·  "
    f"{a.hold_years}-year hold"
)

c1, c2, c3, c4, c5, c6 = st.columns(6)

irr_delta_color = "normal" if ret["irr"] >= 0.20 else "inverse"
c1.metric("IRR",             f"{ret['irr']:.1%}",              delta="≥20% target", delta_color=irr_delta_color)
c2.metric("MOIC",            f"{ret['moic']:.2f}×",            delta="≥2.5× target", delta_color="normal" if ret["moic"] >= 2.5 else "inverse")
c3.metric("Equity Check",    f"${a.equity_check:.0f}M")
c4.metric("Equity Proceeds", f"${ext['equity_proceeds']:.0f}M")
c5.metric("Entry EV",        f"${a.entry_ev:.0f}M")
c6.metric("Exit EV",         f"${ext['exit_ev']:.0f}M")

st.divider()

# ─────────────────────────────────────────────────────────────────────────────
# Tabs
# ─────────────────────────────────────────────────────────────────────────────
tab_summary, tab_debt, tab_cf, tab_sens = st.tabs([
    "📋 Summary",
    "🏦 Debt Schedule",
    "💵 Cash Flows",
    "🎯 Sensitivity",
])

# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 — Summary
# ══════════════════════════════════════════════════════════════════════════════
with tab_summary:
    col_l, col_m, col_r = st.columns([1, 1, 1])

    # Sources & Uses donut
    with col_l:
        st.subheader("Sources & Uses")
        fig_su = go.Figure(go.Pie(
            labels=["Senior Debt", "Mezz Debt", "Equity"],
            values=[a.senior_debt, a.mezz_debt, a.equity_check],
            hole=0.45,
            marker_colors=[BRAND_BLUE, BRAND_ORG, BRAND_GREEN],
            textinfo="label+percent",
            hovertemplate="%{label}: $%{value:.1f}M<extra></extra>",
        ))
        fig_su.update_layout(
            title=f"Total Uses: ${su['total_uses']:.1f}M",
            showlegend=False,
            height=320,
            margin=dict(t=50, b=10, l=10, r=10),
        )
        st.plotly_chart(fig_su, use_container_width=True)

        # S&U table
        su_rows = pd.DataFrame({
            "Item": ["Entry EV", "Transaction Fees", "Financing Fees", "Total Uses",
                     "Senior Debt", "Mezz Debt", "Equity Check"],
            "$M": [a.entry_ev, a.transaction_fees, a.financing_fees, su["total_uses"],
                   a.senior_debt, a.mezz_debt, a.equity_check],
        })
        su_rows["$M"] = su_rows["$M"].map("${:.1f}M".format)
        st.dataframe(su_rows, hide_index=True, use_container_width=True)

    # Value creation bridge
    with col_m:
        st.subheader("Value Creation Bridge")

        # Waterfall: equity_check → [components] → equity_proceeds
        bridge_labels = [
            "Equity Invested",
            "EBITDA Growth",
            "Multiple Δ",
            "Debt Paydown",
            "Fees",
            "Equity Proceeds",
        ]
        bridge_vals = [
            a.equity_check,
            bridge["ebitda_growth"],
            bridge["multiple_expansion"],
            bridge["debt_paydown"],
            bridge["fees_drag"],
            0,  # total
        ]
        bridge_measure = ["absolute", "relative", "relative", "relative", "relative", "total"]

        colors = [
            BRAND_BLUE,
            BRAND_GREEN if bridge["ebitda_growth"] >= 0 else BRAND_RED,
            BRAND_GREEN if bridge["multiple_expansion"] >= 0 else BRAND_RED,
            BRAND_GREEN,
            BRAND_RED,
            BRAND_GREEN if ext["equity_proceeds"] >= a.equity_check else BRAND_RED,
        ]

        fig_bridge = go.Figure(go.Waterfall(
            name="Bridge",
            orientation="v",
            measure=bridge_measure,
            x=bridge_labels,
            y=bridge_vals,
            connector={"line": {"color": "#888", "dash": "dot"}},
            increasing={"marker": {"color": BRAND_GREEN}},
            decreasing={"marker": {"color": BRAND_RED}},
            totals={"marker": {"color": BRAND_BLUE}},
            texttemplate="%{y:+.1f}",
            textposition="outside",
        ))
        fig_bridge.update_layout(
            title="($M) — How equity value was created",
            yaxis_title="$M",
            height=380,
            margin=dict(t=50, b=10, l=10, r=10),
            showlegend=False,
        )
        st.plotly_chart(fig_bridge, use_container_width=True)

    # Returns summary
    with col_r:
        st.subheader("Returns Summary")
        returns_df = pd.DataFrame({
            "Metric": [
                "Entry EV", "Entry EBITDA", "Entry Multiple",
                "Exit EBITDA", "Exit EV", "Exit Multiple",
                "Net Debt at Exit", "Equity Proceeds",
                "MOIC", "IRR",
            ],
            "Value": [
                f"${a.entry_ev:.1f}M",
                f"${a.entry_ebitda:.1f}M",
                f"{a.entry_multiple:.1f}×",
                f"${ext['exit_ebitda']:.1f}M",
                f"${ext['exit_ev']:.1f}M",
                f"{a.exit_multiple:.1f}×",
                f"${ext['net_debt_exit']:.1f}M",
                f"${ext['equity_proceeds']:.1f}M",
                f"{ret['moic']:.2f}×",
                f"{ret['irr']:.1%}",
            ],
        })
        st.dataframe(returns_df, hide_index=True, use_container_width=True)

        # Credit stats
        st.subheader("Credit Statistics")
        credit_df = pd.DataFrame({
            "Metric": [
                "Total Debt / EBITDA (entry)",
                "Senior Debt / EBITDA (entry)",
                "EBITDA / Interest (Yr 1)",
                "Equity as % of Cap. Structure",
            ],
            "Value": [
                f"{a.total_debt / a.entry_ebitda:.1f}×",
                f"{a.senior_debt / a.entry_ebitda:.1f}×",
                f"{a.entry_ebitda / (a.senior_debt * a.senior_rate + a.mezz_debt * a.mezz_rate):.1f}×",
                f"{a.equity_check / su['total_uses']:.0%}",
            ],
        })
        st.dataframe(credit_df, hide_index=True, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 — Debt Schedule
# ══════════════════════════════════════════════════════════════════════════════
with tab_debt:
    debt_df  = result["debt"]
    amort_df = result["amort"]
    years    = list(range(0, hold_years + 1))

    # Stacked bar — debt balances over time
    fig_debt = go.Figure()
    fig_debt.add_trace(go.Bar(
        name="Senior Debt",
        x=years,
        y=debt_df["Senior Balance"].values,
        marker_color=BRAND_BLUE,
        hovertemplate="Year %{x}<br>Senior: $%{y:.1f}M<extra></extra>",
    ))
    fig_debt.add_trace(go.Bar(
        name="Mezz Debt",
        x=years,
        y=debt_df["Mezz Balance"].values,
        marker_color=BRAND_ORG,
        hovertemplate="Year %{x}<br>Mezz: $%{y:.1f}M<extra></extra>",
    ))
    fig_debt.add_trace(go.Scatter(
        name="Net Leverage (×)",
        x=years,
        y=debt_df["Net Leverage"].values,
        yaxis="y2",
        mode="lines+markers",
        marker_color=BRAND_RED,
        line=dict(dash="dash"),
        hovertemplate="Year %{x}<br>Leverage: %{y:.1f}×<extra></extra>",
    ))
    fig_debt.update_layout(
        barmode="stack",
        title="Debt Paydown Schedule",
        xaxis=dict(title="Year", dtick=1),
        yaxis=dict(title="Outstanding Debt ($M)"),
        yaxis2=dict(title="Net Leverage (×EBITDA)", overlaying="y", side="right", showgrid=False),
        height=420,
        legend=dict(orientation="h", y=1.02, x=0),
    )
    st.plotly_chart(fig_debt, use_container_width=True)

    c_left, c_right = st.columns(2)

    with c_left:
        st.subheader("Debt Balances ($M)")
        fmt = {col: "${:.1f}M" for col in ["Senior Balance", "Mezz Balance", "Total Debt"]}
        fmt["Net Leverage"] = "{:.1f}×"
        st.dataframe(
            debt_df.style.format(fmt),
            use_container_width=True,
        )

    with c_right:
        st.subheader("Annual Debt Service ($M)")
        fmt2 = {col: "${:.1f}M" for col in amort_df.columns}
        st.dataframe(
            amort_df.style.format(fmt2),
            use_container_width=True,
        )


# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 — Cash Flows
# ══════════════════════════════════════════════════════════════════════════════
with tab_cf:
    ops_df = result["ops"]
    yr_list = list(ops_df.index)

    # P&L chart
    fig_pl = go.Figure()
    fig_pl.add_trace(go.Bar(
        name="EBITDA",
        x=yr_list,
        y=ops_df["EBITDA"].values,
        marker_color=BRAND_GREEN,
        opacity=0.8,
    ))
    fig_pl.add_trace(go.Scatter(
        name="EBIT",
        x=yr_list,
        y=ops_df["EBIT"].values,
        mode="lines+markers",
        marker_color=BRAND_BLUE,
    ))
    fig_pl.add_trace(go.Scatter(
        name="Net Income",
        x=yr_list,
        y=ops_df["Net Income"].values,
        mode="lines+markers",
        marker_color=BRAND_ORG,
    ))
    fig_pl.add_trace(go.Scatter(
        name="FCF (pre-sweep)",
        x=yr_list,
        y=ops_df["FCF (pre-sweep)"].values,
        mode="lines+markers",
        marker_color=BRAND_RED,
        line=dict(dash="dot"),
    ))
    fig_pl.update_layout(
        title="P&L and Free Cash Flow ($M)",
        xaxis=dict(title="Year", dtick=1),
        yaxis_title="$M",
        height=400,
        legend=dict(orientation="h", y=1.02, x=0),
    )
    st.plotly_chart(fig_pl, use_container_width=True)

    # EBITDA margin trend
    fig_margin = go.Figure(go.Scatter(
        x=yr_list,
        y=ops_df["EBITDA Margin"].values * 100,
        mode="lines+markers+text",
        marker_color=BRAND_GREEN,
        text=[f"{m:.1f}%" for m in ops_df["EBITDA Margin"].values * 100],
        textposition="top center",
    ))
    fig_margin.update_layout(
        title="EBITDA Margin (%)",
        xaxis=dict(title="Year", dtick=1),
        yaxis_title="Margin (%)",
        height=200,
        margin=dict(t=40, b=20),
    )
    st.plotly_chart(fig_margin, use_container_width=True)

    # Detailed table
    st.subheader("Detailed Projections ($M)")
    display_cols = [
        "Revenue", "EBITDA", "D&A", "EBIT",
        "Interest (Senior)", "Interest (Mezz)", "EBT", "Taxes", "Net Income",
        "D&A (add-back)", "Capex", "NWC Change", "Mand. Amort", "FCF (pre-sweep)",
    ]
    pct_cols = {"EBITDA Margin"}
    fmt_ops = {
        col: "{:.0%}" if col in pct_cols else "${:.1f}M"
        for col in ops_df.columns
    }
    st.dataframe(
        ops_df[display_cols].style.format(fmt_ops),
        use_container_width=True,
    )


# ══════════════════════════════════════════════════════════════════════════════
# TAB 4 — Sensitivity
# ══════════════════════════════════════════════════════════════════════════════
with tab_sens:
    st.subheader("IRR Sensitivity")

    metric_choice = st.radio(
        "Metric", ["IRR", "MOIC"], horizontal=True, index=0
    )
    metric_key = "irr" if metric_choice == "IRR" else "moic"

    # ── Entry × Exit heatmap ──────────────────────────────────────────────────
    with st.spinner("Calculating entry × exit sensitivity..."):
        entry_range = [round(x, 1) for x in np.arange(5.0, 12.5, 0.5)]
        exit_range  = [round(x, 1) for x in np.arange(5.0, 12.5, 0.5)]
        ee_table = entry_exit_sensitivity(assumptions, entry_range, exit_range, metric=metric_key)

    if metric_key == "irr":
        z_vals  = ee_table.values * 100
        z_fmt   = ".1f"
        z_label = "IRR (%)"
        z_min, z_max = 0, 45
    else:
        z_vals  = ee_table.values
        z_fmt   = ".2f"
        z_label = "MOIC (×)"
        z_min, z_max = 0, 6

    fig_ee = px.imshow(
        z_vals,
        labels=dict(x="Exit Multiple", y="Entry Multiple", color=z_label),
        x=ee_table.columns.tolist(),
        y=ee_table.index.tolist(),
        color_continuous_scale="RdYlGn",
        zmin=z_min,
        zmax=z_max,
        text_auto=z_fmt,
        aspect="auto",
    )
    # Highlight the current assumption cell
    try:
        entry_label = f"{entry_multiple:.1f}x"
        exit_label  = f"{exit_multiple:.1f}x"
        ei = ee_table.index.tolist().index(entry_label)
        ej = ee_table.columns.tolist().index(exit_label)
        fig_ee.add_shape(
            type="rect",
            x0=ej - 0.5, x1=ej + 0.5,
            y0=ei - 0.5, y1=ei + 0.5,
            line=dict(color="black", width=3),
        )
    except (ValueError, KeyError):
        pass

    fig_ee.update_layout(
        title=f"{metric_choice} (%) — Entry Multiple (rows) × Exit Multiple (cols)",
        height=520,
        margin=dict(t=50, b=10, l=10, r=10),
        coloraxis_colorbar=dict(title=z_label),
    )
    st.plotly_chart(fig_ee, use_container_width=True)
    st.caption("Black border = current assumption. Green = strong returns, red = weak returns.")

    st.divider()

    # ── Leverage × EBITDA growth heatmap ─────────────────────────────────────
    st.subheader("Leverage × EBITDA Growth Sensitivity")
    st.caption("Shows how much returns depend on financial engineering (leverage) vs. operational performance (EBITDA growth).")

    with st.spinner("Calculating leverage × growth sensitivity..."):
        lev_range    = [round(x, 1) for x in np.arange(2.0, 6.5, 0.5)]
        growth_range = [round(x, 3) for x in np.arange(0.02, 0.18, 0.02)]
        lg_table = leverage_growth_sensitivity(assumptions, lev_range, growth_range, metric=metric_key)

    if metric_key == "irr":
        lz_vals = lg_table.values * 100
        lz_fmt  = ".1f"
    else:
        lz_vals = lg_table.values
        lz_fmt  = ".2f"

    fig_lg = px.imshow(
        lz_vals,
        labels=dict(x="EBITDA Growth (CAGR)", y="Senior Leverage (×EBITDA)", color=z_label),
        x=lg_table.columns.tolist(),
        y=lg_table.index.tolist(),
        color_continuous_scale="RdYlGn",
        zmin=z_min,
        zmax=z_max,
        text_auto=lz_fmt,
        aspect="auto",
    )
    fig_lg.update_layout(
        title=f"{metric_choice} (%) — Leverage (rows) × EBITDA Growth (cols)",
        height=420,
        margin=dict(t=50, b=10, l=10, r=10),
        coloraxis_colorbar=dict(title=z_label),
    )
    st.plotly_chart(fig_lg, use_container_width=True)
