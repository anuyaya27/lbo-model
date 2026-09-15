# LBO Model

A Python-native leveraged buyout model with an interactive Streamlit dashboard — built as a reusable analytical framework, not a static spreadsheet.

## What It Does

- **Full LBO math**: Sources & Uses, multi-tranche debt schedule (senior TL + mezz), operating projections, free cash flow, IRR / MOIC
- **Cash sweep mechanics**: FCF applied to senior principal each year, reducing exit net debt and improving equity returns
- **Value creation bridge**: Decomposes returns into EBITDA growth, multiple expansion, debt paydown, and fee drag
- **Real-time sensitivity analysis**: Two Plotly heatmaps — entry/exit multiple grid and leverage/EBITDA-growth grid — recalculate on every slider change
- **Interactive dashboard**: All deal assumptions controlled via Streamlit sidebar; results update instantly

## Quick Start

```bash
pip install -r requirements.txt
streamlit run dashboard.py
```

Then open [http://localhost:8501](http://localhost:8501) in your browser.

## Dashboard Features

| Tab | Contents |
|-----|----------|
| **Summary** | Sources & Uses donut chart, value creation waterfall, returns table, credit statistics |
| **Debt Schedule** | Stacked bar chart of debt paydown with net leverage overlay; amortization detail table |
| **Cash Flows** | P&L projection (EBITDA → Net Income → FCF), EBITDA margin trend |
| **Sensitivity** | IRR or MOIC heatmaps for entry×exit multiples and leverage×EBITDA growth |

## Project Structure

```
lbo-model/
├── dashboard.py              # Streamlit app (main entry point)
├── requirements.txt
├── lbo/
│   ├── __init__.py
│   ├── model.py              # DealAssumptions dataclass + run_lbo()
│   └── returns.py            # Sensitivity analysis (entry_exit, leverage_growth)
└── notebooks/
    └── example_deal.ipynb    # Annotated walkthrough — RetailCo acquisition
```

## Model Logic

**Sources & Uses**

```
Uses:    Entry EV  +  Transaction Fees  +  Financing Fees
Sources: Senior TL  +  Mezz Note  +  Equity Check
```

**Debt schedule (per year)**

```
Senior interest = Beginning balance × senior rate
Mandatory amort = senior_amort_pct × original senior balance
FCF (pre-sweep) = Net Income + D&A − Capex − ΔWC − Mandatory Amort
Cash sweep      = min(FCF × sweep_pct, remaining senior balance)
Ending balance  = Beginning − Mandatory − Cash Sweep
```

**Returns**

```
Exit EV         = Exit Year EBITDA × Exit Multiple
Equity Proceeds = Exit EV − Net Debt at Exit
MOIC            = Equity Proceeds / Equity Check
IRR             = npf.irr([−equity_check, 0, …, equity_proceeds])
```

## Example Output

Base case: $50M EBITDA, 8.0× entry, 9.0× exit, 4.0× total leverage, 8% EBITDA growth, 5-year hold

| Metric | Value |
|--------|-------|
| IRR | ~24% |
| MOIC | ~3.0× |
| Entry EV | $400M |
| Exit EV | ~$675M |
| Equity Invested | ~$196M |
| Equity Proceeds | ~$590M |

See `notebooks/example_deal.ipynb` for a full step-by-step walkthrough with charts.

## Extending the Model

- **Add PIK interest**: modify `mezz_balance` to compound instead of staying flat
- **Model a revolver**: add a `revolver_capacity` parameter and draw it when FCF is negative
- **Management rollover**: add a `mgmt_equity_pct` that splits proceeds at exit
- **Transaction comps**: feed a CSV of comparable deals to auto-populate entry multiple ranges

## License

MIT
