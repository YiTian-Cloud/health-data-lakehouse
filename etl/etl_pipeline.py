import json
from pathlib import Path
from datetime import date

import pandas as pd
from dateutil import parser as date_parser

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
GOLD_DIR = ROOT / "data" / "gold"
GOLD_DIR.mkdir(parents=True, exist_ok=True)

TODAY = date(2025, 12, 4)  # for consistent age calculation; update if you want


def compute_age(birth_date_str: str) -> int:
    d = date_parser.parse(birth_date_str).date()
    return TODAY.year - d.year - ((TODAY.month, TODAY.day) < (d.month, d.day))


def build_patient_360():
    patients = pd.read_csv(RAW_DIR / "patients_raw.csv")
    encounters = pd.read_csv(RAW_DIR / "encounters_raw.csv")
    devices = pd.read_csv(RAW_DIR / "devices_raw.csv")

    # Age
    patients["age"] = patients["birth_date"].apply(compute_age)

    # Encounter-level aggregates
    enc_agg = (
        encounters.groupby("patient_id")
        .agg(
            encounter_count=("encounter_id", "count"),
            total_claim_amount=("claim_amount", "sum"),
        )
        .reset_index()
    )

    # Dominant condition per patient (most frequent)
    cond_mode = (
        encounters.groupby(["patient_id", "condition"])
        .size()
        .reset_index(name="count")
    )
    cond_mode = cond_mode.sort_values(["patient_id", "count"], ascending=[True, False])
    dominant_condition = cond_mode.groupby("patient_id").first().reset_index()
    dominant_condition = dominant_condition[["patient_id", "condition"]].rename(
        columns={"condition": "primary_condition"}
    )

    # Device aggregates: avg steps and avg heart rate
    dev_agg = (
        devices.groupby("patient_id")
        .agg(
            avg_steps=("steps", "mean"),
            avg_heart_rate=("heart_rate", "mean"),
        )
        .reset_index()
    )

    # Join everything
    patient_360 = (
        patients.merge(enc_agg, on="patient_id", how="left")
        .merge(dominant_condition, on="patient_id", how="left")
        .merge(dev_agg, on="patient_id", how="left")
    )

    # Fill NaNs with 0 or sensible defaults
    patient_360["encounter_count"] = patient_360["encounter_count"].fillna(0).astype(int)
    patient_360["total_claim_amount"] = patient_360["total_claim_amount"].fillna(0.0)
    patient_360["primary_condition"] = patient_360["primary_condition"].fillna("None")
    patient_360["avg_steps"] = patient_360["avg_steps"].fillna(0.0)
    patient_360["avg_heart_rate"] = patient_360["avg_heart_rate"].fillna(0.0)

    # Write to JSON
    out_path = GOLD_DIR / "patient_360.json"
    patient_360.to_json(out_path, orient="records", indent=2)
    print(f"Wrote {out_path}")


def build_utilization_by_condition():
    encounters = pd.read_csv(RAW_DIR / "encounters_raw.csv")

    util = (
        encounters.groupby("condition")
        .agg(
            encounter_count=("encounter_id", "count"),
            total_claim_amount=("claim_amount", "sum"),
            avg_claim_amount=("claim_amount", "mean"),
        )
        .reset_index()
    )

    out_path = GOLD_DIR / "utilization_by_condition.json"
    util.to_json(out_path, orient="records", indent=2)
    print(f"Wrote {out_path}")


def main():
    build_patient_360()
    build_utilization_by_condition()


if __name__ == "__main__":
    main()
