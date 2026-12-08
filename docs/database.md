# Relational Database Design & Data Architecture

## AI-Powered Digital Twin for Smart Chemistry Laboratory (AI-SMART-CHEM-LAB)

---

## 1. Overview & Connection Architecture

The database persistence layer for **AI-SMART-CHEM-LAB** is designed for high-concurrency laboratory telemetry, auditability, and automated failover resilience.

### Persistence Capabilities:
- **Primary Engine**: **MySQL 8.0** (`InnoDB` engine, `utf8mb4` character set, `utf8mb4_unicode_ci` collation).
- **Embedded Failover Engine**: **SQLite 3** (`smart_chem_lab.sqlite3`) automatically activated if MySQL service is unavailable or unconfigured.
- **ORM & Connection Pooling**: Managed via **SQLAlchemy 2.0** with connection recycling (`pool_recycle=3600`) and pre-ping validation (`pool_pre_ping=True`) to gracefully handle dropped network connections.
- **Special Character Handling**: Database passwords containing special characters (e.g. `@`, `#`, `/`) are safely parsed and URL-encoded via `urllib.parse.quote_plus()`.
- **SQL Injection Prevention**: All queries are executed using parameterized statements via SQLAlchemy ORM or Core constructs. Raw string SQL concatenation is strictly prohibited.

---

## 2. Entity-Relationship Diagram (ERD)

```mermaid
erDiagram
    users ||--o{ experiments : "conducts"
    users ||--o{ reports : "generates"
    equipment ||--o{ experiments : "executes"
    equipment ||--o{ sensor_readings : "generates"
    equipment ||--o{ equipment_health : "tracks"
    equipment ||--o{ safety_alerts : "triggers"
    equipment ||--o{ maintenance_records : "undergoes"
    experiments ||--o{ predictions : "evaluates"
    experiments ||--o{ safety_alerts : "associates"

    users {
        int id PK
        string username UK
        string email UK
        string hashed_password
        string role
        string full_name
        boolean is_active
        datetime created_at
    }

    equipment {
        string equipment_id PK
        string name
        string equipment_type
        string status
        float runtime_hours
        int run_count
        float health_score
        string condition_label
        boolean maintenance_due
        datetime last_maintenance_at
        datetime created_at
    }

    experiments {
        string experiment_id PK
        string title
        string reaction_category
        string equipment_id FK
        string status
        float temperature_setpoint_degC
        float reaction_duration_s
        string reactants
        string products
        string predicted_outcome
        float prediction_confidence
        string actual_outcome
        string operator_name
        datetime created_at
        datetime started_at
        datetime completed_at
    }

    reaction_records {
        int id PK
        string batch_id UK
        string reaction_category
        string equipment_id
        string equipment_type
        float temperature_setpoint_degC
        float reaction_duration_s
        float stirring_speed_rpm
        float initial_ph_target
        float target_yield_pct
        float actual_yield_pct
        string actual_outcome
        string anomaly_label
        datetime timestamp
    }

    sensor_readings {
        int id PK
        string equipment_id FK
        string experiment_id FK
        float temperature_degC
        float ph
        float pressure_kPa
        float humidity_pct
        float gas_concentration_ppm
        float vibration_rms_mm_s
        float motor_current_A
        datetime timestamp
    }

    equipment_health {
        int id PK
        string equipment_id FK
        float health_score
        string condition_label
        float failure_risk_7d
        float vibration_rms_mm_s
        float motor_current_A
        datetime evaluated_at
    }

    predictions {
        int id PK
        string model_type
        string target
        string input_summary
        string prediction_output
        float confidence_score
        string contributing_features
        datetime created_at
    }

    safety_alerts {
        string alert_id PK
        string equipment_id FK
        string experiment_id FK
        string category
        string severity
        string message
        string sensor_reading
        string status
        datetime acknowledged_at
        datetime resolved_at
        datetime created_at
    }

    maintenance_records {
        int id PK
        string equipment_id FK
        string maintenance_type
        string description
        string technician
        float cost
        datetime performed_at
        datetime created_at
    }

    reports {
        string report_id PK
        string title
        string report_type
        string file_path
        string status
        string created_by
        datetime created_at
    }
```

---

## 3. Table Schema & Index Specifications

