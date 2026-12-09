-- ============================================================================
-- 03_analysis_views.sql
-- Purpose: Curated T-SQL analytical views powering Power BI and Excel reporting
--          (Rolling 12-Month trends, YoY deltas, peak rankings, and forecasts).
-- ============================================================================

USE BCEnergyAnalytics;
GO

-- VIEW 1: Monthly Demand, Rolling 12-Month Trend & YoY Variance
DROP VIEW IF EXISTS dbo.vw_bc_electricity_trends;
GO

CREATE VIEW dbo.vw_bc_electricity_trends AS
WITH Base AS (
    SELECT
        f.Date_Key,
        f.Year_Month,
        d.Year,
        d.Month_Num,
        d.Quarter,
        d.BC_Season,
        d.BC_Fiscal_Year,
        f.Demand_Available_GWh,
        CAST(f.Total_Generation_MWh / 1000.0 AS DECIMAL(12, 3))       AS Generation_GWh,
        CAST(f.Net_Imports_MWh / 1000.0 AS DECIMAL(12, 3))            AS Net_Imports_GWh,
        f.Trade_Position,
        f.Hydro_Share_Pct,
        f.Balance_Recon_Diff_MWh,
        f.QA_Status,
        LAG(f.Demand_Available_GWh, 12) OVER (ORDER BY f.Date_Key)    AS Prior_Year_Demand_GWh,
        AVG(f.Demand_Available_GWh) OVER (
            ORDER BY f.Date_Key
            ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
        )                                                             AS Rolling_12M_Avg_Demand_GWh,
        DENSE_RANK() OVER (
            PARTITION BY d.Year
            ORDER BY f.Demand_Available_GWh DESC
        )                                                             AS Annual_Peak_Month_Rank
    FROM dbo.fact_bc_electricity_monthly f
    INNER JOIN dbo.dim_date d
        ON f.Date_Key = d.Date_Key
)
SELECT
    *,
    CAST(
        (Demand_Available_GWh - Prior_Year_Demand_GWh) * 100.0
        / NULLIF(Prior_Year_Demand_GWh, 0)
        AS DECIMAL(6, 2)
    ) AS Demand_YoY_Pct
FROM Base;
GO

-- VIEW 2: Annual BC Supply, Demand & Net Trade Balance Summary
DROP VIEW IF EXISTS dbo.vw_bc_annual_trade_summary;
GO

CREATE VIEW dbo.vw_bc_annual_trade_summary AS
SELECT
    Year,
    COUNT(*)                                                          AS Months_Reported,
    CAST(SUM(Demand_Available_GWh) AS DECIMAL(12, 1))                 AS Annual_Demand_GWh,
    CAST(SUM(Total_Generation_MWh) / 1000.0 AS DECIMAL(12, 1))        AS Annual_Generation_GWh,
    CAST(SUM(Net_Imports_MWh) / 1000.0 AS DECIMAL(12, 1))             AS Annual_Net_Imports_GWh,
    CAST(SUM(Hydro_MWh) * 100.0 / NULLIF(SUM(Total_Generation_MWh), 0) AS DECIMAL(5, 1)) AS Hydro_Share_Pct,
    CASE WHEN SUM(Net_Imports_MWh) > 0 THEN 'Net Importer' ELSE 'Net Exporter' END AS Annual_Trade_Position
FROM dbo.fact_bc_electricity_monthly
GROUP BY Year;
GO

-- VIEW 3: Unified Actuals + 12-Month Forward Forecast Spine for BI Time-Series Charts
DROP VIEW IF EXISTS dbo.vw_bc_demand_actual_vs_forecast;
GO

CREATE VIEW dbo.vw_bc_demand_actual_vs_forecast AS
SELECT
    Date_Key,
    Year_Month,
    'Actual'                  AS Series_Type,
    Demand_Available_GWh      AS Demand_GWh,
    NULL                      AS Forecast_High_GWh,
    NULL                      AS Forecast_Mild_GWh,
    NULL                      AS Lower_95_PI_GWh,
    NULL                      AS Upper_95_PI_GWh
FROM dbo.fact_bc_electricity_monthly
UNION ALL
SELECT
    Date_Key,
    Year_Month,
    'Forecast (Base)'                     AS Series_Type,
    Forecast_Base_GWh                     AS Demand_GWh,
    Scenario_High_Growth_Plus5Pct_GWh     AS Forecast_High_GWh,
    Scenario_Mild_Weather_Minus5Pct_GWh   AS Forecast_Mild_GWh,
    Lower_95_PI_GWh,
    Upper_95_PI_GWh
FROM dbo.fact_demand_forecast_12m;
GO
