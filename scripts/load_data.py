"""
Dataset Importer for AI Smart Chem Lab.
Idempotently loads the authoritative smart_chem_lab_dataset.csv (5,000 records)
into the MySQL reaction_records table without creating duplicates.
"""

from datetime import datetime
import logging
from pathlib import Path
import sys
import pandas as pd
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.database.connection import SessionLocal, init_db
from backend.database.models import Equipment, ReactionRecord
from scripts.generate_demo_data import seed_initial_database

logger = logging.getLogger("smartchem.load_data")
logging.basicConfig(level=logging.INFO)

DATA_FILE = PROJECT_ROOT / "data" / "processed" / "smart_chem_lab_dataset.csv"


def load_dataset_to_database(db: Session, batch_size: int = 500) -> int:
    """
    Load authoritative 5,000 records from CSV into reaction_records.
    Idempotent: skips any records whose reaction_id is already present.
    """
    if not DATA_FILE.exists():
        raise FileNotFoundError(f"Authoritative dataset file not found at: {DATA_FILE}")

    # Ensure equipment exists first for foreign key constraints
    seed_initial_database(db)

    logger.info(f"Reading dataset from {DATA_FILE}...")
    df = pd.read_csv(DATA_FILE)
    total_csv_rows = len(df)
    logger.info(f"Loaded {total_csv_rows:,} records from CSV.")

    # Get set of already loaded reaction_ids
    existing_ids = set(r[0] for r in db.query(ReactionRecord.reaction_id).all())
    logger.info(f"Database currently contains {len(existing_ids):,} existing reaction records.")

    # Filter out records already in the database
    new_df = df[~df["reaction_id"].isin(existing_ids)]
    rows_to_insert = len(new_df)

    if rows_to_insert == 0:
        logger.info("All records from dataset are already loaded in database. Zero duplicates inserted.")
        return 0

    logger.info(f"Inserting {rows_to_insert:,} new records in batches of {batch_size}...")

    inserted_count = 0
    records_buffer = []

    for idx, row in new_df.iterrows():
        # Parse timestamp safely
        try:
            rec_time = datetime.fromisoformat(str(row["recorded_at_utc"]).replace("Z", "+00:00"))
        except Exception:
            rec_time = datetime.utcnow()

        # Handle null pH for non-aqueous esterification
        ph_val = None if pd.isna(row["pH_measured"]) else float(row["pH_measured"])

        record = ReactionRecord(
            reaction_id=str(row["reaction_id"]),
            record_type=str(row["record_type"]),
            recorded_at_utc=rec_time,
            run_sequence=int(row["run_sequence"]),
            reaction_name=str(row["reaction_name"]),
            reaction_category=str(row["reaction_category"]),
            equipment_id=str(row["equipment_id"]),
            temperature_setpoint_degC=float(row["temperature_setpoint_degC"]),
            temperature_sensor_degC=float(row["temperature_sensor_degC"]),
            pH_measured=ph_val,
            pressure_absolute_kPa=float(row["pressure_absolute_kPa"]),
            relative_humidity_pct=float(row["relative_humidity_pct"]),
            gas_marker_concentration_ppm=float(row["gas_marker_concentration_ppm"]),
            pump_vibration_rms_mm_s=float(row["pump_vibration_rms_mm_s"]),
            motor_current_A=float(row["motor_current_A"]),
            experiment_outcome=str(row["experiment_outcome"]),
            digital_twin_state=str(row["digital_twin_state"]),
            anomaly_injected_label=str(row["anomaly_injected_label"]),
            anomaly_type_simulated=str(row["anomaly_type_simulated"]),
            maintenance_condition_label=str(row["maintenance_condition_label"]),
            maintenance_event_within_7d=str(row["maintenance_event_within_7d"]),
            demo_threshold_label=str(row["demo_threshold_label"]),
            data_source=str(row["data_source"])
        )
        records_buffer.append(record)

        if len(records_buffer) >= batch_size:
            db.bulk_save_objects(records_buffer)
            db.commit()
            inserted_count += len(records_buffer)
            records_buffer.clear()
            logger.info(f"  Inserted {inserted_count:,} / {rows_to_insert:,} records...")

    if records_buffer:
        db.bulk_save_objects(records_buffer)
        db.commit()
        inserted_count += len(records_buffer)

    logger.info(f"Successfully finished data load. Total inserted: {inserted_count:,} records.")
    return inserted_count


if __name__ == "__main__":
    init_db()
    session = SessionLocal()
    try:
        load_dataset_to_database(session)
    finally:
        session.close()
