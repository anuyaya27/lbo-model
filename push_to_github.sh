#!/bin/bash
# Run this once from inside the lbo-model directory to create the GitHub repo and push.
# Requires: gh CLI authenticated (run `gh auth status` to confirm)

set -e

cd "$(dirname "$0")"

echo "Creating GitHub repo..."
gh repo create mattritterspach-personal/lbo-model \
  --public \
  --description "Interactive Python LBO model — Streamlit dashboard with real-time sensitivity analysis (IRR/MOIC heatmaps, debt schedule, value creation bridge)" \
  --homepage "https://github.com/mattritterspach-personal/lbo-model"

echo "Initializing git..."
git init
git add .
git commit -m "Initial commit: LBO model with Streamlit dashboard

- DealAssumptions dataclass + run_lbo() core model
- Multi-tranche debt schedule (senior TL + mezz) with cash sweep
- Value creation bridge: EBITDA growth / multiple expansion / debt paydown
- Real-time sensitivity heatmaps: entry×exit multiples, leverage×growth
- Interactive Streamlit dashboard with sidebar sliders
- Example deal notebook (RetailCo walkthrough)
- All math verified: S&U reconciles, bridge reconciles, IRR/MOIC validated"

echo "Pushing..."
git branch -M main
git remote add origin https://github.com/mattritterspach-personal/lbo-model.git
git push -u origin main

echo "Done! https://github.com/mattritterspach-personal/lbo-model"
