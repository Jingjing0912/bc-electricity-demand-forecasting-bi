#!/usr/bin/env python3
"""
01_etl_reconcile.py
End-to-end ETL and multi-table reconciliation pipeline for British Columbia
monthly electricity generation, trade (imports/exports), and available demand.

Official Data Sources (Statistics Canada Open Licence):
  - Table 25-10-0015-01: Electric power generation, monthly generation by type
  - Table 25-10-0016-01: Electric power generation, monthly receipts, deliveries
    and availability (BC total electricity available for use = Provincial Demand)

Outputs in data/curated/:
  - fact_bc_electricity_monthly.csv      (129 months, reconciled supply/demand fact table)
  - bc_generation_by_source_wide.csv     (wide source matrix for Power Query Unpivot)
  - fact_generation_by_source_long.csv   (long-form Star Schema source fact table)
  - dim_date.csv                         (2016-01 to 2027-12 calendar & BC season dimension)
  - dim_generation_source.csv            (renewable/thermal classification dimension)
  - qa_reconciliation_audit.csv          (automated month-level QA audit log)
"""

from __future__ import annotations

import csv
import datetime as dt
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
CURATED_DIR = ROOT / "data" / "curated"

SOURCE_MAP = [
    ("Hydraulic turbine", "Hydro_MWh", "SRC_HYDRO", "Hydroelectric", "Renewable", "Baseload & Storage"),
    ("Total electricity production from combustible fuels", "Combustible_MWh", "SRC_COMB", "Combustible Fuels (Biomass & Thermal)", "Thermal / Mixed", "Dispatchable / Industrial"),
    ("Wind power turbine", "Wind_MWh", "SRC_WIND", "Wind Power", "Renewable", "Variable Renewable"),
    ("Solar", "Solar_MWh", "SRC_SOLAR", "Solar", "Renewable", "Variable Renewable"),
    ("Tidal power turbine", "Tidal_MWh", "SRC_TIDAL", "Tidal", "Renewable", "Marine"),
    ("Other types of electricity generation", "Other_MWh", "SRC_OTHER", "Other Generation", "Other", "Miscellaneous"),
]


def parse_float(val: str | None) -> float | None:
    if val is None:
        return None
    s = val.strip()
    if not s or s in ("..", "x", "F", "E"):
        return None
    return float(s)


def bc_season(month: int) -> str:
    if month in (12, 1, 2):
        return "Winter Peak"
    if month in (3, 4, 5):
        return "Spring Freshet"
    if month in (6, 7, 8):
        return "Summer"
    return "Fall"


def build_dim_date(start_year: int = 2016, end_year: int = 2027) -> list[dict[str, object]]:
    rows = []
    for y in range(start_year, end_year + 1):
        for m in range(1, 13):
            d = dt.date(y, m, 1)
            q = (m - 1) // 3 + 1
            # BC public/utility fiscal year runs Apr 1 - Mar 31
            fy_start = y if m >= 4 else y - 1
            fy_label = f"FY {fy_start}/{str(fy_start + 1)[-2:]}"
            rows.append({
                "Date_Key": d.strftime("%Y-%m-%d"),
                "Year_Month": d.strftime("%Y-%m"),
                "Year": y,
                "Month_Num": m,
                "Month_Name": d.strftime("%b"),
                "Quarter": f"Q{q}",
                "BC_Season": bc_season(m),
                "BC_Fiscal_Year": fy_label,
            })
    return rows


