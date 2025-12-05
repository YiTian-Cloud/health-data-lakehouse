# lakehouse/spark_etl.py

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.window import Window
from pyspark.sql.functions import (
    col,
    to_date,
    floor,
    months_between,
    current_date,
)
import os

# ---------- 0. Spark session (no Delta for local Windows) ----------

spark = (
    SparkSession.builder
    .appName("LocalHealthLakehouse")
    .getOrCreate()
)

print("Spark session initialized (Parquet-based lakehouse).")

# ---------- 1. Paths ----------

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_PATH = os.path.join(ROOT_DIR, "data", "raw")
BRONZE_PATH = os.path.join(ROOT_DIR, "lakehouse", "bronze")
SILVER_PATH = os.path.join(ROOT_DIR, "lakehouse", "silver")
GOLD_PATH = os.path.join(ROOT_DIR, "lakehouse", "gold")
FRONTEND_PUBLIC = os.path.join(ROOT_DIR, "frontend", "public")

os.makedirs(BRONZE_PATH, exist_ok=True)
os.makedirs(SILVER_PATH, exist_ok=True)
os.makedirs(GOLD_PATH, exist_ok=True)
os.makedirs(FRONTEND_PUBLIC, exist_ok=True)

# ---------- 2. Bronze: CSV -> Parquet ----------

print("Reading raw CSVs from:", RAW_PATH)

patients_raw_df = (
    spark.read.option("header", "true").csv(os.path.join(RAW_PATH, "patients_raw.csv"))
)
encounters_raw_df = (
    spark.read.option("header", "true").csv(os.path.join(RAW_PATH, "encounters_raw.csv"))
)
devices_raw_df = (
    spark.read.option("header", "true").csv(os.path.join(RAW_PATH, "devices_raw.csv"))
)

patients_raw_df.write.mode("overwrite").parquet(
    os.path.join(BRONZE_PATH, "patients_raw")
)
encounters_raw_df.write.mode("overwrite").parquet(
    os.path.join(BRONZE_PATH, "encounters_raw")
)
devices_raw_df.write.mode("overwrite").parquet(
    os.path.join(BRONZE_PATH, "devices_raw")
)

print("Bronze Parquet tables written to:", BRONZE_PATH)

# ---------- 3. Silver: clean + type ----------

print("Building silver tables...")

# Patients silver: add birth_date as date and age
patients_bronze = spark.read.parquet(
    os.path.join(BRONZE_PATH, "patients_raw")
)

patients_silver = (
    patients_bronze
    .withColumn("birth_date", to_date("birth_date"))
    .withColumn(
        "age",
        floor(months_between(current_date(), col("birth_date")) / 12),
    )
)

patients_silver.write.mode("overwrite").parquet(
    os.path.join(SILVER_PATH, "patients")
)

# Encounters silver: cast date + claim_amount
encounters_bronze = spark.read.parquet(
    os.path.join(BRONZE_PATH, "encounters_raw")
)

encounters_silver = (
    encounters_bronze
    .withColumn("date", to_date("date"))
    .withColumn("claim_amount", col("claim_amount").cast("double"))
)

encounters_silver.write.mode("overwrite").parquet(
    os.path.join(SILVER_PATH, "encounters")
)

# Devices silver: cast steps + heart_rate
devices_bronze = spark.read.parquet(
    os.path.join(BRONZE_PATH, "devices_raw")
)

devices_silver = (
    devices_bronze
    .withColumn("steps", col("steps").cast("int"))
    .withColumn("heart_rate", col("heart_rate").cast("int"))
)

devices_silver.write.mode("overwrite").parquet(
    os.path.join(SILVER_PATH, "devices")
)

print("Silver Parquet tables written to:", SILVER_PATH)

# ---------- 4. Gold: Patient 360 + utilization ----------

print("Building gold tables...")

patients = spark.read.parquet(os.path.join(SILVER_PATH, "patients"))
encounters = spark.read.parquet(os.path.join(SILVER_PATH, "encounters"))
devices = spark.read.parquet(os.path.join(SILVER_PATH, "devices"))

# 4a. encounter aggregates per patient
enc_agg = (
    encounters.groupBy("patient_id")
    .agg(
        F.count("encounter_id").alias("encounter_count"),
        F.sum("claim_amount").alias("total_claim_amount"),
    )
)

# 4b. primary condition per patient (most frequent)
cond_mode = (
    encounters.groupBy("patient_id", "condition")
    .agg(F.count("*").alias("cnt"))
)

window = Window.partitionBy("patient_id").orderBy(F.desc("cnt"))
primary_condition = (
    cond_mode.withColumn("rn", F.row_number().over(window))
    .filter("rn = 1")
    .select(
        "patient_id",
        F.col("condition").alias("primary_condition"),
    )
)

# 4c. device aggregates per patient
dev_agg = (
    devices.groupBy("patient_id")
    .agg(
        F.avg("steps").alias("avg_steps"),
        F.avg("heart_rate").alias("avg_heart_rate"),
    )
)

# 4d. patient_360 gold table
patient_360 = (
    patients
    .join(enc_agg, "patient_id", "left")
    .join(primary_condition, "patient_id", "left")
    .join(dev_agg, "patient_id", "left")
    .fillna(
        {
            "encounter_count": 0,
            "total_claim_amount": 0.0,
            "primary_condition": "None",
            "avg_steps": 0.0,
            "avg_heart_rate": 0.0,
        }
    )
)

patient_360.write.mode("overwrite").parquet(
    os.path.join(GOLD_PATH, "patient_360")
)

# 4e. utilization_by_condition gold table
utilization = (
    encounters.groupBy("condition")
    .agg(
        F.count("encounter_id").alias("encounter_count"),
        F.sum("claim_amount").alias("total_claim_amount"),
        F.avg("claim_amount").alias("avg_claim_amount"),
    )
)

utilization.write.mode("overwrite").parquet(
    os.path.join(GOLD_PATH, "utilization_by_condition")
)

print("Gold Parquet tables written to:", GOLD_PATH)

# ---------- 5. Export gold to JSON for frontend ----------

print("Exporting gold tables to JSON in frontend/public ...")

patient_360_df = spark.read.parquet(
    os.path.join(GOLD_PATH, "patient_360")
)
util_df = spark.read.parquet(
    os.path.join(GOLD_PATH, "utilization_by_condition")
)

patient_360_json_path = os.path.join(FRONTEND_PUBLIC, "patient_360.json")
util_json_path = os.path.join(FRONTEND_PUBLIC, "utilization_by_condition.json")

(
    patient_360_df.toPandas()
    .to_json(patient_360_json_path, orient="records", indent=2)
)
(
    util_df.toPandas()
    .to_json(util_json_path, orient="records", indent=2)
)

print("Wrote:", patient_360_json_path)
print("Wrote:", util_json_path)

# ---------- 6. Done ----------

spark.stop()
print("ETL complete.")
