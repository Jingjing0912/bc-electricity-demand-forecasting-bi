# Part 1 (Mac Excel) & Part 2 (Windows Power BI Desktop) Build Guide

This walkthrough turns your **Excel & Power BI learning** directly into the finished deliverables inside `bc-electricity-demand-forecasting-bi`.

---

## Part 1 (Mac Microsoft Excel — Complete Today!): Executive KPI, QA & Scenario Workbook

Open `excel/BC_Electricity_Executive_Template.xlsx` in Microsoft Excel on Mac.

### Step 1: Complete `Executive_Dashboard` Yellow Formula Cells (`B2:B21`)
1. **Cell `B2` (Year Data Validation):** Select `B2` → `Data → Data Validation` → Allow: `Whole number`, Minimum `2016`, Maximum `2026` (keep `2024` as initial value to verify checkpoints).
2. **Annual Dynamic KPIs (`SUMIFS`, `IF`, `IFERROR`, `COUNTIFS`):**
   - `B3`: `=SUMIFS(Fact_Monthly!P2:P130, Fact_Monthly!C2:C130, B2)` → Verify **`69,252.0`**
   - `B4`: `=SUMIFS(Fact_Monthly!F2:F130, Fact_Monthly!C2:C130, B2)/1000` → Verify **`59,043.9`**
   - `B5`: `=SUMIFS(Fact_Monthly!M2:M130, Fact_Monthly!C2:C130, B2)/1000` → Verify **`10,208.1`**
   - `B6`: `=IF(B5>0, "Net Importer", "Net Exporter")` → Verify **`Net Importer`**
   - `B7`: `=IFERROR(SUMIFS(Fact_Monthly!Q2:Q130, Fact_Monthly!C2:C130, B2)/SUMIFS(Fact_Monthly!F2:F130, Fact_Monthly!C2:C130, B2), 0)` → Format as `%`, verify **`87.61%`**
   - `B8`: `=COUNTIFS(Fact_Monthly!C2:C130, B2, Fact_Monthly!N2:N130, "Net Importer")` → Verify **`12`**
3. **129-Month Reconciliation QA Audit (`COUNTA`, `COUNTIF`, `XLOOKUP`):**
   - `B11`: `=COUNTA(Fact_Monthly!B2:B130)` → Verify **`129`**
   - `B12`: `=COUNTIF(Fact_Monthly!Y2:Y130, "<>PASS")` → Verify **`2`**
   - `B13`: `=XLOOKUP("2019-02", Fact_Monthly!B2:B130, Fact_Monthly!V2:V130, "Not Found")` → Verify **`-70,931`**
   - `B14`: `=XLOOKUP("2026-08", Fact_Monthly!B2:B130, Fact_Monthly!X2:X130, "Not Found")` → Verify **`2,389`**
4. **12-Month Forecast Scenario Selector (`Data Validation`, `IFS`, `MAX`, `INDEX/MATCH`, `XLOOKUP`):**
   - Select **`B17`** → `Data → Data Validation` → Allow: `List`, Source: `Base,High (+5%),Mild (-5%)` → OK.
   - `B18`: `=IFS(B17="High (+5%)", SUM(Forecast_12M!G2:G13), B17="Mild (-5%)", SUM(Forecast_12M!H2:H13), TRUE, SUM(Forecast_12M!E2:E13))` → Verify **`69,975.9`** (Base) / **`73,474.7`** (High) / **`66,477.1`** (Mild).
   - `B19`: `=MAX(Forecast_12M!E2:E13)` → Verify **`6,832.1`**
   - `B20`: `=INDEX(Forecast_12M!B2:B13, MATCH(B19, Forecast_12M!E2:E13, 0))` → Verify **`2027-01`**
   - `B21`: `=XLOOKUP("YES", Model_Benchmark!G2:G5, Model_Benchmark!C2:C5, "Not Found")` → Verify **`2.21`**

### Step 2: Add Conditional Formatting & Pivot Dashboard Tab
1. On `Fact_Monthly`, select `N2:N130` (`Trade_Position`) → `Conditional Formatting → Highlight Cells Rules → Text that Contains`: highlight `Net Importer` in light red and `Net Exporter` in light green.
2. Select `Y2:Y130` (`QA_Status`) → highlight anything not equal to `PASS` in amber/red so `2019-02` and `2026-08` jump out visually.
3. Convert `Fact_Monthly` to an Excel Table (`Cmd + T`), then `Insert → PivotTable` on a new tab named **`Pivot_Analysis`**:
   - **Pivot 1 (Annual Regime Shift):** Rows = `Year`, Values = `Sum of Demand_Available_GWh`, `Sum of Net_Imports_MWh`, `Average of Hydro_Share_Pct` + insert a **Combo PivotChart** (Bars for Demand, Line for Net Imports) + **Slicer** on `BC_Season` and `Trade_Position`!
4. Save completed file as **`excel/BC_Electricity_Executive_Dashboard.xlsx`** and commit to GitHub!

---

## Part 2 (Windows VM Power BI Desktop — Complete Once Installed!): Star Schema, Power Query & DAX

1. **Get Data (`data/curated/`):** Load `dim_date.csv`, `dim_generation_source.csv`, `fact_bc_electricity_monthly.csv`, `bc_generation_by_source_wide.csv`, and `fact_demand_forecast_12m.csv` → click **`Transform Data`** (Power Query Editor).
2. **Power Query Transformations (Demonstrating `Unpivot`, `Merge`, Cleaning):**
   - Select `bc_generation_by_source_wide` → select `Date_Key` & `Year_Month` → `Transform → Unpivot Other Columns` → rename `Attribute` to `Source_Column`, `Value` to `Generation_MWh` (`Decimal Number`).
   - Click `Home → Merge Queries` → merge `bc_generation_by_source_wide` (`Source_Column`) with `dim_generation_source` (`Source_Column`, Left Outer) → expand `Source_Code` → rename query to **`Fact_Generation_By_Source`**.
   - Click **`Close & Apply`**.
3. **Model View (Star Schema Relationships):**
   - Mark `Dim_Date` as Date Table (`Date_Key`).
   - Verify 1-to-many (`1:*`) single-direction relationships from `Dim_Date[Date_Key]` to all 3 fact tables, and from `Dim_Generation_Source[Source_Code]` to `Fact_Generation_By_Source[Source_Code]`.
4. **Create `Scenario_Parameter` Table & Load DAX (`powerbi/measures.dax`):**
   - Click `Enter Data` → single column `Scenario` with 3 rows: `Base`, `High Growth (+5%)`, `Mild Weather (-5%)` → name table `Scenario_Parameter`.
   - Create a dedicated `_Measures` table and copy in all 10 measures from `powerbi/measures.dax`.
5. **Build 2 Clean Report Pages & Export Screenshots:**
   - **Page 1 (`BC Grid & Drought Trade Shift`):** KPI cards (`Total Demand`, `Hydro Share %`, `Net Imports`, `Recon Flagged Months`), monthly line chart (`Demand` + `Rolling 12M Avg`), stacked area by `Source_Name`, and annual Net Imports bar chart.
   - **Page 2 (`12-Month Forecast & QA Monitor`):** Actual vs. Forecast line chart with Scenario Slicer (`Base / High / Mild`), 4-Model Backtest accuracy table (`MAPE = 2.21%`), and QA Reconciliation Exception table highlighting `2019-02` (`-70,931 MWh`) and `2026-08` (`+2,389 MWh`).
   - Save as `powerbi/BC_Electricity_Analytics.pbix`, export 2 high-res screenshots to `outputs/`, and embed them in `README.md`!
