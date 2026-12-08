"""
Laboratory Sensor and Telemetry Simulator for AI Smart Chem Lab.
Generates scientifically plausible sensor telemetry (temperature, pH, pressure, humidity,
gas concentration, vibration, motor current) and simulates sensor drifts and equipment faults.
Clearly demarcated as software simulation data, not wet-laboratory physical hardware signals.
"""

from datetime import datetime
import math
import random
from typing import Any, Dict, List, Optional


class SensorSimulator:
    """
    Simulates physical chemical laboratory sensor streams with dynamic thermodynamic
    behavior, kinetic noise, and configurable anomaly injection modes.
    """

    def __init__(self):
        # Active fault injection states keyed by equipment_id
        # Value is an anomaly type: None, 'TEMPERATURE_SENSOR_DRIFT', 'COMBINED_THERMAL_RUNAWAY', etc.
        self.injected_faults: Dict[str, str] = {}
        
        # State tracking for persistent simulation steps
        self.equipment_states: Dict[str, Dict[str, Any]] = {}

    def inject_fault(self, equipment_id: str, fault_type: str) -> None:
        """Inject simulated sensor drift or equipment failure onto a specific station."""
        self.injected_faults[equipment_id] = fault_type

    def clear_fault(self, equipment_id: str) -> None:
        """Clear active simulated fault from equipment station."""
        if equipment_id in self.injected_faults:
            del self.injected_faults[equipment_id]

    def clear_all_faults(self) -> None:
        """Clear all active fault injections across the entire laboratory."""
        self.injected_faults.clear()

    def get_equipment_fault(self, equipment_id: str) -> str:
        """Get current injected fault for equipment (or 'NONE')."""
        return self.injected_faults.get(equipment_id, "NONE")

    def simulate_telemetry_tick(
        self,
        equipment_id: str,
        reaction_category: str = "acid_base_neutralization",
        temperature_setpoint: float = 25.0,
        elapsed_seconds: float = 60.0,
        equipment_runtime_hours: float = 120.0,
        equipment_run_count: int = 45,
        is_idle: bool = False
    ) -> Dict[str, Any]:
        """
        Generate next realistic telemetry frame for given equipment and reaction context.
        Incorporates thermal transfer lag, chemical off-gassing, mechanical vibration,
        and applies any active injected faults.
        """
        fault = self.get_equipment_fault(equipment_id)

        if is_idle:
            # Idle Station Baseline: realistic ambient laboratory conditions
            # ~22-25 °C, ~101.3 kPa, low gas 5-15 ppm, ~0 vibration, ~0 motor current
            sim_temp = 23.5 + random.gauss(0.0, 0.3)
            sim_pH = 7.0 + random.gauss(0.0, 0.05)
            sim_pressure = 101.325 + random.gauss(0.0, 0.15)
            sim_humidity = 48.0 + random.gauss(0.0, 0.5)
            sim_gas = max(2.0, 10.0 + random.gauss(0.0, 1.0))
            sim_vibration = max(0.01, 0.05 + random.gauss(0.0, 0.01))
            sim_current = max(0.0, random.gauss(0.02, 0.01))
        else:
            # Running Station Thermodynamic Baseline
            # Smooth approach to setpoint with minor thermal convection oscillation
            time_factor = min(1.0, elapsed_seconds / 300.0)
            ambient_temp = 22.0
            base_temp = ambient_temp + (temperature_setpoint - ambient_temp) * (1.0 - math.exp(-elapsed_seconds / 120.0))
            temp_noise = random.gauss(0.0, 0.4)
            sim_temp = base_temp + temp_noise

            # Baseline pH
            is_ester = reaction_category == "esterification"
            if is_ester:
                sim_pH = None
            elif reaction_category == "acid_base_neutralization":
                # Evolves toward neutral 7.0
                sim_pH = 7.0 + random.gauss(0.0, 0.25)
            elif "acid" in reaction_category:
                sim_pH = 3.5 + random.gauss(0.0, 0.3)
            elif "hydrolysis" in reaction_category:
                sim_pH = 5.8 + random.gauss(0.2, 0.2)
            else:
                sim_pH = 6.8 + random.gauss(0.0, 0.3)

            # Baseline Pressure (atmospheric nominal: 101.325 kPa)
            pressure_noise = random.gauss(0.0, 0.6)
            sim_pressure = 101.325 + pressure_noise

            # Baseline Humidity (nominal: 45 - 55%)
            humidity_noise = random.gauss(0.0, 0.8)
            sim_humidity = 50.0 + humidity_noise

            # Baseline Gas Concentration (ppm)
            if "gas_evolution" in reaction_category or "fermentation" in reaction_category:
                gas_base = 65.0 + (elapsed_seconds * 0.05)
            elif "peroxide" in reaction_category:
                gas_base = 45.0 + (elapsed_seconds * 0.03)
            else:
                gas_base = 18.0
            gas_noise = random.gauss(0.0, 1.5)
            sim_gas = max(1.0, gas_base + gas_noise)

            # Baseline Mechanical Vibration & Motor Current
            wear_factor = min(1.5, equipment_runtime_hours / 500.0)
            base_vibration = 1.0 + (wear_factor * 0.3) + random.gauss(0.0, 0.1)
            sim_vibration = max(0.2, base_vibration)

            base_current = 4.0 + (wear_factor * 0.2) + random.gauss(0.0, 0.15)
            sim_current = max(0.5, base_current)

        # ---------------------------------------------------------------------
        # Apply Injected Fault Dynamics if active
        # ---------------------------------------------------------------------
        if fault == "TEMPERATURE_SENSOR_DRIFT":
            # Significant thermocouple calibration offset (+55 °C if idle to reach ~78 °C DEMO_WATCH, or +18.5 °C if running)
            sim_temp += 55.0 if is_idle else 18.5
        elif fault == "COMBINED_THERMAL_RUNAWAY":
            # Rapid runaway temperature spike and gas venting (>90 °C DEMO_HIGH / CRITICAL)
            sim_temp += 75.0 if is_idle else 48.0
            sim_gas += 350.0
            sim_pressure += 42.0
        elif fault == "PRESSURE_SENSOR_DRIFT":
            # Transducer drift offset (+35.0 kPa)
            sim_pressure += 35.0
        elif fault == "PRESSURE_LEAK_FAULT":
            # Vessel vacuum or seal degradation (-32.0 kPa)
            sim_pressure -= 32.0
        elif fault == "GAS_SENSOR_DRIFT":
            # Headspace gas drift (+220.0 ppm)
            sim_gas += 220.0
        elif fault == "HUMIDITY_SENSOR_DRIFT":
            # Condenser sensor saturation (+42.0%)
            sim_humidity = min(98.0, sim_humidity + 42.0)
        elif fault == "PH_SENSOR_DRIFT" and sim_pH is not None:
            # Glass electrode slope degradation (+5.2 pH)
            sim_pH = min(13.8, sim_pH + 5.2)
        elif fault == "EQUIPMENT_VIBRATION_HIGH":
            # Mechanical cavitation / bearing vibration spike
            sim_vibration += 4.5
            sim_current += 3.8

        return {
            "equipment_id": equipment_id,
            "reaction_category": reaction_category,
            "temperature_setpoint_degC": round(temperature_setpoint, 2),
            "temperature_sensor_degC": round(sim_temp, 2),
            "temperature": round(sim_temp, 2),
            "pH_measured": round(sim_pH, 2) if sim_pH is not None else None,
            "pH": round(sim_pH, 2) if sim_pH is not None else None,
            "pressure_absolute_kPa": round(sim_pressure, 2),
            "pressure": round(sim_pressure, 2),
            "relative_humidity_pct": round(sim_humidity, 1),
            "humidity": round(sim_humidity, 1),
            "gas_marker_concentration_ppm": round(sim_gas, 1),
            "gas": round(sim_gas, 1),
            "pump_vibration_rms_mm_s": round(sim_vibration, 2),
            "vibration": round(sim_vibration, 2),
            "motor_current_A": round(sim_current, 2),
            "equipment_runtime_hours": round(equipment_runtime_hours, 2),
            "equipment_run_count": equipment_run_count,
            "anomaly_injected": fault != "NONE",
            "active_fault": fault,
            "timestamp": datetime.utcnow().isoformat(),
            "is_simulation": True,
            "simulation_scenario": "DYNAMIC_SYNTHETIC_SIMULATION"
        }


simulator = SensorSimulator()
