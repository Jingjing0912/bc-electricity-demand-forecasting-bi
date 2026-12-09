-- ============================================================================
-- 01_create_tables.sql
-- Purpose: Create BCEnergyAnalytics Star Schema in Microsoft SQL Server (T-SQL)
--          for Statistics Canada BC monthly electricity data (2016-01..2026-09).
-- ============================================================================

IF DB_ID(N'BCEnergyAnalytics') IS NULL
BEGIN
    CREATE DATABASE BCEnergyAnalytics;
END;
GO

USE BCEnergyAnalytics;
GO

DROP TABLE IF EXISTS dbo.fact_generation_by_source;
DROP TABLE IF EXISTS dbo.fact_demand_forecast_12m;
DROP TABLE IF EXISTS dbo.fact_bc_electricity_monthly;
DROP TABLE IF EXISTS dbo.dim_generation_source;
DROP TABLE IF EXISTS dbo.dim_date;
GO

CREATE TABLE dbo.dim_date (
    Date_Key        DATE          NOT NULL PRIMARY KEY,
    Year_Month      CHAR(7)       NOT NULL UNIQUE,
    Year            INT           NOT NULL,
    Month_Num       TINYINT       NOT NULL,
    Month_Name      CHAR(3)       NOT NULL,
    Quarter         CHAR(2)       NOT NULL,
    BC_Season       NVARCHAR(20)  NOT NULL,
    BC_Fiscal_Year  NVARCHAR(12)  NOT NULL
);
GO

CREATE TABLE dbo.dim_generation_source (
    Source_Code        NVARCHAR(20)  NOT NULL PRIMARY KEY,
    Source_Column      NVARCHAR(50)  NOT NULL,
    Source_Name        NVARCHAR(100) NOT NULL,
    StatCan_Label      NVARCHAR(150) NOT NULL,
    Renewable_Category NVARCHAR(30)  NOT NULL,
    Dispatch_Profile   NVARCHAR(50)  NOT NULL
);
GO

CREATE TABLE dbo.fact_bc_electricity_monthly (
    Date_Key                     DATE           NOT NULL PRIMARY KEY
        FOREIGN KEY REFERENCES dbo.dim_date (Date_Key),
    Year_Month                   CHAR(7)        NOT NULL,
    Year                         INT            NOT NULL,
    Month_Num                    TINYINT        NOT NULL,
    BC_Season                    NVARCHAR(20)   NOT NULL,
    Total_Generation_MWh         DECIMAL(14, 2) NOT NULL,
    Total_Receipts_Imports_MWh   DECIMAL(14, 2) NOT NULL,
    Receipts_From_US_MWh         DECIMAL(14, 2) NOT NULL,
    Receipts_From_Provinces_MWh  DECIMAL(14, 2) NOT NULL,
    Total_Deliveries_Exports_MWh DECIMAL(14, 2) NOT NULL,
    Deliveries_To_US_MWh         DECIMAL(14, 2) NOT NULL,
    Deliveries_To_Provinces_MWh  DECIMAL(14, 2) NOT NULL,
    Net_Imports_MWh              DECIMAL(14, 2) NOT NULL,
    Trade_Position               NVARCHAR(20)   NOT NULL,
    Demand_Available_MWh         DECIMAL(14, 2) NOT NULL,
    Demand_Available_GWh         DECIMAL(12, 3) NOT NULL,
    Hydro_MWh                    DECIMAL(14, 2) NOT NULL,
    Combustible_MWh              DECIMAL(14, 2) NOT NULL,
    Wind_MWh                     DECIMAL(14, 2) NOT NULL,
    Solar_MWh                    DECIMAL(14, 2) NOT NULL,
    Hydro_Share_Pct              DECIMAL(6, 2)  NOT NULL,
    Balance_Recon_Diff_MWh       DECIMAL(12, 2) NOT NULL,
    Cross_Table_Gen_Diff_MWh     DECIMAL(12, 2) NOT NULL,
    Source_Sum_Diff_MWh          DECIMAL(12, 2) NOT NULL,
    QA_Status                    NVARCHAR(40)   NOT NULL
);
GO

CREATE TABLE dbo.fact_generation_by_source (
    Date_Key        DATE           NOT NULL
        FOREIGN KEY REFERENCES dbo.dim_date (Date_Key),
    Year_Month      CHAR(7)        NOT NULL,
    Source_Code     NVARCHAR(20)   NOT NULL
        FOREIGN KEY REFERENCES dbo.dim_generation_source (Source_Code),
    Generation_MWh  DECIMAL(14, 2) NOT NULL,
    CONSTRAINT PK_fact_gen_source PRIMARY KEY (Date_Key, Source_Code)
);
GO

CREATE TABLE dbo.fact_demand_forecast_12m (
    Date_Key                            DATE           NOT NULL PRIMARY KEY
        FOREIGN KEY REFERENCES dbo.dim_date (Date_Key),
    Year_Month                          CHAR(7)        NOT NULL,
    Horizon_Month                       TINYINT        NOT NULL,
    Champion_Model                      NVARCHAR(60)   NOT NULL,
    Forecast_Base_GWh                   DECIMAL(12, 2) NOT NULL,
    Challenger_Damped_HW_GWh            DECIMAL(12, 2) NOT NULL,
    Scenario_High_Growth_Plus5Pct_GWh   DECIMAL(12, 2) NOT NULL,
    Scenario_Mild_Weather_Minus5Pct_GWh DECIMAL(12, 2) NOT NULL,
    Lower_95_PI_GWh                     DECIMAL(12, 2) NOT NULL,
    Upper_95_PI_GWh                     DECIMAL(12, 2) NOT NULL
);
GO

-- Example BULK INSERT commands (adjust path for local SQL Server data directory)
-- BULK INSERT dbo.dim_date                    FROM '/var/opt/mssql/data/dim_date.csv'                   WITH (FORMAT='CSV', FIRSTROW=2);
-- BULK INSERT dbo.dim_generation_source       FROM '/var/opt/mssql/data/dim_generation_source.csv'      WITH (FORMAT='CSV', FIRSTROW=2);
-- BULK INSERT dbo.fact_bc_electricity_monthly FROM '/var/opt/mssql/data/fact_bc_electricity_monthly.csv' WITH (FORMAT='CSV', FIRSTROW=2);
-- BULK INSERT dbo.fact_generation_by_source   FROM '/var/opt/mssql/data/fact_generation_by_source_long.csv' WITH (FORMAT='CSV', FIRSTROW=2);
-- BULK INSERT dbo.fact_demand_forecast_12m    FROM '/var/opt/mssql/data/fact_demand_forecast_12m.csv'   WITH (FORMAT='CSV', FIRSTROW=2);
GO
