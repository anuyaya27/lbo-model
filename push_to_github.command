#!/bin/bash
cd ~/Documents/Claude/Projects/Portfolio/lbo-model

echo "=== Creating GitHub repo ==="
gh repo create mattritterspach-personal/lbo-model \
  --public \
  --description "Interactive Python LBO model — Streamlit dashboard with real-time sensitivity analysis (IRR/MOIC heatmaps, debt schedule, value creation bridge)"

echo "=== Initializing git ==="
git init
git add .
git commit -m "Initial commit: LBO model with Streamlit dashboard

- DealAssumptions dataclass + run_lbo() core model
- Multi-tranche debt schedule (senior TL + mezz) with cash sweep
- Value creation bridge: EBITDA growth / multiple expansion / debt paydown
- Real-time sensitivity heatmaps: entry x exit multiples, leverage x growth
- Interactive Streamlit dashboard with sidebar sliders
- Example deal notebook (RetailCo walkthrough)
- Math verified: S&U reconciles, bridge reconciles, IRR/MOIC validated"

echo "=== Pushing to GitHub ==="
git branch -M main
git remote add origin https://github.com/mattritterspach-personal/lbo-model.git
git push -u origin main

echo ""
echo "Done! https://github.com/mattritterspach-personal/lbo-model"
