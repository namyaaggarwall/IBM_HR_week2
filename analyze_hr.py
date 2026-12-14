
from pathlib import Path
import math
import shutil
import pandas as pd
import numpy as np
from scipy import stats
import matplotlib.pyplot as plt
import seaborn as sns
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

BASE = Path(__file__).resolve().parent
DEFAULT_SOURCE = BASE / "data" / "WA_Fn-UseC_-HR-Employee-Attrition.csv"
PLOT_DIR = BASE / "charts"
PLOT_DIR.mkdir(exist_ok=True)
PALETTE = {"No": "#2E6F95", "Yes": "#D97757"}

def bh_adjust(p_values):
    """Benjamini-Hochberg adjusted p-values; preserves NaN positions."""
    p = np.asarray(p_values, dtype=float)
    out = np.full(p.shape, np.nan)
    valid = np.flatnonzero(np.isfinite(p))
    if not len(valid):
        return out
    order = valid[np.argsort(p[valid])]
    m = len(order)
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out[order] = np.minimum(ranked, 1.0)
    return out

def run_analysis(source=DEFAULT_SOURCE, output_dir=None, repo_dir=None):
    source = Path(source)
    repo_dir = Path(repo_dir or BASE)
    output_dir = Path(output_dir or BASE)
    output_dir.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(source)
    raw_shape = df.shape
    missing_cells = int(df.isna().sum().sum())
    duplicate_rows = int(df.duplicated().sum())
    unique_ids = bool(df["EmployeeNumber"].is_unique)
    # Match the Week 1 preparation summary: trim text, remove non-informative constants.
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype("string").str.strip()
    constants = [c for c in df.columns if df[c].nunique(dropna=False) <= 1]
    clean = df.drop(columns=constants).copy()
    clean_path = repo_dir / "data" / "hr_analysis_ready.csv"
    clean_path.parent.mkdir(parents=True, exist_ok=True)
    clean.to_csv(clean_path, index=False)

    # Descriptive statistics for meaningful numeric measures (IDs/constants excluded).
    numeric_cols = [c for c in clean.select_dtypes(include=np.number).columns if c != "EmployeeNumber"]
    desc_rows = []
    for col in numeric_cols:
        s = clean[col].dropna()
        desc_rows.append({"Variable": col, "N": int(s.size), "Mean": s.mean(), "SD": s.std(ddof=1),
                          "Median": s.median(), "Q1": s.quantile(.25), "Q3": s.quantile(.75),
                          "IQR": s.quantile(.75)-s.quantile(.25), "Min": s.min(), "Max": s.max(),
                          "Skewness": s.skew()})
    descriptive = pd.DataFrame(desc_rows)
    categorical = []
    for col in clean.select_dtypes(include=["object", "string"]).columns:
        counts = clean[col].value_counts(dropna=False)
        for value, count in counts.items():
            categorical.append({"Variable": col, "Category": str(value), "Count": int(count), "Percent": count/len(clean)})
    categories = pd.DataFrame(categorical)

    # Attrition comparisons: Welch's t-test for three pre-specified numeric measures.
    compare_vars = [c for c in ["Age", "MonthlyIncome", "YearsAtCompany", "YearsInCurrentRole", "JobSatisfaction"] if c in clean]
    t_rows = []
    for col in compare_vars:
        yes = clean.loc[clean.Attrition.eq("Yes"), col].dropna().astype(float)
        no = clean.loc[clean.Attrition.eq("No"), col].dropna().astype(float)
        test = stats.ttest_ind(yes, no, equal_var=False, nan_policy="omit")
        diff = yes.mean()-no.mean()
        se = math.sqrt(yes.var(ddof=1)/len(yes)+no.var(ddof=1)/len(no))
        df_w = (yes.var(ddof=1)/len(yes)+no.var(ddof=1)/len(no))**2 / ((yes.var(ddof=1)/len(yes))**2/(len(yes)-1)+(no.var(ddof=1)/len(no))**2/(len(no)-1))
        crit = stats.t.ppf(.975, df_w)
        t_rows.append({"Variable": col, "Attrition_Yes_N": len(yes), "Attrition_Yes_Mean": yes.mean(),
                       "Attrition_No_N": len(no), "Attrition_No_Mean": no.mean(), "Mean_Difference_Yes_minus_No": diff,
                       "Welch_t": test.statistic, "df": df_w, "p_value": test.pvalue,
                       "CI95_Lower": diff-crit*se, "CI95_Upper": diff+crit*se})
    ttests = pd.DataFrame(t_rows)
    if not ttests.empty:
        ttests["p_BH_adjusted"] = bh_adjust(ttests.p_value)

    # Pearson chi-square tests for association between attrition and selected categories.
    chi_vars = [c for c in ["OverTime", "Department", "BusinessTravel", "JobRole", "Gender", "MaritalStatus"] if c in clean]
    chi_rows = []
    for col in chi_vars:
        tab = pd.crosstab(clean[col], clean["Attrition"])
        chi2, p, dof, expected = stats.chi2_contingency(tab, correction=False)
        n = tab.to_numpy().sum()
        v = math.sqrt(chi2/(n*min(tab.shape[0]-1, tab.shape[1]-1)))
        chi_rows.append({"Variable": col, "N": int(n), "Chi_square": chi2, "df": dof, "p_value": p,
                         "Cramers_V": v, "Minimum_expected_count": expected.min()})
    chi = pd.DataFrame(chi_rows)
    if not chi.empty:
        chi["p_BH_adjusted"] = bh_adjust(chi.p_value)

    # Spearman relationships among ordinal satisfaction measures; robust to ordinal scales.
    corr_vars = [c for c in ["PerformanceRating", "JobInvolvement", "TrainingTimesLastYear", "YearsSinceLastPromotion",
                             "PercentSalaryHike", "EnvironmentSatisfaction", "JobSatisfaction",
                             "RelationshipSatisfaction", "WorkLifeBalance", "YearsAtCompany", "MonthlyIncome"] if c in clean]
    corr_rows = []
    for i, left in enumerate(corr_vars):
        for right in corr_vars[i+1:]:
            pair = clean[[left,right]].dropna()
            rho, p = stats.spearmanr(pair[left], pair[right])
            corr_rows.append({"Variable_1": left, "Variable_2": right, "N": len(pair), "Spearman_rho": rho, "p_value": p})
    correlations = pd.DataFrame(corr_rows)
    if not correlations.empty:
        correlations["p_BH_adjusted"] = bh_adjust(correlations.p_value)

    # Keep the distinct-value count visible so readers can assess rating scale variation.
    performance_nunique = int(clean["PerformanceRating"].nunique()) if "PerformanceRating" in clean else 0

    # Charts
    sns.set_theme(style="whitegrid", font_scale=1.0)
    fig, ax = plt.subplots(figsize=(8, 4.8))
    sns.histplot(clean["Age"], bins=18, color="#2E6F95", edgecolor="white", ax=ax)
    ax.set(title="Employee age distribution", xlabel="Age (years)", ylabel="Employees")
    fig.tight_layout(); fig.savefig(PLOT_DIR/"age_distribution.png", dpi=180); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.8))
    sns.boxplot(data=clean, x="Attrition", y="MonthlyIncome", order=["No","Yes"], hue="Attrition", hue_order=["No","Yes"], palette=PALETTE, legend=False, ax=ax)
    ax.set(title="Monthly income by attrition status", xlabel="Attrition", ylabel="Monthly income (dataset units)")
    fig.tight_layout(); fig.savefig(PLOT_DIR/"income_by_attrition.png", dpi=180); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.8))
    rates = clean.groupby("OverTime", observed=False)["Attrition"].apply(lambda s: s.eq("Yes").mean()).reindex(["No","Yes"])
    sns.barplot(x=rates.index, y=rates.values, color="#2E6F95", ax=ax)
    ax.set(title="Observed attrition share by overtime status", xlabel="Overtime", ylabel="Employees with attrition (%)")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda y, _: f"{y:.0%}"))
    for i, value in enumerate(rates.values): ax.text(i, value+.006, f"{value:.1%}", ha="center", fontsize=10)
    fig.tight_layout(); fig.savefig(PLOT_DIR/"attrition_by_overtime.png", dpi=180); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.8))
    sns.countplot(data=clean, x="PerformanceRating", color="#2E6F95", ax=ax)
    ax.set(title="Performance rating values in the dataset", xlabel="Performance rating", ylabel="Employees")
    fig.tight_layout(); fig.savefig(PLOT_DIR/"performance_rating_counts.png", dpi=180); plt.close(fig)

    # Excel analysis workbook with independently calculated raw outputs and summaries.
    workbook_path = output_dir / "IBM_HR_Week2_Statistical_Analysis.xlsx"
    with pd.ExcelWriter(workbook_path, engine="openpyxl") as writer:
        pd.DataFrame([
            ["Source file", source.name], ["Dataset page", "https://www.kaggle.com/datasets/pavansubhasht/ibm-hr-analytics-attrition-dataset"], ["Rows", raw_shape[0]], ["Original columns", raw_shape[1]],
            ["Missing cells", missing_cells], ["Exact duplicate rows", duplicate_rows], ["Unique EmployeeNumber", unique_ids],
            ["Constant columns removed in analysis-ready data", ", ".join(constants)],
            ["Analysis-ready rows", clean.shape[0]], ["Analysis-ready columns", clean.shape[1]],
            ["PerformanceRating distinct observed values", performance_nunique],
            ["Interpretation", "Observational, fictional benchmark data; associations do not imply causation."],
        ], columns=["Dataset and quality notes", "Value"]).to_excel(writer, sheet_name="Overview", index=False)
        descriptive.to_excel(writer, sheet_name="Numeric Summary", index=False)
        categories.to_excel(writer, sheet_name="Category Counts", index=False)
        ttests.to_excel(writer, sheet_name="Attrition Welch Tests", index=False)
        chi.to_excel(writer, sheet_name="Attrition Chi Square", index=False)
        correlations.to_excel(writer, sheet_name="Spearman Tests", index=False)
        clean.to_excel(writer, sheet_name="Analysis Ready Data", index=False)
    wb = load_workbook(workbook_path)
    for ws in wb.worksheets:
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="24516B")
            c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.row_dimensions[1].height = 30
        for col_cells in ws.columns:
            vals = [str(c.value) if c.value is not None else "" for c in list(col_cells)[:300]]
            width = min(max(max((len(v) for v in vals), default=8)+2, 12), 34)
            ws.column_dimensions[get_column_letter(col_cells[0].column)].width = width
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                if isinstance(cell.value, float): cell.number_format = "0.000"
    wb.save(workbook_path)

    # Counts and headline values are serialized for report generation and validation.
    overtime = clean.groupby("OverTime")["Attrition"].apply(lambda s: s.eq("Yes").mean())
    result = {
        "rows": len(clean), "original_columns": raw_shape[1], "analysis_columns": clean.shape[1],
        "missing_cells": missing_cells, "duplicate_rows": duplicate_rows, "unique_employee_number": unique_ids,
        "constant_columns_removed": constants, "attrition_yes_count": int(clean.Attrition.eq("Yes").sum()),
        "attrition_rate": float(clean.Attrition.eq("Yes").mean()),
        "age_mean": float(clean.Age.mean()), "age_median": float(clean.Age.median()),
        "income_mean": float(clean.MonthlyIncome.mean()), "income_median": float(clean.MonthlyIncome.median()),
        "performance_rating_unique": performance_nunique,
        "performance_rating_values": {str(k): int(v) for k,v in clean.PerformanceRating.value_counts().sort_index().items()},
        "overtime_attrition_rates": {str(k): float(v) for k,v in overtime.items()},
        "welch_tests": ttests.replace({np.nan: None}).to_dict(orient="records"),
        "chi_square_tests": chi.replace({np.nan: None}).to_dict(orient="records"),
        "spearman_tests": correlations.replace({np.nan: None}).to_dict(orient="records"),
        "workbook": workbook_path.name,
    }
    return result

if __name__ == "__main__":
    print(run_analysis())
