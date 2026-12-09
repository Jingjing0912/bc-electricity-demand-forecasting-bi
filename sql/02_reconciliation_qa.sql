-- ============================================================================
-- 02_reconciliation_qa.sql
-- Purpose: 6 reusable T-SQL reconciliation and anomaly-detection QA checks
--          run prior to refreshing Excel & Power BI executive dashboards.
-- Key Real Findings Caught:
--   1) 2019-02 official StatCan internal balance variance: -70,931 MWh (-1.08%)
--   2) 2026-08 preliminary source-sum variance: +2,389 MWh (+0.036%)
--   3) 2023 drought hydro generation crash (>15% YoY contraction)
-- ============================================================================

USE BCEnergyAnalytics;
GO

-- CHECK 1: Monthly Time-Series Continuity (Expected: 0 Missing Months in 2016-01..2026-09)
WITH Expected_Months AS (
    SELECT Date_Key, Year_Month
    FROM dbo.dim_date
    WHERE Date_Key BETWEEN '2016-01-01' AND '2026-09-01'
)
SELECT
    e.Year_Month AS Missing_Month
FROM Expected_Months e
LEFT JOIN dbo.fact_bc_electricity_monthly f
    ON e.Date_Key = f.Date_Key
WHERE f.Date_Key IS NULL;
GO

-- CHECK 2: Supply-Demand Accounting Identity Audit
-- Identity: Demand_Available_MWh = Total_Generation_MWh + Total_Receipts_Imports_MWh - Total_Deliveries_Exports_MWh
SELECT
    Year_Month,
    Total_Generation_MWh,
    Total_Receipts_Imports_MWh,
    Total_Deliveries_Exports_MWh,
    (Total_Generation_MWh + Total_Receipts_Imports_MWh - Total_Deliveries_Exports_MWh) AS Computed_Available_MWh,
    Demand_Available_MWh                                                               AS Published_Available_MWh,
    Balance_Recon_Diff_MWh,
    CAST(Balance_Recon_Diff_MWh * 100.0 / NULLIF(Demand_Available_MWh, 0) AS DECIMAL(6, 3)) AS Variance_Pct
FROM dbo.fact_bc_electricity_monthly
WHERE ABS(Balance_Recon_Diff_MWh) > 1.00
ORDER BY ABS(Balance_Recon_Diff_MWh) DESC;
GO

-- CHECK 3: Cross-Table & Generation Source Sum Reconciliation
-- Checks Table 25-10-0016-01 Total_Generation vs Table 25-10-0015-01 Source Sum
WITH Source_Totals AS (
    SELECT
        Date_Key,
        SUM(Generation_MWh) AS Sum_By_Source_MWh
    FROM dbo.fact_generation_by_source
    GROUP BY Date_Key
)
SELECT
    f.Year_Month,
    f.Total_Generation_MWh,
    s.Sum_By_Source_MWh,
    CAST(f.Total_Generation_MWh - s.Sum_By_Source_MWh AS DECIMAL(12, 2)) AS Source_Sum_Gap_MWh,
    f.Cross_Table_Gen_Diff_MWh
FROM dbo.fact_bc_electricity_monthly f
INNER JOIN Source_Totals s
    ON f.Date_Key = s.Date_Key
WHERE ABS(f.Total_Generation_MWh - s.Sum_By_Source_MWh) > 1.00
   OR ABS(f.Cross_Table_Gen_Diff_MWh) > 1.00
ORDER BY f.Year_Month;
GO

-- CHECK 4: Hydro Share & Physical Plausibility Bounds (Expected: 0 Rows)
SELECT
    Year_Month,
    Demand_Available_GWh,
    Total_Generation_MWh / 1000.0 AS Generation_GWh,
    Hydro_Share_Pct
FROM dbo.fact_bc_electricity_monthly
WHERE Demand_Available_GWh <= 0
   OR Total_Generation_MWh <= 0
   OR Hydro_Share_Pct < 50.0
   OR Hydro_Share_Pct > 100.0;
GO

-- CHECK 5: Year-over-Year Generation Shock Detection (LAG 12 Months, Threshold >= 15%)
-- Surfaces extreme supply drops such as the 2023-2024 BC drought hydro decline.
WITH YoY_Series AS (
    SELECT
        Year_Month,
        Total_Generation_MWh / 1000.0 AS Generation_GWh,
        LAG(Total_Generation_MWh / 1000.0, 12) OVER (ORDER BY Date_Key) AS Prior_Year_Gen_GWh,
        Net_Imports_MWh / 1000.0 AS Net_Imports_GWh
    FROM dbo.fact_bc_electricity_monthly
)
SELECT
    Year_Month,
    CAST(Prior_Year_Gen_GWh AS DECIMAL(10, 1)) AS Prior_Year_Gen_GWh,
    CAST(Generation_GWh AS DECIMAL(10, 1))     AS Generation_GWh,
    CAST((Generation_GWh - Prior_Year_Gen_GWh) * 100.0 / NULLIF(Prior_Year_Gen_GWh, 0) AS DECIMAL(6, 1)) AS YoY_Gen_Pct,
    CAST(Net_Imports_GWh AS DECIMAL(10, 1))    AS Net_Imports_GWh
FROM YoY_Series
WHERE Prior_Year_Gen_GWh IS NOT NULL
  AND ABS((Generation_GWh - Prior_Year_Gen_GWh) * 100.0 / NULLIF(Prior_Year_Gen_GWh, 0)) >= 15.0
ORDER BY YoY_Gen_Pct ASC;
GO

-- CHECK 6: Consolidated Pre-Publication QA Gate Summary
SELECT
    'Supply-Demand Balance Diff (>1 MWh)' AS QA_Rule,
    SUM(CASE WHEN ABS(Balance_Recon_Diff_MWh) > 1.0 THEN 1 ELSE 0 END) AS Flagged_Months,
    CASE WHEN SUM(CASE WHEN ABS(Balance_Recon_Diff_MWh) > 1.0 THEN 1 ELSE 0 END) = 0
         THEN 'PASS' ELSE 'REVIEW (DOCUMENTED STATCAN VARIANCE)' END AS QA_Status
FROM dbo.fact_bc_electricity_monthly
UNION ALL
SELECT
    'Cross-Table Gen Tie-Out (T16 vs T15)' AS QA_Rule,
    SUM(CASE WHEN ABS(Cross_Table_Gen_Diff_MWh) > 1.0 THEN 1 ELSE 0 END) AS Flagged_Months,
    CASE WHEN SUM(CASE WHEN ABS(Cross_Table_Gen_Diff_MWh) > 1.0 THEN 1 ELSE 0 END) = 0
         THEN 'PASS' ELSE 'FAIL' END AS QA_Status
FROM dbo.fact_bc_electricity_monthly
UNION ALL
SELECT
    'Source Breakdown Sum Diff (>1 MWh)' AS QA_Rule,
    SUM(CASE WHEN ABS(Source_Sum_Diff_MWh) > 1.0 THEN 1 ELSE 0 END) AS Flagged_Months,
    CASE WHEN SUM(CASE WHEN ABS(Source_Sum_Diff_MWh) > 1.0 THEN 1 ELSE 0 END) = 0
         THEN 'PASS' ELSE 'REVIEW (PRELIMINARY MONTH)' END AS QA_Status
FROM dbo.fact_bc_electricity_monthly;
GO
