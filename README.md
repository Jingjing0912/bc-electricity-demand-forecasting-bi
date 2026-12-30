# British Columbia Electricity Demand Forecasting, Reconciliation & BI Analytics

[![Python](https://img.shields.io/badge/Python-Stdlib%20ETL%20%26%20Forecasting-3776AB?logo=python&logoColor=white)](#repository-structure)
[![SQL Server](https://img.shields.io/badge/MS%20SQL%20Server-Star%20Schema%20%26%20QA-CC2927?logo=microsoftsqlserver&logoColor=white)](#repository-structure)
[![Excel](https://img.shields.io/badge/Microsoft%20Excel-KPI%20%26%20Scenario%20Workbook-217346?logo=microsoftexcel&logoColor=white)](#repository-structure)
[![Power BI](https://img.shields.io/badge/Power%20BI-Star%20Schema%2C%20Power%20Query%20%26%20DAX-F2C811?logo=powerbi&logoColor=black)](#interactive-power-bi-executive-dashboard)

End-to-end **Python + Microsoft SQL Server (T-SQL) + Native Microsoft Excel + Power BI Desktop** analytics repository analysing **129 consecutive months (`2016-01` to `2026-09`)** of official Statistics Canada electricity generation, cross-border trade (US & interprovincial imports/exports), and provincial demand for **British Columbia**, paired with a leak-free **12-month out-of-sample forecasting backtest** and **2026–2027 scenario model**.

> **Official Data Sources (Statistics Canada Open Licence):**  
> - [Table 25-10-0015-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=2510001501) — Electric power generation, monthly generation by type of electricity  
> - [Table 25-10-0016-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=2510001601) — Electric power generation, monthly receipts, deliveries and availability

---

## Architecture & End-to-End Pipeline

```mermaid
flowchart LR
    A["Statistics Canada Raw CSVs<br/>25-10-0015-01 & 25-10-0016-01<br/>(BC, 2016-01 to 2026-09)"] --> B["python/01_etl_reconcile.py<br/>Star Schema prep & 3-way<br/>accounting reconciliation QA"]
    B --> C["python/02_forecast_demand.py<br/>4-model 12M holdout backtest<br/>& 2026-10..2027-09 scenarios"]
    B --> D["sql/01–03 T-SQL Scripts<br/>Star Schema, 6 QA gates &<br/>Rolling-12M / YoY views"]
    C --> E["Native Excel Executive Workbook<br/>SUMIFS, COUNTIFS, INDEX/MATCH,<br/>IFS, PivotTable & Chart"]
    C --> F["Power BI Desktop Report<br/>Power Query Unpivot/Merge,<br/>Star Schema & 11 DAX Measures"]
```

---

## Interactive Power BI Executive Dashboard

Built in **Power BI Desktop** on top of a clean **Star Schema** (`Dim_Date` & `Dim_Generation_Source` → `Fact_BC_Electricity_Monthly`, Power Query-unpivoted & merged `Fact_Generation_By_Source`, and `Fact_Demand_Forecast_12M`) with **11 custom DAX measures** (`DIVIDE`, `CALCULATE`/`ALL`, `TREATAS`+`EDATE` YoY %, Rolling 12M Avg, `RANKX`, and `SWITCH` scenario toggles).

### Page 1 — BC Grid, Hydro Generation & Drought Trade Shift (2016–2026)
![Power BI Page 1 — BC Grid & Drought Trade Shift](outputs/powerbi_page1_grid_trade_shift.jpg)

### Page 2 — 12-Month Demand Forecast (95% PI), Scenario Toggle & Data QA Monitor
![Power BI Page 2 — 12-Month Forecast & QA Monitor](outputs/powerbi_page2_forecast_qa_monitor.jpg)

---

## Headline Business & Data-Quality Findings (BC, 2016–2026)

### 1. Supply-Demand Regime Shift: Drought Import Surge (2023–2025) → Hydro Rebound (2026 YTD)
- **Hydro-Dominated Grid:** Hydroelectricity supplies **87.5%–91.1%** of BC's total annual generation.
- **2023–2024 Drought Shock:** Domestic BC generation fell **-18.5%** from `68,833.6 GWh` (2022) to **`56,103.0 GWh` (2023)** and `59,043.9 GWh` (2024), flipping BC from a historical net exporter (`-5,400` to `-6,858 GWh/yr`) into a major net importer: **`+11,167.1 GWh` (2023)** and **`+10,208.1 GWh` (2024 — net importer in all 12 of 12 months)**.
- **Peak Annual Demand & 2026 Rebound:** Provincial demand reached a full-year high of **`70,200.1 GWh` in 2025** (`+5,662.4 GWh` net imports). Across **Jan–Sep 2026 (9 months YTD)**, hydro share climbed to **`91.1%`** (`57,564.0 GWh` generated), returning BC to a **net exporter (`-6,087.1 GWh` YTD)**.

### 2. Automated Multi-Table Reconciliation QA Catches
Across **129 consecutive months (`2016-01` to `2026-09`)**:
- **Cross-Table Tie-Out (`Table 25-10-0016-01 Total generation` vs. `Table 25-10-0015-01 Total all types`):** **129 / 129 months** tie to exactly `0.0 MWh` (`100%` match).
- **Internal Accounting Balance (`Demand = Generation + Receipts - Deliveries`):** **128 / 129 months** tie to `0.0 MWh`; automated QA flagged **1 genuine published Statistics Canada variance in `2019-02`** (`-70,931 MWh`, or `-1.08%`: computed `6,622,196 MWh` vs. published `6,551,265 MWh`).
- **Source-Mix Sum Check (`Hydro + Combustible + Wind + Solar + Tidal + Other == Total Generation`):** **128 / 129 months** tie to `0.0 MWh`; automated QA flagged **1 preliminary-month variance in `2026-08`** (`+2,389 MWh`, or `+0.036%`).

---

## 12-Month Out-of-Sample Forecasting Backtest (`2025-10` → `2026-09`)

All parameters (`alpha`, `beta`, `gamma`, `phi`) were grid-searched strictly inside the training window (`2016-01` to `2025-09`) with **zero holdout leakage**:

| Model | Hyperparameters / Spec | Holdout MAPE (%) | Holdout RMSE (GWh) | Holdout MAE (GWh) | Bias (GWh) | Role |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Seasonal Naive (Baseline)** | `Lag = 12` | **2.21%** | **182.99** | **129.27** | **-4.08** | **Champion** |
| **Damped Holt-Winters ETS** | `α=0.1, β=0.05, γ=0.5, φ=0.9` | 2.89% | 201.16 | 171.14 | +69.67 | Challenger |
| **Holt-Winters Multiplicative** | `α=0.1, β=0.05, γ=0.5` | 3.14% | 236.74 | 188.68 | +144.68 | Benchmarked |
| **Linear Trend + Seasonal OLS** | Trend + 11 Month Dummies | 3.37% | 243.14 | 189.86 | -134.22 | Benchmarked |

> **Why Disciplined Model Selection Matters:** Adding trend damping (`φ=0.9`) reduced undamped Holt-Winters RMSE by **15.0%** (`236.74 → 201.16 GWh`) and halved positive bias. However, because BC load plateaued near `~70,000 GWh/yr` during 2025–2026, the parsimonious **Seasonal Naive** benchmark achieved the lowest holdout error (**`2.21%` MAPE**) and was selected as Champion, while **Damped Holt-Winters** is retained as Challenger for trend monitoring.

### 12-Month Forward Demand Outlook (`2026-10` → `2027-09`)
- **Base Forecast (Champion):** **`69,975.9 GWh`** *(Challenger Damped HW: `70,586.1 GWh`)*
- **Planning Scenarios:** High Growth (+5%) = **`73,474.7 GWh`** · Mild Weather (-5%) = **`66,477.1 GWh`**
- **Forecast Winter Peak:** **`2027-01`** at **`6,832.1 GWh`** (`95%` empirical PI: `6,452.6 – 7,211.7 GWh`)

---

## Repository Structure

```text
bc-electricity-demand-forecasting-bi/
├── README.md                                  # Executive findings, backtest table & setup guide
├── .gitignore
├── data/
│   ├── raw/                                   # Verbatim Statistics Canada BC CSV slices (2016-01..2026-09)
│   │   ├── statcan_25100015_bc.csv
│   │   └── statcan_25100016_bc.csv
│   └── curated/                               # Reproducible Star Schema & forecast outputs
│       ├── dim_date.csv
│       ├── dim_generation_source.csv
│       ├── fact_bc_electricity_monthly.csv
│       ├── bc_generation_by_source_wide.csv   # Wide source matrix for Power Query Unpivot
│       ├── fact_generation_by_source_long.csv
│       ├── fact_demand_backtest_12m.csv
│       ├── fact_demand_forecast_12m.csv
│       ├── model_benchmark_summary.csv
│       └── qa_reconciliation_audit.csv
├── python/
│   ├── 01_etl_reconcile.py                    # Zero-dependency ETL & 3-way reconciliation QA
│   ├── 02_forecast_demand.py                  # Leak-free 4-model backtest & 12-month forecast
│   └── 03_build_excel_template.py             # Generates real-data native .xlsx workbook
├── sql/
│   ├── 01_create_tables.sql                   # MS SQL Server Star Schema DDL & BULK INSERT
│   ├── 02_reconciliation_qa.sql               # 6 reusable T-SQL QA & shock-detection gates
│   └── 03_analysis_views.sql                  # Rolling-12M, YoY, peak-rank & actual-vs-forecast views
├── excel/
│   ├── BC_Electricity_Executive_Dashboard.xlsx # Completed interactive Excel KPI, QA, Scenario & Pivot dashboard
│   └── BC_Electricity_Executive_Template.xlsx  # Blank reproducible starter template generated by Python
├── powerbi/
│   └── measures.dax                           # 11 production DAX measures (YoY, Rolling 12M, Scenario SWITCH, QA)
├── outputs/
│   ├── powerbi_page1_grid_trade_shift.jpg     # Power BI Page 1: Annual Demand vs. Net Imports & Generation Mix
│   └── powerbi_page2_forecast_qa_monitor.jpg  # Power BI Page 2: 12M Forecast (95% PI), Scenario Toggle & Model Benchmark
└── docs/
    ├── DATA_DICTIONARY.md                     # Star Schema column definitions & QA exception log
    └── EXCEL_AND_POWERBI_BUILD_GUIDE.md       # Step-by-step Excel + Power BI Desktop build guide
```

---

## How to Reproduce (Zero External Python Dependencies)

```bash
python3 python/01_etl_reconcile.py
python3 python/02_forecast_demand.py
python3 python/03_build_excel_template.py
```

1. **SQL Server:** Execute `sql/01_create_tables.sql` → `sql/02_reconciliation_qa.sql` → `sql/03_analysis_views.sql` in SSMS or Azure Data Studio.
2. **Excel:** Open the completed **`excel/BC_Electricity_Executive_Dashboard.xlsx`** to explore the dynamic `Executive_Dashboard` (`SUMIFS`, `COUNTIFS`, `INDEX/MATCH`, `IF/IFS/IFERROR`, `MAX`, Data Validation year & scenario selectors) and `Pivot_Analysis` tab (dual-axis Combo PivotChart + `BC_Season` & `Trade_Position` Slicers), or rebuild from `excel/BC_Electricity_Executive_Template.xlsx` using `docs/EXCEL_AND_POWERBI_BUILD_GUIDE.md` Part 1.
3. **Optional Power BI Desktop Setup:** Connect to `data/curated/` (`bc_generation_by_source_wide.csv`, `fact_bc_electricity_monthly.csv`, `dim_date.csv`, `dim_generation_source.csv`, `fact_demand_forecast_12m.csv`), follow Part 2 of `docs/EXCEL_AND_POWERBI_BUILD_GUIDE.md`, and load `powerbi/measures.dax`.

---

## Author

**Jingjing Zhang** — Data & Business Intelligence Analyst (Burnaby, BC)  
[GitHub](https://github.com/Jingjing0912) · [LinkedIn](https://www.linkedin.com/in/jingjing-zhang-data) · [Tableau Public](https://public.tableau.com/app/profile/jingjing.zhang6933)
