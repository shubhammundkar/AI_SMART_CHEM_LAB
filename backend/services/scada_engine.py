"""
Live SCADA / DCS Process Control Engine for AI Smart Chem Lab.
Manages real-time reactor actuators (cooling/heating jacket, feed pump, agitator,
vent valve), AUTO PID vs MANUAL control, automated safety interlocks (SIS),
and 2-second dynamic physics updates across all 8 laboratory stations.
"""

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
import math
from typing import Any, Deque, Dict, List, Optional

from backend.services.chem_engine import REACTION_TEMPLATES, ReactionTemplate


EQUIPMENT_IDS = [f"EQ-LAB-0{i}" for i in range(1, 9)]
TEMPLATE_BY_KEY: Dict[str, ReactionTemplate] = {t.key: t for t in REACTION_TEMPLATES}


@dataclass
class ScadaStationState:
    equipment_id: str
    active: bool = False
    reaction_key: Optional[str] = None
    reaction_name: str = "Idle"
    equation: str = ""
    mode: str = "AUTO"                  # AUTO (PID) or MANUAL
    target_temp_C: float = 25.0
    cooling_valve_pct: float = 20.0
    heating_power_pct: float = 0.0
    feed_pump_pct: float = 100.0
    agitator_rpm: float = 350.0
    vent_valve_open: bool = False
    interlock_tripped: bool = False
    interlock_reason: Optional[str] = None

    # Live process variables
    live_temp_C: float = 24.0
    live_pH: Optional[float] = 7.0
    live_pressure_bar: float = 1.01
    live_gas_ppm: float = 15.0
    conversion_pct: float = 0.0
    tick_count: int = 0
    history: Deque[Dict[str, Any]] = field(default_factory=lambda: deque(maxlen=30))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "equipment_id": self.equipment_id,
            "active": self.active,
            "reaction_key": self.reaction_key,
            "reaction_name": self.reaction_name,
            "equation": self.equation,
            "mode": self.mode,
            "target_temp_C": round(self.target_temp_C, 1),
            "cooling_valve_pct": round(self.cooling_valve_pct, 1),
            "heating_power_pct": round(self.heating_power_pct, 1),
            "feed_pump_pct": round(self.feed_pump_pct, 1),
            "agitator_rpm": round(self.agitator_rpm, 0),
            "vent_valve_open": self.vent_valve_open,
            "interlock_tripped": self.interlock_tripped,
            "interlock_reason": self.interlock_reason,
            "live_temp_C": round(self.live_temp_C, 2),
            "live_pH": round(self.live_pH, 2) if self.live_pH is not None else None,
            "live_pressure_bar": round(self.live_pressure_bar, 3),
            "live_gas_ppm": round(self.live_gas_ppm, 1),
            "conversion_pct": round(self.conversion_pct, 1),
            "history": list(self.history),
        }


