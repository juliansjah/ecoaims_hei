"""
Modul optimasi GA-MPC untuk ECO-AIMS HEI.

Menyediakan kelas GAMPCOptimizer untuk mengoptimalkan campuran energi
dan setpoint HVAC menggunakan MPC dengan GA sebagai solver.
"""
import numpy as np
import logging
import copy
from datetime import datetime
from typing import List, Dict, Any, Tuple

try:
    import do_mpc
    from do_mpc.controller import MPC
    from do_mpc.estimator import StateFeedback
    from do_mpc.model import Model
    from do_mpc.simulator import Simulator
    DOMPC_AVAILABLE = True
except ImportError:
    DOMPC_AVAILABLE = False
    do_mpc = None
    logging.warning("⚠️ do-mpc tidak tersedia. Optimizer GA-MPC akan dinonaktifkan.")

try:
    import casadi as ca
    CASADI_AVAILABLE = True
except ImportError:
    CASADI_AVAILABLE = False
    ca = None
    logging.warning("⚠️ CasADi tidak tersedia. Optimizer GA-MPC akan dinonaktifkan.")

# Impor dari modul lain
from utils.logging_setup import get_logger # Ganti path jika struktur utils berbeda
from utils.safety_monitor import SafetyMonitor # Ganti path jika struktur utils berbeda
from utils.validation import compute_error_metrics # Ganti path jika struktur utils berbeda

logger = get_logger("ECO-AIMS.HEI.GAMPCOptimizer")