### 3.1 `users`
Stores user credentials, role-based access levels, and security flags.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTO_INCREMENT` | Internal user ID |
| `username` | `VARCHAR(50)` | `NOT NULL, UNIQUE, INDEX` | Unique login handle |
| `email` | `VARCHAR(120)` | `NOT NULL, UNIQUE, INDEX` | User email address |
| `hashed_password` | `VARCHAR(255)` | `NOT NULL` | Direct `bcrypt` hashed password |
| `role` | `VARCHAR(30)` | `NOT NULL, DEFAULT 'operator'` | `admin`, `lead_chemist`, `operator`, `auditor` |
| `full_name` | `VARCHAR(100)` | `NULLABLE` | Display name |
| `is_active` | `BOOLEAN` | `NOT NULL, DEFAULT TRUE` | Active account flag |
| `created_at` | `DATETIME` | `NOT NULL, DEFAULT NOW()` | Account creation timestamp |

### 3.2 `equipment`
Master catalog of laboratory reactors, columns, and crystallizers.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `equipment_id` | `VARCHAR(50)` | `PRIMARY KEY` | Hardware tag (e.g. `EQ-LAB-01`) |
| `name` | `VARCHAR(100)` | `NOT NULL` | Human-readable unit name |
| `equipment_type` | `VARCHAR(50)` | `NOT NULL, INDEX` | e.g. `jacketed_reactor`, `microreactor` |
| `status` | `VARCHAR(30)` | `NOT NULL, DEFAULT 'IDLE'` | `IDLE`, `RUNNING`, `ERROR`, `MAINTENANCE` |
| `runtime_hours` | `FLOAT` | `NOT NULL, DEFAULT 0.0` | Cumulative operating hours |
| `run_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | Total completed batch cycles |
| `health_score` | `FLOAT` | `NOT NULL, DEFAULT 100.0` | Current health score ($0 - 100$) |
| `condition_label` | `VARCHAR(50)` | `NOT NULL, DEFAULT 'HEALTHY'` | `HEALTHY`, `MONITOR`, `SERVICE_DUE`, `FAULT_SIMULATED` |
| `maintenance_due` | `BOOLEAN` | `NOT NULL, DEFAULT FALSE` | Flag for scheduled servicing |
| `last_maintenance_at`| `DATETIME` | `NULLABLE` | Last service timestamp |
| `created_at` | `DATETIME` | `NOT NULL, DEFAULT NOW()` | Station provisioning date |

### 3.3 `experiments`
Execution records and configurations for laboratory reactions.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `experiment_id` | `VARCHAR(50)` | `PRIMARY KEY` | Unique batch ID (e.g. `EXP-2026-001`) |
| `title` | `VARCHAR(150)` | `NOT NULL` | Experiment title |
| `reaction_category` | `VARCHAR(50)` | `NOT NULL, INDEX` | Chemical category (12 classes) |
| `equipment_id` | `VARCHAR(50)` | `FOREIGN KEY (equipment.equipment_id)` | Assigned station |
| `status` | `VARCHAR(30)` | `NOT NULL, DEFAULT 'Draft'` | `Draft`, `Running`, `Completed`, `Aborted` |
| `temperature_setpoint_degC` | `FLOAT` | `NOT NULL` | Thermal setpoint (°C) |
| `reaction_duration_s` | `FLOAT` | `NOT NULL` | Target duration in seconds |
| `reactants` | `TEXT` | `NULLABLE` | Reactants description |
| `products` | `TEXT` | `NULLABLE` | Expected / observed products |
| `predicted_outcome` | `VARCHAR(50)` | `NULLABLE` | `SUCCESSFUL`, `UNSTABLE`, `INCOMPLETE_OR_FAILED` |
| `prediction_confidence` | `FLOAT` | `NULLABLE` | Model confidence ($0.0 - 1.0$) |
| `actual_outcome` | `VARCHAR(50)` | `NULLABLE` | Final confirmed outcome |
| `operator_name` | `VARCHAR(100)` | `NULLABLE` | Chemist conducting batch |
| `created_at` | `DATETIME` | `NOT NULL, DEFAULT NOW()` | Record creation timestamp |
| `started_at` | `DATETIME` | `NULLABLE` | Run start timestamp |
| `completed_at` | `DATETIME` | `NULLABLE` | Run end timestamp |