class ScadaEngine:
    """Singleton managing live SCADA state for EQ-LAB-01 .. EQ-LAB-08."""

    def __init__(self) -> None:
        self.stations: Dict[str, ScadaStationState] = {
            eq_id: ScadaStationState(equipment_id=eq_id) for eq_id in EQUIPMENT_IDS
        }

    def list_reactions(self) -> List[Dict[str, Any]]:
        return [
            {
                "key": t.key,
                "name": t.name,
                "category": t.category,
                "equation": t.equation,
                "opt_temp_C": t.opt_temp_C,
                "max_safe_temp_C": t.max_safe_temp_C,
                "target_ph": t.target_ph,
                "delta_h_kj_mol": t.delta_h_kj_mol,
                "gas_mol_per_rxn": t.gas_mol_per_rxn,
            }
            for t in REACTION_TEMPLATES
        ]

    def get_all_states(self) -> Dict[str, Any]:
        return {
            "stations": {eq_id: st.to_dict() for eq_id, st in self.stations.items()},
            "reactions": self.list_reactions(),
        }

    def start_reaction(
        self,
        equipment_id: str,
        reaction_key: str,
        initial_temp_C: Optional[float] = None,
        initial_ph: Optional[float] = None,
        initial_pressure_bar: float = 1.01,
        mode: str = "AUTO",
    ) -> Dict[str, Any]:
        st = self.stations.get(equipment_id)
        if not st:
            raise ValueError(f"Unknown equipment_id: {equipment_id}")
        tmpl = TEMPLATE_BY_KEY.get(reaction_key)
        if not tmpl:
            raise ValueError(f"Unknown reaction_key: {reaction_key}")

        st.active = True
        st.reaction_key = tmpl.key
        st.reaction_name = tmpl.name
        st.equation = tmpl.equation
        st.mode = mode if mode in ("AUTO", "MANUAL") else "AUTO"
        st.target_temp_C = initial_temp_C if initial_temp_C is not None else tmpl.opt_temp_C
        st.live_temp_C = st.target_temp_C
        st.live_pH = initial_ph if initial_ph is not None else (tmpl.target_ph if tmpl.target_ph is not None else None)
        st.live_pressure_bar = initial_pressure_bar
        st.live_gas_ppm = 15.0
        st.conversion_pct = 0.0
        st.cooling_valve_pct = 30.0
        st.heating_power_pct = 15.0
        st.feed_pump_pct = 100.0
        st.agitator_rpm = 400.0
        st.vent_valve_open = False
        st.interlock_tripped = False
        st.interlock_reason = None
        st.tick_count = 0
        st.history.clear()
        self._record_point(st)
        return st.to_dict()

    def stop_reaction(self, equipment_id: str) -> Dict[str, Any]:
        st = self.stations.get(equipment_id)
        if not st:
            raise ValueError(f"Unknown equipment_id: {equipment_id}")
        st.active = False
        st.feed_pump_pct = 0.0
        st.heating_power_pct = 0.0
        st.cooling_valve_pct = 100.0
        st.vent_valve_open = True
        st.reaction_name = "Quenched / Idle"
        return st.to_dict()

    def update_controls(self, equipment_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        st = self.stations.get(equipment_id)
        if not st:
            raise ValueError(f"Unknown equipment_id: {equipment_id}")

        if updates.get("reset_interlock"):
            st.interlock_tripped = False
            st.interlock_reason = None

        if "mode" in updates and updates["mode"] in ("AUTO", "MANUAL"):
            st.mode = updates["mode"]
        if "target_temp_C" in updates and updates["target_temp_C"] is not None:
            st.target_temp_C = max(10.0, min(120.0, float(updates["target_temp_C"])))
        if "cooling_valve_pct" in updates and updates["cooling_valve_pct"] is not None:
            st.cooling_valve_pct = max(0.0, min(100.0, float(updates["cooling_valve_pct"])))
        if "heating_power_pct" in updates and updates["heating_power_pct"] is not None:
            st.heating_power_pct = max(0.0, min(100.0, float(updates["heating_power_pct"])))
        if "feed_pump_pct" in updates and updates["feed_pump_pct"] is not None:
            st.feed_pump_pct = max(0.0, min(100.0, float(updates["feed_pump_pct"])))
        if "agitator_rpm" in updates and updates["agitator_rpm"] is not None:
            st.agitator_rpm = max(0.0, min(1000.0, float(updates["agitator_rpm"])))
        if "vent_valve_open" in updates and updates["vent_valve_open"] is not None:
            st.vent_valve_open = bool(updates["vent_valve_open"])

        return st.to_dict()

    def _record_point(self, st: ScadaStationState) -> None:
        st.history.append({
            "time": datetime.utcnow().strftime("%H:%M:%S"),
            "temp_C": round(st.live_temp_C, 2),
            "pH": round(st.live_pH, 2) if st.live_pH is not None else None,
            "pressure_bar": round(st.live_pressure_bar, 3),
            "gas_ppm": round(st.live_gas_ppm, 1),
            "conversion_pct": round(st.conversion_pct, 1),
        })

    def tick_all(self) -> None:
        """Advance physics, PID control, and safety interlocks for all active SCADA stations."""
        for st in self.stations.values():
            if not st.active or not st.reaction_key:
                continue
            tmpl = TEMPLATE_BY_KEY.get(st.reaction_key)
            if not tmpl:
                continue

            st.tick_count += 1

            # 1. Automated Safety Interlocks (SIS)
            if st.live_temp_C > 85.0:
                st.interlock_tripped = True
                st.interlock_reason = f"HIGH-HIGH TEMP TRIP ({st.live_temp_C:.1f} °C > 85.0 °C): Feed cut & Cooling 100%"
                st.feed_pump_pct = 0.0
                st.heating_power_pct = 0.0
                st.cooling_valve_pct = 100.0
            elif st.live_pressure_bar > 2.2:
                st.interlock_tripped = True
                st.interlock_reason = f"HIGH PRESSURE TRIP ({st.live_pressure_bar:.2f} bar > 2.20 bar): Vent opened & Feed cut"
                st.vent_valve_open = True
                st.feed_pump_pct = 0.0

            # 2. PID Control in AUTO mode (unless interlock tripped)
            if st.mode == "AUTO" and not st.interlock_tripped:
                err = st.target_temp_C - st.live_temp_C
                if err > 0.5:
                    st.heating_power_pct = min(100.0, err * 8.0)
                    st.cooling_valve_pct = max(5.0, 20.0 - err * 2.0)
                elif err < -0.5:
                    st.heating_power_pct = 0.0
                    st.cooling_valve_pct = min(100.0, 25.0 + abs(err) * 10.0)
                else:
                    st.heating_power_pct = 10.0
                    st.cooling_valve_pct = 25.0

            # 3. Reaction kinetics & conversion progress
            temp_factor = math.exp(-((abs(st.live_temp_C - tmpl.opt_temp_C) / 35.0) ** 2))
            mix_factor = 0.4 + 0.6 * (st.agitator_rpm / 500.0)
            feed_factor = st.feed_pump_pct / 100.0
            d_conv = max(0.0, (100.0 - st.conversion_pct) * 0.08 * temp_factor * mix_factor * feed_factor)
            st.conversion_pct = min(99.5, st.conversion_pct + d_conv)

            # 4. Thermal balance (reaction heat + heater - jacket cooling - ambient loss)
            exo_heat = (-tmpl.delta_h_kj_mol / 60.0) * (d_conv / 3.0)
            heater_heat = (st.heating_power_pct / 100.0) * 1.8
            jacket_cool = (st.cooling_valve_pct / 100.0) * max(0.1, (st.live_temp_C - 18.0) * 0.12)
            ambient_loss = (st.live_temp_C - 24.0) * 0.02
            st.live_temp_C = max(10.0, min(125.0, st.live_temp_C + exo_heat + heater_heat - jacket_cool - ambient_loss))

            # 5. pH evolution toward target_ph
            if tmpl.target_ph is not None and st.live_pH is not None:
                st.live_pH += (tmpl.target_ph - st.live_pH) * 0.12 * feed_factor

            # 6. Gas evolution & Pressure dynamics
            gas_gen = tmpl.gas_mol_per_rxn * d_conv * 3.5
            if st.vent_valve_open:
                st.live_pressure_bar += (1.01 - st.live_pressure_bar) * 0.35
                st.live_gas_ppm = max(12.0, st.live_gas_ppm * 0.72)
            else:
                st.live_pressure_bar = min(2.8, st.live_pressure_bar + gas_gen * 0.015)
                st.live_gas_ppm = min(500.0, max(12.0, st.live_gas_ppm + gas_gen * 2.5))

            self._record_point(st)


scada_engine = ScadaEngine()
