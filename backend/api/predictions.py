"""
AI Model Predictions API Endpoints for AI Smart Chem Lab.
Provides direct REST access to all 4 machine learning models:
1. Reaction Outcome Forecasting
2. Multivariate Sensor Anomaly Detection
3. Equipment Predictive Maintenance & Health
4. Gas Concentration Forecast & Safety Assessment
Logs predictions into database for traceability.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.database.models import Prediction
from backend.services.ai_engine import ai_engine

router = APIRouter(prefix="/predictions", tags=["AI Predictions"])


@router.get("")
def list_predictions(
    prediction_type: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db)
):
    """Retrieve logged prediction events and current model status summary."""
    query = db.query(Prediction)
    if prediction_type:
        query = query.filter(Prediction.prediction_type == prediction_type)

    logged_preds = query.order_by(Prediction.created_at.desc()).limit(limit).all()

    return {
        "model_status": ai_engine.get_status(),
        "recent_predictions": [p.to_dict() for p in logged_preds]
    }


@router.post("/experiment")
def predict_experiment_outcome(data: Dict[str, Any], db: Session = Depends(get_db)):
    """
    Predict reaction outcome: SUCCESSFUL, UNSTABLE, or INCOMPLETE_OR_FAILED.
    Accepts pre-run parameters or in-situ telemetry frame.
    """
    try:
        result = ai_engine.predict_experiment(data)

        # Log prediction to database
        pred_rec = Prediction(
            prediction_type="experiment_outcome",
            equipment_id=data.get("equipment_id"),
            experiment_id=data.get("experiment_id"),
            input_features=data,
            predicted_value=result["predicted_outcome"],
            confidence=result["confidence"],
            details=result,
            created_at=datetime.utcnow()
        )
        db.add(pred_rec)
        db.commit()

        return {
            "outcome": result["predicted_outcome"],
            "predicted_outcome": result["predicted_outcome"],
            "confidence": f"{result['confidence']*100:.1f}%",
            "confidence_score": result["confidence"],
            "probabilities": result["probabilities"],
            "mode": result["mode"],
            "predicted_yield_pct": result.get("predicted_yield_pct"),
            "contributing_factors": result["contributing_factors"]
        }
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/anomaly")
def detect_sensor_anomaly(data: Dict[str, Any], db: Session = Depends(get_db)):
    """
    Detect abnormal laboratory sensor behavior and classify specific drift or failure fault.
    """
    try:
        result = ai_engine.detect_anomaly(data)

        # Log prediction
        pred_rec = Prediction(
            prediction_type="anomaly_detection",
            equipment_id=data.get("equipment_id"),
            input_features=data,
            predicted_value=result["anomaly_type"],
            confidence=result["confidence"],
            details=result,
            created_at=datetime.utcnow()
        )
        db.add(pred_rec)
        db.commit()

        return {
            "anomaly": result["is_anomaly"],
            "is_anomaly": result["is_anomaly"],
            "anomaly_type": result["anomaly_type"],
            "anomaly_score": result["anomaly_score"],
            "confidence": f"{result['confidence']*100:.1f}%",
            "probabilities": result["probabilities"],
            "contributing_sensors": result["contributing_sensors"]
        }
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/maintenance")
def predict_equipment_maintenance(data: Dict[str, Any], db: Session = Depends(get_db)):
    """
    Predict equipment health condition, 7-day failure risk, and recommended service action.
    """
    try:
        result = ai_engine.predict_maintenance(data)

        # Log prediction
        pred_rec = Prediction(
            prediction_type="predictive_maintenance",
            equipment_id=data.get("equipment_id"),
            input_features=data,
            predicted_value=result["condition"],
            confidence=result["condition_confidence"],
            details=result,
            created_at=datetime.utcnow()
        )
        db.add(pred_rec)
        db.commit()

        return {
            "maintenanceDue": result["maintenance_due"],
            "maintenance_due": result["maintenance_due"],
            "maintenance_risk": result["maintenance_risk"],
            "confidence": f"{result['condition_confidence']*100:.1f}%",
            "health_score": result["health_score"],
            "condition": result["condition"],
            "recommended_action": result["recommended_action"]
        }
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/gas")
def monitor_and_forecast_gas(data: Dict[str, Any], db: Session = Depends(get_db)):
    """
    Estimate headspace off-gas marker concentration and evaluate safety threshold compliance.
    """
    try:
        result = ai_engine.monitor_gas(data)

        # Log prediction
        pred_rec = Prediction(
            prediction_type="gas_monitoring",
            equipment_id=data.get("equipment_id"),
            input_features=data,
            predicted_value=result["risk_level"],
            confidence=result["confidence"],
            details=result,
            created_at=datetime.utcnow()
        )
        db.add(pred_rec)
        db.commit()

        return {
            "risk": result["risk_level"],
            "risk_level": result["risk_level"],
            "confidence": f"{result['confidence']*100:.1f}%",
            "current_gas_ppm": result["current_gas_ppm"],
            "predicted_gas_ppm": result["predicted_gas_ppm"],
            "threshold_band": result["threshold_band"],
            "trend": result["trend"],
            "safe_limit_ppm": result["safe_limit_ppm"],
            "recommended_action": result["recommended_action"]
        }
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