def build_dim_generation_source() -> list[dict[str, str]]:
    return [
        {
            "Source_Code": code,
            "Source_Column": col,
            "Source_Name": name,
            "StatCan_Label": statcan_label,
            "Renewable_Category": renew_cat,
            "Dispatch_Profile": dispatch,
        }
        for statcan_label, col, code, name, renew_cat, dispatch in SOURCE_MAP
    ]


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def run_etl() -> None:
    raw_15 = RAW_DIR / "statcan_25100015_bc.csv"
    raw_16 = RAW_DIR / "statcan_25100016_bc.csv"

    gen_by_m: dict[str, dict[str, float | None]] = defaultdict(dict)
    suppressed_15 = 0
    with open(raw_15, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["Class of electricity producer"] != "Total all classes of electricity producer":
                continue
            val = parse_float(r["VALUE"])
            if val is None and r.get("STATUS") == "..":
                suppressed_15 += 1
            gen_by_m[r["REF_DATE"]][r["Type of electricity generation"]] = val

    bal_by_m: dict[str, dict[str, float | None]] = defaultdict(dict)
    suppressed_16 = 0
    with open(raw_16, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            val = parse_float(r["VALUE"])
            if val is None and r.get("STATUS") == "..":
                suppressed_16 += 1
            bal_by_m[r["REF_DATE"]][r["Electric power, components"]] = val

    months = sorted(set(gen_by_m.keys()) & set(bal_by_m.keys()))
    fact_monthly: list[dict[str, object]] = []
    wide_sources: list[dict[str, object]] = []
    long_sources: list[dict[str, object]] = []
    qa_rows: list[dict[str, object]] = []

    for ym in months:
        g = gen_by_m[ym]
        b = bal_by_m[ym]
        date_key = f"{ym}-01"
        year = int(ym[:4])
        month_num = int(ym[5:7])

        gen_t15 = g.get("Total all types of electricity generation") or 0.0
        gen_t16 = b.get("Total generation") or 0.0
        rec_us = b.get("Purchased receipts from the United States") or 0.0
        rec_prov = b.get("Receipts from other provinces") or 0.0
        total_rec = b.get("Total receipts") or 0.0
        del_us = b.get("Deliveries to the United States") or 0.0
        del_prov = b.get("Deliveries to other provinces") or 0.0
        total_del = b.get("Total deliveries") or 0.0
        avail_demand = b.get("Total electricity available for use within specific geographic border") or 0.0

        hydro = g.get("Hydraulic turbine") or 0.0
        comb = g.get("Total electricity production from combustible fuels") or 0.0
        wind = g.get("Wind power turbine") or 0.0
        solar = g.get("Solar") or 0.0
        tidal = g.get("Tidal power turbine") or 0.0
        other = g.get("Other types of electricity generation") or 0.0

        # Reconciliation identities
        calc_avail = gen_t16 + total_rec - total_del
        balance_diff = round(avail_demand - calc_avail, 2)
        cross_table_diff = round(gen_t16 - gen_t15, 2)
        source_sum = hydro + comb + wind + solar + tidal + other
        source_sum_diff = round(gen_t15 - source_sum, 2)
        net_imports = round(total_rec - total_del, 2)
        hydro_share_pct = round((hydro / gen_t15) * 100.0, 2) if gen_t15 > 0 else 0.0

        qa_status = "PASS"
        qa_notes = []
        if abs(balance_diff) > 1.0:
            qa_status = "FLAG_BALANCE_DIFF"
            qa_notes.append(f"Avail-(Gen+Rec-Del)={balance_diff:+.0f} MWh")
        if abs(cross_table_diff) > 1.0:
            qa_status = "FLAG_CROSS_TABLE"
            qa_notes.append(f"T16-T15={cross_table_diff:+.0f} MWh")
        if abs(source_sum_diff) > 1.0:
            qa_status = "FLAG_SOURCE_SUM" if qa_status == "PASS" else qa_status + "+SOURCE_SUM"
            qa_notes.append(f"Gen-SourceSum={source_sum_diff:+.0f} MWh")

        fact_monthly.append({
            "Date_Key": date_key,
            "Year_Month": ym,
            "Year": year,
            "Month_Num": month_num,
            "BC_Season": bc_season(month_num),
            "Total_Generation_MWh": round(gen_t16, 2),
            "Total_Receipts_Imports_MWh": round(total_rec, 2),
            "Receipts_From_US_MWh": round(rec_us, 2),
            "Receipts_From_Provinces_MWh": round(rec_prov, 2),
            "Total_Deliveries_Exports_MWh": round(total_del, 2),
            "Deliveries_To_US_MWh": round(del_us, 2),
            "Deliveries_To_Provinces_MWh": round(del_prov, 2),
            "Net_Imports_MWh": net_imports,
            "Trade_Position": "Net Importer" if net_imports > 0 else "Net Exporter",
            "Demand_Available_MWh": round(avail_demand, 2),
            "Demand_Available_GWh": round(avail_demand / 1000.0, 3),
            "Hydro_MWh": round(hydro, 2),
            "Combustible_MWh": round(comb, 2),
            "Wind_MWh": round(wind, 2),
            "Solar_MWh": round(solar, 2),
            "Hydro_Share_Pct": hydro_share_pct,
            "Balance_Recon_Diff_MWh": balance_diff,
            "Cross_Table_Gen_Diff_MWh": cross_table_diff,
            "Source_Sum_Diff_MWh": source_sum_diff,
            "QA_Status": qa_status,
        })

        wide_sources.append({
            "Date_Key": date_key,
            "Year_Month": ym,
            "Hydro_MWh": round(hydro, 2),
            "Combustible_MWh": round(comb, 2),
            "Wind_MWh": round(wind, 2),
            "Solar_MWh": round(solar, 2),
            "Tidal_MWh": round(tidal, 2),
            "Other_MWh": round(other, 2),
        })

        for statcan_label, _, src_code, _, _, _ in SOURCE_MAP:
            long_sources.append({
                "Date_Key": date_key,
                "Year_Month": ym,
                "Source_Code": src_code,
                "Generation_MWh": round(g.get(statcan_label) or 0.0, 2),
            })

        if qa_status != "PASS":
            qa_rows.append({
                "Year_Month": ym,
                "QA_Status": qa_status,
                "Balance_Recon_Diff_MWh": balance_diff,
                "Cross_Table_Gen_Diff_MWh": cross_table_diff,
                "Source_Sum_Diff_MWh": source_sum_diff,
                "Notes": "; ".join(qa_notes),
            })

    dim_date = build_dim_date(2016, 2027)
    dim_source = build_dim_generation_source()

    write_csv(CURATED_DIR / "fact_bc_electricity_monthly.csv", list(fact_monthly[0].keys()), fact_monthly)
    write_csv(CURATED_DIR / "bc_generation_by_source_wide.csv", list(wide_sources[0].keys()), wide_sources)
    write_csv(CURATED_DIR / "fact_generation_by_source_long.csv", list(long_sources[0].keys()), long_sources)
    write_csv(CURATED_DIR / "dim_date.csv", list(dim_date[0].keys()), dim_date)
    write_csv(CURATED_DIR / "dim_generation_source.csv", list(dim_source[0].keys()), dim_source)
    write_csv(
        CURATED_DIR / "qa_reconciliation_audit.csv",
        ["Year_Month", "QA_Status", "Balance_Recon_Diff_MWh", "Cross_Table_Gen_Diff_MWh", "Source_Sum_Diff_MWh", "Notes"],
        qa_rows,
    )

    print("=== BC Electricity ETL & Reconciliation Audit ===")
    print(f"  Curated months processed : {len(fact_monthly)} ({months[0]} -> {months[-1]})")
    print(f"  StatCan '..' suppressed  : Table 25-10-0015={suppressed_15}, Table 25-10-0016={suppressed_16}")
    print(f"  QA anomalies flagged     : {len(qa_rows)}")
    for q in qa_rows:
        print(f"    - {q['Year_Month']} | {q['QA_Status']} | {q['Notes']}")


if __name__ == "__main__":
    run_etl()
