-- MySQL Database Schema for AI-SMART-CHEM-LAB
-- Digital Twin for Smart Chemistry Laboratory

CREATE DATABASE IF NOT EXISTS smart_chem_lab CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE smart_chem_lab;

-- 1. Users & Authentication
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    email VARCHAR(255) NOT NULL UNIQUE,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'Chemist',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_user_username (username),
    INDEX idx_user_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 2. Laboratory Equipment
CREATE TABLE IF NOT EXISTS equipment (
    equipment_id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    equipment_type VARCHAR(100) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'IDLE',
    runtime_hours FLOAT NOT NULL DEFAULT 0.0,
    run_count INT NOT NULL DEFAULT 0,
    health_score INT NOT NULL DEFAULT 100,
    condition_label VARCHAR(50) NOT NULL DEFAULT 'HEALTHY',
    maintenance_due BOOLEAN NOT NULL DEFAULT FALSE,
    last_maintenance_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_equipment_type (equipment_type),
    INDEX idx_equipment_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 3. Experiments
CREATE TABLE IF NOT EXISTS experiments (
    id VARCHAR(100) PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    reaction_category VARCHAR(100) NOT NULL,
    equipment_id VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'Scheduled',
    temperature_setpoint_degC FLOAT NOT NULL,
    reaction_duration_s FLOAT NOT NULL,
    reactants TEXT NULL,
    products TEXT NULL,
    predicted_outcome VARCHAR(50) NULL,
    prediction_confidence FLOAT NULL,
    actual_outcome VARCHAR(50) NULL,
    operator_name VARCHAR(150) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    started_at DATETIME NULL,
    completed_at DATETIME NULL,
    FOREIGN KEY (equipment_id) REFERENCES equipment(equipment_id) ON DELETE CASCADE,
    INDEX idx_exp_category (reaction_category),
    INDEX idx_exp_status (status),
    INDEX idx_exp_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 4. Authoritative Reaction Records (Historical dataset records)
CREATE TABLE IF NOT EXISTS reaction_records (
    reaction_id VARCHAR(100) PRIMARY KEY,
    record_type VARCHAR(50) NOT NULL,
    recorded_at_utc DATETIME NOT NULL,
    run_sequence INT NOT NULL,
    reaction_name VARCHAR(150) NOT NULL,
    reaction_category VARCHAR(100) NOT NULL,
    equipment_id VARCHAR(50) NOT NULL,
    temperature_setpoint_degC FLOAT NOT NULL,
    temperature_sensor_degC FLOAT NOT NULL,
    pH_measured FLOAT NULL,
    pressure_absolute_kPa FLOAT NOT NULL,
    relative_humidity_pct FLOAT NOT NULL,
    gas_marker_concentration_ppm FLOAT NOT NULL,
    pump_vibration_rms_mm_s FLOAT NOT NULL,
    motor_current_A FLOAT NOT NULL,
    experiment_outcome VARCHAR(50) NOT NULL,
    digital_twin_state VARCHAR(50) NOT NULL,
    anomaly_injected_label VARCHAR(10) NOT NULL,
    anomaly_type_simulated VARCHAR(100) NOT NULL,
    maintenance_condition_label VARCHAR(50) NOT NULL,
    maintenance_event_within_7d VARCHAR(10) NOT NULL,
    demo_threshold_label VARCHAR(50) NOT NULL,
    data_source VARCHAR(50) NOT NULL,
    FOREIGN KEY (equipment_id) REFERENCES equipment(equipment_id) ON DELETE CASCADE,
    INDEX idx_rr_category (reaction_category),
    INDEX idx_rr_outcome (experiment_outcome),
    INDEX idx_rr_anomaly (anomaly_type_simulated),
    INDEX idx_rr_recorded_at (recorded_at_utc)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 5. Real-Time Telemetry & Sensor Readings
CREATE TABLE IF NOT EXISTS sensor_readings (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    equipment_id VARCHAR(50) NOT NULL,
    experiment_id VARCHAR(100) NULL,
    timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    temperature_degC FLOAT NOT NULL,
    pH FLOAT NULL,
    pressure_kPa FLOAT NOT NULL,
    humidity_pct FLOAT NOT NULL,
    gas_concentration_ppm FLOAT NOT NULL,
    vibration_rms_mm_s FLOAT NOT NULL,
    motor_current_A FLOAT NOT NULL,
    sensor_status VARCHAR(50) NOT NULL DEFAULT 'Normal',
    FOREIGN KEY (equipment_id) REFERENCES equipment(equipment_id) ON DELETE CASCADE,
    INDEX idx_sr_equip_time (equipment_id, timestamp),
    INDEX idx_sr_time (timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 6. Equipment Health History
CREATE TABLE IF NOT EXISTS equipment_health (
    id INT AUTO_INCREMENT PRIMARY KEY,
    equipment_id VARCHAR(50) NOT NULL,
    timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    health_score INT NOT NULL,
    condition_label VARCHAR(50) NOT NULL,
    vibration_mm_s FLOAT NOT NULL,
    motor_current_A FLOAT NOT NULL,
    risk_score FLOAT NOT NULL,
    recommendation TEXT NULL,
    FOREIGN KEY (equipment_id) REFERENCES equipment(equipment_id) ON DELETE CASCADE,
    INDEX idx_eh_equip (equipment_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 7. AI Model Predictions Log
CREATE TABLE IF NOT EXISTS predictions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    prediction_type VARCHAR(50) NOT NULL,
    equipment_id VARCHAR(50) NULL,
    experiment_id VARCHAR(100) NULL,
    input_features JSON NULL,
    predicted_value VARCHAR(100) NOT NULL,
    confidence FLOAT NOT NULL,
    details JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_pred_type (prediction_type),
    INDEX idx_pred_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 8. Safety Alerts
CREATE TABLE IF NOT EXISTS safety_alerts (
    id VARCHAR(100) PRIMARY KEY,
    equipment_id VARCHAR(50) NOT NULL,
    category VARCHAR(100) NOT NULL,
    severity VARCHAR(50) NOT NULL DEFAULT 'WARNING',
    message TEXT NOT NULL,
    sensor_reading VARCHAR(100) NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'Active',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    acknowledged_at DATETIME NULL,
    resolved_at DATETIME NULL,
    FOREIGN KEY (equipment_id) REFERENCES equipment(equipment_id) ON DELETE CASCADE,
    INDEX idx_alert_status (status),
    INDEX idx_alert_severity (severity)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 9. Maintenance Records
CREATE TABLE IF NOT EXISTS maintenance_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    equipment_id VARCHAR(50) NOT NULL,
    maintenance_type VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    cost DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    technician VARCHAR(150) NULL,
    performed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (equipment_id) REFERENCES equipment(equipment_id) ON DELETE CASCADE,
    INDEX idx_maint_equip (equipment_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 10. Reports
CREATE TABLE IF NOT EXISTS reports (
    id VARCHAR(100) PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    report_type VARCHAR(100) NOT NULL,
    generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(50) NOT NULL DEFAULT 'Generated',
    summary TEXT NULL,
    data JSON NULL,
    file_path VARCHAR(255) NULL,
    INDEX idx_report_type (report_type),
    INDEX idx_report_generated (generated_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
