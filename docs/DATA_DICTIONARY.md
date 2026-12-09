# Data Dictionary — BC Electricity Demand Forecasting & Reconciliation Pipeline

**Official Sources (Statistics Canada Open Licence):**
- Table `25-10-0015-01`: Electric power generation, monthly generation by type of electricity (`Megawatt hours`)
- Table `25-10-0016-01`: Electric power generation, monthly receipts, deliveries and availability (`Megawatt hours`)

**Scope:** British Columbia (`GEO = 'British Columbia'`), `2016-01` through `2026-09` (`129` consecutive months), plus `12`-month forward forecast (`2026-10` through `2027-09`).

---

## 1. `fact_bc_electricity_monthly.csv` / `dbo.fact_bc_electricity_monthly`

| Column | Type | Description |
| :--- | :--- | :--- |
| `Date_Key` | `DATE` (PK/FK) | First day of month (`YYYY-MM-01`), joins `dim_date.Date_Key` |
| `Year_Month` | `CHAR(7)` | `YYYY-MM` reporting period |
| `Year` / `Month_Num` | `INT` / `TINYINT` | Calendar year and month number (`1–12`) |
| `BC_Season` | `NVARCHAR(20)` | Utility load season: `Winter Peak` (Dec–Feb), `Spring Freshet` (Mar–May), `Summer` (Jun–Aug), `Fall` (Sep–Nov) |
| `Total_Generation_MWh` | `DECIMAL(14,2)` | Total BC domestic electricity generation (`25-10-0016-01`) |
| `Total_Receipts_Imports_MWh` | `DECIMAL(14,2)` | Total imports received from US & other Canadian provinces |
| `Receipts_From_US_MWh` / `Receipts_From_Provinces_MWh` | `DECIMAL(14,2)` | Breakdown of receipts by origin |
| `Total_Deliveries_Exports_MWh` | `DECIMAL(14,2)` | Total exports delivered to US & other Canadian provinces |
| `Deliveries_To_US_MWh` / `Deliveries_To_Provinces_MWh` | `DECIMAL(14,2)` | Breakdown of deliveries by destination |
| `Net_Imports_MWh` | `DECIMAL(14,2)` | `Total_Receipts_Imports_MWh - Total_Deliveries_Exports_MWh` (`>0` = Net Importer, `<0` = Net Exporter) |
| `Trade_Position` | `NVARCHAR(20)` | `'Net Importer'` or `'Net Exporter'` |
| `Demand_Available_MWh` / `Demand_Available_GWh` | `DECIMAL` | Published `Total electricity available for use within specific geographic border` (Provincial Demand; `GWh = MWh / 1000`) |
| `Hydro_MWh`, `Combustible_MWh`, `Wind_MWh`, `Solar_MWh` | `DECIMAL(14,2)` | Domestic generation by major source (`25-10-0015-01`) |
| `Hydro_Share_Pct` | `DECIMAL(6,2)` | `Hydro_MWh / Total_Generation_MWh * 100` |
| `Balance_Recon_Diff_MWh` | `DECIMAL(12,2)` | `Demand_Available_MWh - (Total_Generation_MWh + Total_Receipts - Total_Deliveries)` |
| `Cross_Table_Gen_Diff_MWh` | `DECIMAL(12,2)` | `Table 25-10-0016 Total Generation - Table 25-10-0015 Total All Types` |
| `Source_Sum_Diff_MWh` | `DECIMAL(12,2)` | `Table 25-10-0015 Total - SUM(Hydro + Combustible + Wind + Solar + Tidal + Other)` |
| `QA_Status` | `NVARCHAR(40)` | `'PASS'`, `'FLAG_BALANCE_DIFF'`, or `'FLAG_SOURCE_SUM'` |

---

## 2. Dimension & Forecast Tables

- **`dim_date.csv` (`2016-01-01` to `2027-12-01`)**: `Date_Key`, `Year_Month`, `Year`, `Month_Num`, `Month_Name`, `Quarter`, `BC_Season`, `BC_Fiscal_Year` (Apr–Mar BC fiscal year).
- **`dim_generation_source.csv`**: Maps `Source_Code` (`SRC_HYDRO`, `SRC_COMB`, `SRC_WIND`, `SRC_SOLAR`, `SRC_TIDAL`, `SRC_OTHER`) to `Source_Column`, `Source_Name`, `StatCan_Label`, `Renewable_Category`, and `Dispatch_Profile`.
- **`bc_generation_by_source_wide.csv`**: Intentionally wide source table (`Hydro_MWh`..`Other_MWh`) for demonstrating Power Query `Unpivot Columns` → Star Schema fact generation in Power BI Desktop.
- **`fact_demand_backtest_12m.csv` & `model_benchmark_summary.csv`**: 12-month holdout (`2025-10..2026-09`) actual vs. predicted demand across Seasonal Naive, Damped Holt-Winters ETS, Undamped Holt-Winters, and Linear Trend + Seasonal OLS (`MAPE`, `RMSE`, `MAE`, `Bias`).
- **`fact_demand_forecast_12m.csv`**: 12-month forward demand forecast (`2026-10..2027-09`) with `Forecast_Base_GWh`, `Challenger_Damped_HW_GWh`, `Scenario_High_Growth_Plus5Pct_GWh`, `Scenario_Mild_Weather_Minus5Pct_GWh`, `Lower_95_PI_GWh`, and `Upper_95_PI_GWh`.

---

## 3. Documented Official Statistics Canada QA Exceptions

| Month | QA Rule Triggered | Exact Variance | Root-Cause Documentation |
| :--- | :--- | :--- | :--- |
| **`2019-02`** | `FLAG_BALANCE_DIFF` | **`-70,931 MWh` (`-1.08%`)** | Official StatCan Table `25-10-0016-01` reports `Total generation = 6,644,727`, `Total receipts = 654,773`, `Total deliveries = 677,304` (computed balance `6,622,196 MWh`) vs. published `Available = 6,551,265 MWh`. Preserved verbatim without silent overriding and surfaced transparently in QA reports. |
| **`2026-08`** | `FLAG_SOURCE_SUM` | **`+2,389 MWh` (`+0.036%`)** | Preliminary recent month in Table `25-10-0015-01` where published `Total all types (6,627,220 MWh)` exceeds the sum of non-suppressed individual source components (`6,624,831 MWh`). |
