# Merch Tech GMV Diagnosis Prototype

Simple Python script to read reviews, returns, and sales, then output top issues and actions.

## Files
- `analyze_merch.py` – main script
- `sde2_reviews.csv` – reviews data
- `sde2_returns.csv` – returns data
- `sde2_sales.csv` – sales data
- `sde2_merchtech_dataset.txt` – product names in JSON format
- `output/` – results folder created on run

## How to run
1. Make sure you have Python 3.
2. Keep the datasets in the same folder as the script.
3. Run:
   
   ```bash
   python3 analyze_merch.py
   ```

4. Results:
   - `output/issues_summary.csv`
   - `output/report.txt`

## Notes
- No external packages needed (uses Python standard library).