class GAMPCOptimizer:
    """
    Optimizer utama berbasis GA-MPC untuk ECO-AIMS HEI.
    Mengoptimalkan campuran energi dan setpoint HVAC.
    """
    def __init__(self, config):
        """
        Inisialisasi GAMPCOptimizer.

        Args:
            config: Instance dari kelas EcoAimsConfig.
        """
        self.config = config

        # Cek ketersediaan library
        if not (DOMPC_AVAILABLE and CASADI_AVAILABLE):
            logger.error("do-mpc atau CasADi tidak tersedia. Optimizer GA-MPC dinonaktifkan.")
            self.enabled = False
            return

        self.enabled = True

        # Parameter Konfigurasi
        self.horizon_hours = config.horizon_hours
        self.t_step = config.optimization_interval_minutes / 60.0
        if self.t_step <= 0:
             logger.warning(f"Invalid t_step: {self.t_step}. Defaulting to 1.0 hour.")
             self.t_step = 1.0
        logger.info(f"GA-MPC t_step set to: {self.t_step} hours")

        self.grid_tariff = config.grid_tariff
        self.t_min = config.t_min
        self.t_max = config.t_max
        self.t_safe_min = config.t_safe_min
        self.t_safe_max = config.t_safe_max
        self.dew_margin = config.dew_margin
        
        # Parameter Battery
        self.bat_cap = getattr(config, 'battery_capacity_kwh', 13.5)
        self.bat_p_max = getattr(config, 'battery_max_power_kw', 5.0)

        # Parameter Fisika (RC Model)
        self.R = config.R
        self.C = config.C
        self.UA = config.UA

        # Parameter GA (contoh, bisa disesuaikan lewat config)
        self.ga_pop = 50
        self.ga_gen = 15
        self.ga_mutpb = 0.2
        self.ga_cxpb = 0.5

        # Inisialisasi Model MPC
        self.model = self._build_model()
        self.mpc = self._build_mpc()
        self.simulator = self._build_simulator()
        self.estimator = StateFeedback(self.model)

        # Placeholder for forecast data
        self.current_forecast = {
            'T_amb': [25.0] * (self.horizon_hours + 1),
            'GHI': [0.0] * (self.horizon_hours + 1),
            'Q_pv': [0.0] * (self.horizon_hours + 1),
            'Q_wind': [0.0] * (self.horizon_hours + 1),
            'T_dew': [20.0] * (self.horizon_hours + 1)
        }
        
        # Setup TVP functions
        self._setup_tvp(self.mpc)
        self._setup_tvp(self.simulator)
        
        # Setup MPC and Simulator (must be done after TVP setup)
        self.mpc.setup()
        self.simulator.setup()

        # Inisialisasi state awal (contoh)
        self.x0 = self.model.x(0)
        self.x0['T_zone'] = 25.0  # Derajat Celsius
        self.x0['T_surf'] = 25.0  # Derajat Celsius
        self.x0['SOC'] = 0.5      # 50% SOC
        # x0['T_amb'] akan di-update dari forecast
        
        self.mpc.x0 = self.x0
        self.mpc.set_initial_guess()
        self.simulator.x0 = self.x0
        # self.estimator.set_initial_state(self.x0) # StateFeedback doesn't need init

    def _build_model(self) -> Model:
        """
        Membangun model dinamis termal bangunan untuk MPC.

        Model ini merepresentasikan perubahan suhu ruangan dan permukaan
        berdasarkan beban termal, suhu luar, dan output HVAC.
        """
        # Gunakan CasADi untuk mendefinisikan model
        model_type = 'continuous'
        model = Model(model_type)

        # --- Variabel Status ---
        T_zone = model.set_variable(var_type='_x', var_name='T_zone', shape=(1,1)) # Suhu ruangan
        T_surf = model.set_variable(var_type='_x', var_name='T_surf', shape=(1,1)) # Suhu permukaan (thermal mass)
        SOC = model.set_variable(var_type='_x', var_name='SOC', shape=(1,1))      # State of Charge Battery (0-1)

        # --- Variabel Manipulasi (Control Inputs) ---
        # Daya pendinginan dari AC (kW)
        Q_cool = model.set_variable(var_type='_u', var_name='Q_cool') 
        # Daya Battery (+ Charge, - Discharge)
        P_bat = model.set_variable(var_type='_u', var_name='P_bat')

        # --- Variabel Parameter Terik Waktu (Time-Varying Parameters) ---
        # Ini adalah forecast yang akan diberikan ke MPC saat runtime
        T_amb_tvp = model.set_variable(var_type='_tvp', var_name='T_amb')
        GHI_tvp = model.set_variable(var_type='_tvp', var_name='GHI') # Solar Irradiance
        Q_pv_tvp = model.set_variable(var_type='_tvp', var_name='Q_pv') # Available PV power
        Q_wind_tvp = model.set_variable(var_type='_tvp', var_name='Q_wind') # Available Wind power
        T_dew_tvp = model.set_variable(var_type='_tvp', var_name='T_dew') # Dew Point Temp

        # --- ODE (Ordinary Differential Equations) ---
        # Asumsi model RC sederhana untuk ruangan dan permukaan
        # dT_zone/dt = (T_surf - T_zone) / (R*C) + UA*(T_amb - T_zone) / C + Q_cool / C
        
        # Konstanta (bisa disesuaikan)
        UA_C = self.UA / self.C # UA / C_total
        
        # ODE untuk T_zone
        T_zone_dot = (T_surf - T_zone) / (self.R * self.C) + UA_C * (T_amb_tvp - T_zone) + Q_cool / self.C
        model.set_rhs('T_zone', T_zone_dot)

        # ODE untuk T_surf (dengan thermal mass dan radiasi)
        alpha_surf = 0.7 # Absorptivity permukaan (sederhana)
        C_surf = self.C * 2 # Thermal mass permukaan (sederhana)
        T_surf_dot = (T_zone - T_surf) / (self.R * C_surf) + (GHI_tvp * alpha_surf) / C_surf
        model.set_rhs('T_surf', T_surf_dot)

        # ODE untuk Battery SOC
        # dSOC/dt = P_bat / Capacity (assuming perfect efficiency for simplicity)
        # Capacity in kWh, P_bat in kW. Time unit is hour? 
        # No, do-mpc usually treats time in seconds if not scaled.
        # But here t_step is in hours passed to set_param?
        # Standard physics: if t is seconds, then dSOC/dt = (P_bat kW) / (Cap kWh * 3600).
        # We need to check if simulator step is handled correctly.
        # Let's assume time unit is hours for simplicity in this high-level model, 
        # but usually ODEs are per second.
        # Let's use 1/3600 scale if time is seconds.
        # If t_step is 1 hour, integration will handle it.
        # Let's assume standard SI units (seconds) for ODE.
        model.set_rhs('SOC', P_bat / (self.bat_cap * 3600.0))

        model.setup()
        logger.debug("Model MPC berhasil dibangun.")
        return model

    def _build_mpc(self) -> MPC:
        """
        Membangun controller MPC.
        """
        mpc = MPC(self.model)

        # Setup MPC
        # Convert hours to seconds for standard ODE integration if needed,
        # but here we keep t_step in hours for simplicity of configuration interpretation.
        # If t_step is passed as 1.0 (hour), do-mpc integrates for 1.0 unit time.
        # If we want 1 hour steps, and ODE is in seconds, we should pass 3600.
        # Let's check init: self.t_step = config.optimization_interval_minutes / 60.0 (Hours)
        # If we use Hours as time unit, then P_bat (kW) * 1h = kWh.
        # So dSOC/dt = P_bat / Cap is correct if t is in hours.
        # Let's redefine ODE to use Hours as time base.
        # Then T_zone_dot should also be in K/h.
        # UA (W/K) / C (J/K) = (J/s/K) / (J/K) = 1/s.
        # So (UA/C) * 3600 is needed for 1/h.
        # REVISION: Let's stick to Seconds as time unit for robustness, so t_step must be seconds.
        
        t_step_seconds = self.t_step * 3600.0
        
        setup_mpc = {
            'n_horizon': self.horizon_hours,
            't_step': t_step_seconds, # Seconds
            'n_robust': 1, # Non-robust
            'open_loop': 0, # Closed-loop prediction
            'store_full_solution': True,
            'nlpsol_opts': {'ipopt.print_level': 0, 'ipopt.sb': 'yes', 'print_time': 0},
        }
        mpc.set_param(**setup_mpc)

        # --- Objective Function (Cost Function) ---
        # Minimize energy cost (grid usage) + deviation from comfort + penalty risk embun
        
        # Define expressions directly
        Q_cool = self.model.u['Q_cool']
        P_bat = self.model.u['P_bat']
        T_zone = self.model.x['T_zone']
        SOC = self.model.x['SOC']
        
        Q_pv = self.model.tvp['Q_pv']
        Q_wind = self.model.tvp['Q_wind']
        T_dew = self.model.tvp['T_dew']
        
        # Net Grid Usage = Load (Q_cool) + Battery Charge (P_bat) - Generation (PV + Wind)
        # Note: P_bat > 0 is Charging (Load), P_bat < 0 is Discharging (Source)
        net_load = Q_cool + P_bat - (Q_pv + Q_wind)
        Q_grid_expr = ca.fmax(0, net_load) # Only pay for import, no credit for export (simplified)
        
        dew_risk_expr = ca.fmax(0, (T_dew + self.dew_margin) - T_zone) * 100
        
        lterm = (
              0.1 * Q_grid_expr**2 # Biaya kuadrat dari penggunaan grid
            + 1.0 * (T_zone - 24.5)**2 # Deviasi dari setpoint ideal (24.5°C)
            + 10.0 * dew_risk_expr # Penalty jika mendekati titik embun
            + 0.01 * P_bat**2 # Penalty kecil untuk penggunaan baterai (cycle cost)
        )
        
        mterm = (
              1.0 * (T_zone - 24.5)**2 
            + 10.0 * dew_risk_expr
        )

        mpc.set_objective(mterm=mterm, lterm=lterm)

        # --- Constraints ---
        # HVAC
        mpc.bounds['lower','_u', 'Q_cool'] = 0.0
        mpc.bounds['upper','_u', 'Q_cool'] = 10.0 # Kapasitas AC (contoh)
        
        # Battery Power
        mpc.bounds['lower','_u', 'P_bat'] = -self.bat_p_max # Discharge limit
        mpc.bounds['upper','_u', 'P_bat'] = self.bat_p_max  # Charge limit
        
        # Battery SOC
        mpc.bounds['lower','_x', 'SOC'] = 0.2
        mpc.bounds['upper','_x', 'SOC'] = 0.9

        logger.debug("Controller MPC berhasil dibangun (belum di-setup).")
        return mpc

    def _build_simulator(self) -> Simulator:
        """
        Membangun simulator untuk model.
        """
        sim = Simulator(self.model)
        # Use same time step as MPC (seconds)
        t_step_seconds = self.t_step * 3600.0
        sim.set_param(t_step=t_step_seconds)
        
        logger.debug("Simulator berhasil dibangun (belum di-setup).")
        return sim
    
    def _setup_tvp(self, mpc_or_sim):
        """
        Setup Time-Varying Parameters (TVP) function for MPC or Simulator.
        """
        def tvp_fun(t_now):
            p_template = mpc_or_sim.get_tvp_template()
            
            # Determine horizon for loop based on object type
            if mpc_or_sim.__class__.__name__ == 'Simulator':
                loop_range = range(1)
            else:
                loop_range = range(self.horizon_hours + 1)
            
            # Populate TVP for the prediction horizon
            for k in loop_range:
                # Ensure we don't go out of bounds of the provided forecast
                idx = min(k, len(self.current_forecast['T_amb']) - 1)
                
                try:
                    p_template['_tvp', k, 'T_amb'] = self.current_forecast['T_amb'][idx]
                    p_template['_tvp', k, 'GHI'] = self.current_forecast['GHI'][idx]
                    p_template['_tvp', k, 'Q_pv'] = self.current_forecast['Q_pv'][idx]
                    p_template['_tvp', k, 'Q_wind'] = self.current_forecast['Q_wind'][idx]
                    p_template['_tvp', k, 'T_dew'] = self.current_forecast['T_dew'][idx]
                except Exception:
                    # Fallback for some do-mpc versions where _tvp is not the root key
                    p_template['T_amb', k] = self.current_forecast['T_amb'][idx]
                    p_template['GHI', k] = self.current_forecast['GHI'][idx]
                    p_template['Q_pv', k] = self.current_forecast['Q_pv'][idx]
                    p_template['Q_wind', k] = self.current_forecast['Q_wind'][idx]
                    p_template['T_dew', k] = self.current_forecast['T_dew'][idx]
                
            return p_template

        mpc_or_sim.set_tvp_fun(tvp_fun)

    def optimize_energy_mix(self, weather_forecast: Dict[str, List[float]], pv_forecast: List[float], wind_forecast: List[float] = None, soc_init: float = None):
        """
        Optimizes energy mix (Grid vs PV vs Wind vs Battery) by scheduling HVAC and Battery.
        
        Args:
            weather_forecast: Dict with keys 't_outdoor', 'ghi', 't_dew' (optional)
            pv_forecast: List of available PV power
            wind_forecast: List of available Wind power (optional)
            soc_init: Initial State of Charge (0.0 - 1.0) (optional)
            
        Returns:
            Dict containing optimized trajectories and status.
        """
        if not self.enabled:
            return {"status": "disabled", "error": "Optimizer disabled (missing dependencies)"}
            
        try:
            # 1. Update Forecast Data
            n_steps = len(weather_forecast.get('t_outdoor', []))
            if n_steps < self.horizon_hours:
                logger.warning(f"Forecast length ({n_steps}) shorter than horizon ({self.horizon_hours}). Padding with last value.")
            
            self.current_forecast['T_amb'] = weather_forecast.get('t_outdoor', [25.0] * self.horizon_hours)
            self.current_forecast['GHI'] = weather_forecast.get('ghi', [0.0] * self.horizon_hours)
            self.current_forecast['Q_pv'] = pv_forecast
            self.current_forecast['Q_wind'] = wind_forecast if wind_forecast else [0.0] * len(pv_forecast)
            
            # Calculate or get Dew Point
            if 't_dew' in weather_forecast:
                self.current_forecast['T_dew'] = weather_forecast['t_dew']
            else:
                # Simple approximation if not provided: T_dew = T_amb - 5 (Very rough)
                self.current_forecast['T_dew'] = [t - 5.0 for t in self.current_forecast['T_amb']]

            # 2. Set Initial State
            x0 = copy.copy(self.x0)
            if soc_init is not None:
                x0['SOC'] = max(0.2, min(0.9, soc_init)) # Clamp to bounds
                self.x0['SOC'] = x0['SOC'] # Update internal state too
            
            # 3. Execute MPC Step
            u0 = self.mpc.make_step(x0)
            
            # 4. Extract Results
            results = {
                "status": "optimal",
                "timestamp": datetime.now().isoformat(),
                "u_opt": {
                    "Q_cool": float(u0[0]),
                    "P_bat": float(u0[1]) # +Charge, -Discharge
                },
                "trajectory": {
                    "T_zone": [float(x) for x in self.mpc.data.prediction(('_x', 'T_zone'))[0]],
                    "SOC": [float(x) for x in self.mpc.data.prediction(('_x', 'SOC'))[0]],
                    "Q_cool": [float(u) for u in self.mpc.data.prediction(('_u', 'Q_cool'))[0]],
                    "P_bat": [float(u) for u in self.mpc.data.prediction(('_u', 'P_bat'))[0]],
                    "Q_grid": [
                        max(0, float(u_cool) + float(u_bat) - float(p_pv) - float(p_wind)) 
                        for u_cool, u_bat, p_pv, p_wind in zip(
                            self.mpc.data.prediction(('_u', 'Q_cool'))[0],
                            self.mpc.data.prediction(('_u', 'P_bat'))[0],
                            self.mpc.data.prediction(('_tvp', 'Q_pv'))[0],
                            self.mpc.data.prediction(('_tvp', 'Q_wind'))[0]
                        )
                    ]
                }
            }
            
            return results

        except Exception as e:
            logger.error(f"Optimization failed: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return {"status": "error", "message": str(e)}

    def optimize_setpoint_schedule(self, t_outdoor_forecast: list, supply_forecast: list):
        """
        Legacy wrapper for optimize_energy_mix to satisfy old interface.
        """
        weather = {'t_outdoor': t_outdoor_forecast, 'ghi': [0]*len(t_outdoor_forecast)}
        return self.optimize_energy_mix(weather, supply_forecast)
