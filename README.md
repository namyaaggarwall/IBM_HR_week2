# IBM_HR_week2
IBM HR Week 2 Statistical Analysis

This beginner-friendly project explores the IBM HR Analytics Employee Attrition & Performance CSV used in Week 1. It includes the uncleaned source, a separate analysis-ready CSV, reproducible Python analysis, charts, and an exported workbook.

## Folder contents

- `data/WA_Fn-UseC_-HR-Employee-Attrition.csv` — source file provided for Week 1.
- `data/hr_analysis_ready.csv` — analysis copy with text whitespace trimmed and constant columns removed.
- `analyze_hr.py` — complete script for summaries, tests, plots, and workbook export.
- `charts/` — generated histogram, box plot, and bar charts.
- `requirements.txt` — Python packages required to rerun the analysis.

## Run the analysis

1. Install Python 3.10 or later.
2. Open a terminal in this folder.
3. Install packages with `python -m pip install -r requirements.txt`.
4. Run `python analyze_hr.py`.

The script reads the CSV from `data/`, refreshes the analysis-ready CSV and charts, and writes `IBM_HR_Week2_Statistical_Analysis.xlsx` in this folder.

## Methods

Descriptive numeric summaries include mean, sample standard deviation, median, quartiles, IQR, minimum, maximum, and skewness. Categorical counts and percentages are also calculated. Welch two-sample t-tests compare selected measures by attrition status. Chi-square tests and Cramér's V summarize categorical associations with attrition. Spearman rank correlations examine associations among ordinal and numeric HR measures, including PerformanceRating. Benjamini–Hochberg adjusted p-values are included within each test family.

## Important interpretation limits

The dataset is a fictional educational benchmark and a single cross-sectional snapshot. The analysis does not establish causes, show trends over time, or support decisions about real employees. Some coded measures are ordinal. Use results as practice and as prompts for further inquiry only.