### 3.4 `reaction_records`
Persistent storage of the authoritative 5,000-record simulation dataset.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTO_INCREMENT` | Internal record ID |
| `batch_id` | `VARCHAR(50)` | `NOT NULL, UNIQUE, INDEX` | Dataset sample ID |
| `reaction_category` | `VARCHAR(50)` | `NOT NULL, INDEX` | Chemical reaction category |
| `equipment_id` | `VARCHAR(50)` | `NOT NULL, INDEX` | Equipment ID from dataset |
| `equipment_type` | `VARCHAR(50)` | `NOT NULL` | Equipment type from dataset |
| `temperature_setpoint_degC` | `FLOAT` | `NOT NULL` | Setpoint temperature |
| `reaction_duration_s` | `FLOAT` | `NOT NULL` | Duration in seconds |
| `stirring_speed_rpm` | `FLOAT` | `NOT NULL` | Agitator speed |
| `initial_ph_target` | `FLOAT` | `NULLABLE` | Target pH (NULL for non-aqueous) |
| `target_yield_pct` | `FLOAT` | `NOT NULL` | Theoretical target yield |
| `actual_yield_pct` | `FLOAT` | `NOT NULL` | Measured yield percentage |
| `actual_outcome` | `VARCHAR(50)` | `NOT NULL` | Ground-truth outcome |
| `anomaly_label` | `VARCHAR(50)` | `NOT NULL` | Ground-truth sensor anomaly label |
| `timestamp` | `DATETIME` | `NOT NULL, INDEX` | Timestamp of simulated batch |

### 3.5 `sensor_readings`
High-frequency telemetry log generated by the physical equipment / digital twin simulator.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTO_INCREMENT` | Telemetry event ID |
| `equipment_id` | `VARCHAR(50)` | `FOREIGN KEY, INDEX` | Station identifier |
| `experiment_id` | `VARCHAR(50)` | `NULLABLE, INDEX` | Active batch if running |
| `temperature_degC` | `FLOAT` | `NOT NULL` | Temperature reading (°C) |
| `ph` | `FLOAT` | `NULLABLE` | pH reading (null for non-aqueous) |
| `pressure_kPa` | `FLOAT` | `NOT NULL` | Vessel pressure (kPa) |
| `humidity_pct` | `FLOAT` | `NOT NULL` | Ambient humidity (%) |
| `gas_concentration_ppm` | `FLOAT` | `NOT NULL` | Headspace gas concentration (ppm) |
| `vibration_rms_mm_s` | `FLOAT` | `NOT NULL` | Pump / motor vibration (mm/s RMS) |
| `motor_current_A` | `FLOAT` | `NOT NULL` | Agitator motor electrical draw (A) |
| `timestamp` | `DATETIME` | `NOT NULL, INDEX` | High-precision measurement time |

### 3.6 `equipment_health`
Diagnostic logs of predictive maintenance evaluations and vibration health.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTO_INCREMENT` | Health assessment ID |
| `equipment_id` | `VARCHAR(50)` | `FOREIGN KEY, INDEX` | Station identifier |
| `health_score` | `FLOAT` | `NOT NULL` | Composite mechanical score ($0 - 100$) |
| `condition_label` | `VARCHAR(50)` | `NOT NULL` | Diagnostic condition |
| `failure_risk_7d` | `FLOAT` | `NOT NULL` | AI predicted 7-day failure probability |
| `vibration_rms_mm_s` | `FLOAT` | `NOT NULL` | Peak RMS vibration during evaluation |
| `motor_current_A` | `FLOAT` | `NOT NULL` | Electrical motor current draw |
| `evaluated_at` | `DATETIME` | `NOT NULL, INDEX` | Evaluation timestamp |

### 3.7 `predictions`
Audit trail of machine learning inference queries.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTO_INCREMENT` | Prediction record ID |
| `model_type` | `VARCHAR(50)` | `NOT NULL, INDEX` | Model identifier |
| `target` | `VARCHAR(50)` | `NOT NULL` | Output target class / value |
| `input_summary` | `TEXT` | `NULLABLE` | Serialized input feature summary |
| `prediction_output` | `TEXT` | `NOT NULL` | Serialized model output payload |
| `confidence_score` | `FLOAT` | `NULLABLE` | Prediction confidence / score |
| `contributing_features` | `TEXT` | `NULLABLE` | JSON of top contributing features |
| `created_at` | `DATETIME` | `NOT NULL, DEFAULT NOW()` | Inference timestamp |

### 3.8 `safety_alerts`
Active and resolved alarms generated by safety rules or AI anomaly detection.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `alert_id` | `VARCHAR(50)` | `PRIMARY KEY` | Alert code (e.g. `ALT-2026-001`) |
| `equipment_id` | `VARCHAR(50)` | `FOREIGN KEY, INDEX` | Affected hardware station |
| `experiment_id` | `VARCHAR(50)` | `NULLABLE, INDEX` | Associated experiment |
| `category` | `VARCHAR(50)` | `NOT NULL` | Fault / violation category |
| `severity` | `VARCHAR(20)` | `NOT NULL, INDEX` | `INFO`, `WARNING`, `CRITICAL` |
| `message` | `TEXT` | `NOT NULL` | Incident explanation |
| `sensor_reading` | `VARCHAR(100)` | `NULLABLE` | Sensor readings triggering alert |
| `status` | `VARCHAR(20)` | `NOT NULL, DEFAULT 'Active'` | `Active`, `Acknowledged`, `Resolved` |
| `acknowledged_at` | `DATETIME` | `NULLABLE` | Operator acknowledgement timestamp |
| `resolved_at` | `DATETIME` | `NULLABLE` | Resolution timestamp |
| `created_at` | `DATETIME` | `NOT NULL, DEFAULT NOW(), INDEX` | Alarm trigger timestamp |

### 3.9 `maintenance_records`
Historical maintenance log and technician service actions.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTO_INCREMENT` | Work order ID |
| `equipment_id` | `VARCHAR(50)` | `FOREIGN KEY, INDEX` | Serviced hardware station |
| `maintenance_type` | `VARCHAR(50)` | `NOT NULL` | `Preventative`, `Corrective`, `Calibration` |
| `description` | `TEXT` | `NOT NULL` | Service details |
| `technician` | `VARCHAR(100)` | `NOT NULL` | Lead technician name |
| `cost` | `FLOAT` | `NULLABLE` | Maintenance expense in USD |
| `performed_at` | `DATETIME` | `NOT NULL` | Date service executed |
| `created_at` | `DATETIME` | `NOT NULL, DEFAULT NOW()` | Record creation timestamp |

### 3.10 `reports`
Generated compliance reports, analytical summaries, and downloadable exports.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `report_id` | `VARCHAR(50)` | `PRIMARY KEY` | Document ID (e.g. `REP-2026-001`) |
| `title` | `VARCHAR(150)` | `NOT NULL` | Document title |
| `report_type` | `VARCHAR(50)` | `NOT NULL` | `Daily Operations`, `Safety Compliance`, `AI Performance` |
| `file_path` | `VARCHAR(255)` | `NOT NULL` | Local storage path |
| `status` | `VARCHAR(30)` | `NOT NULL, DEFAULT 'Generated'` | Document status |
| `created_by` | `VARCHAR(100)` | `NOT NULL` | Generating user |
| `created_at` | `DATETIME` | `NOT NULL, DEFAULT NOW()` | Generation timestamp |

---

## 4. Idempotency & Ingestion Guarantees

### 4.1 Demo Data Seeding (`scripts/generate_demo_data.py`)
- Checks existing database state prior to insertion:
  - If users `admin` or `chemist` exist, creation is skipped.
  - If equipment `EQ-LAB-01` through `EQ-LAB-08` exist, hardware seeding is skipped.
  - Re-running the script is safe, idempotent, and produces zero duplicate entries.

### 4.2 Authoritative Dataset Ingestion (`scripts/load_data.py`)
- Reads the 5,000 records from `data/processed/smart_chem_lab_dataset.csv`.
- Inspects `reaction_records` table:
  - If the table already contains 5,000 records, ingestion skips immediately with a confirmation message.
  - If partially ingested, records are filtered against existing `batch_id` values before insertion in batches of 500.
  - Prevents data explosion and ensures consistency across restarts.
