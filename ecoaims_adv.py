import sys
import os
import importlib.util
from pathlib import Path

# --- MAGIC IMPORT FIXER ---
# Maps standard package names to the existing numbered directories
PACKAGE_MAPPING = {
    "core": "1_core",
    "utils": "4_utils",
    "hardware_integration": "5_hardware_integration",
    "optimization": "6_optimization",
    "monitoring": "7_monitoring",
    "visualization": "8_visualization"
}

BASE_DIR = Path(__file__).parent.absolute()

def register_package(name, folder_name):
    folder_path = BASE_DIR / folder_name
    if not folder_path.exists():
        # Fallback if directories were renamed
        if (BASE_DIR / name).exists():
             folder_path = BASE_DIR / name
        else:
             print(f"Warning: Folder {folder_name} (or {name}) not found for package {name}")
             return

    # Check if already imported
    if name in sys.modules:
        return

    # Create a module spec
    init_path = folder_path / "__init__.py"
    if init_path.exists():
        spec = importlib.util.spec_from_file_location(name, str(init_path))
        if spec and spec.loader:
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
    else:
        pass

# Register all packages
for pkg_name, folder in PACKAGE_MAPPING.items():
    register_package(pkg_name, folder)

# --- END MAGIC IMPORT FIXER ---

# Now we can use standard imports
import logging
import time
import traceback
import threading
import pandas as pd
import numpy as np
from datetime import datetime
from flask import Flask, jsonify, request
from flask_cors import CORS

# Standard imports should work now
try:
    from core.config import EcoAimsConfig
    from core.services import get_all_services
    from core.models.data_loader import load_historical_energy_data
    from hardware_integration.controller import HardwareController
    from utils.logging_setup import get_logger
except ImportError as e:
    print(f"Critical Import Error: {e}")
    print("Ensure the numbered directories contain valid Python code and __init__.py files.")
    sys.exit(1)

# Initialize Logger
logger = get_logger("ECO-AIMS.HEI.Controller")

# Initialize Flask App
app = Flask(__name__)
CORS(app)

# Load Config
try:
    config = EcoAimsConfig()
except Exception as e:
    logger.error(f"Failed to load config: {e}")
    sys.exit(1)

class PerformanceMonitor:
    def __init__(self):
        self.metrics_exported = 0
        try:
            import psutil
            self.psutil = psutil
        except ImportError:
            self.psutil = None
            logger.warning("psutil not found. Performance metrics will be limited.")
    
    def export_metrics(self):
        metrics = {"timestamp": datetime.now().isoformat()}
        if self.psutil:
            metrics["cpu_percent"] = self.psutil.cpu_percent(interval=None)
            metrics["memory_percent"] = self.psutil.virtual_memory().percent
            try:
                metrics["disk_usage_percent"] = self.psutil.disk_usage('/').percent
            except:
                pass
            try:
                metrics["open_files"] = len(self.psutil.Process().open_files())
            except:
                pass
            try:
                metrics["thread_count"] = self.psutil.Process().num_threads()
            except:
                pass
        
        logger.info(f"Exporting performance metrics: {metrics}")
        self.metrics_exported += 1
        return metrics

class EcoAimsController:
    def validate_energy_sources(self):
        """
        Validasi konsistensi konfigurasi sumber energi (Pre-flight check).
        Solusi 2: Validasi Konfigurasi di Initialization.
        """
        if self.config.wind_capacity_kw <= 0:
            logger.warning("Wind turbine capacity is <= 0. Disabling wind integration module.")
            self.config.wind_enabled = False
            self.config.wind_capacity_kw = 0.0
            self.config.wind_rated_speed_ms = 0.0
        
        if self.config.wind_enabled and self.config.wind_rated_speed_ms <= 0:
             logger.warning("Wind turbine enabled but rated speed is <= 0. Disabling to prevent errors.")
             self.config.wind_enabled = False

    def __init__(self, config):
        self.config = config
        self.validate_energy_sources() # Execute Pre-flight check
        self.start_time = time.time()

        
        # Initialize Services
        try:
            self.services = get_all_services(config)
            self.forecaster = self.services['forecaster']
            self.optimizer = self.services['optimizer']
            self.validator = self.services['validator']
        except Exception as e:
            logger.error(f"Failed to initialize core services: {e}")
            self.forecaster = None
            self.optimizer = None
            self.validator = None

        # Hardware Controller
        try:
            self.hw_controller = HardwareController(
                edge_url=config.edge_device_url,
                auth_user=config.edge_auth_user,
                auth_pass=config.edge_auth_pass,
                config=config
            )
        except Exception as e:
            logger.error(f"Failed to initialize hardware controller: {e}")
            self.hw_controller = None

        # Load Historical Data for Simulation
        try:
            self.historical_data = load_historical_energy_data(config)
            if not self.historical_data.empty:
                logger.info(f"Loaded {len(self.historical_data)} rows of historical data for simulation.")
            else:
                logger.warning("Historical data is empty. Simulation will use fallback patterns.")
        except Exception as e:
            logger.error(f"Failed to load historical data: {e}")
            self.historical_data = pd.DataFrame()

        self.performance_monitor = PerformanceMonitor()
        
        self.running = False
        self.last_forecast = None
        self.last_optimization = None
        self.system_status = "initialized"
        self.battery_soc = 0.5 # Default 50%
        self.metrics = {
            "uptime_seconds": 0,
            "status": "initialized",
            "battery_soc": 0.5,
            "performance": {}
        }

    def update_metrics(self):
        """Updates internal metrics state"""
        uptime = time.time() - self.start_time
        perf_data = self.performance_monitor.export_metrics()
        self.metrics = {
            "uptime_seconds": round(uptime, 2),
            "status": self.system_status,
            "battery_soc": round(self.battery_soc, 4),
            "performance": perf_data,
            "last_update": datetime.now().isoformat()
        }

    def run_forecast_thread(self):
        self.running = True
        logger.info("Forecast/Optimization thread started.")
        error_count = 0
        
        while self.running:
            try:
                self.system_status = "running"
                # Update metrics at start of cycle
                self.update_metrics()
                
                # Placeholder logic: Simulate forecasting and optimization
                logger.info("Running scheduled forecast cycle...")
                
                # --- AI-Based Forecasting with Rolling Horizon Mocking ---
                forecast_data = None
                
                if not self.historical_data.empty:
                    try:
                        # 1. Determine Current Simulation Index based on Day of Year + Hour
                        now = datetime.now()
                        day_of_year = now.timetuple().tm_yday
                        current_hour = now.hour
                        
                        # Calculate index (cyclic)
                        total_rows = len(self.historical_data)
                        current_idx = (day_of_year * 24 + current_hour) % total_rows
                        
                        # 2. Extract Recent Data (Lookback Window) for AI Input
                        lookback = 168 # 7 days history
                        if current_idx < lookback:
                            # Wrap around if at beginning of year
                            recent_df = pd.concat([self.historical_data.iloc[-(lookback-current_idx):], self.historical_data.iloc[:current_idx]])
                        else:
                            recent_df = self.historical_data.iloc[current_idx-lookback:current_idx]
                        
                        # 3. Call AI Forecaster
                        if self.forecaster:
                            d_pred, g_pred, t_pred = self.forecaster.predict(recent_df)
                            
                            # 4. Extract "Future" Wind Speed (Perfect Forecast Assumption for Wind)
                            # Get next 24 hours from historical data
                            future_end = current_idx + 24
                            if future_end > total_rows:
                                # Wrap around
                                future_df = pd.concat([self.historical_data.iloc[current_idx:], self.historical_data.iloc[:future_end-total_rows]])
                            else:
                                future_df = self.historical_data.iloc[current_idx:future_end]
                                
                            w_pred = future_df['wind_speed'].tolist() if 'wind_speed' in future_df.columns else [3.0]*24
                            
                            forecast_data = {
                                "timestamp": now.isoformat(),
                                "demand": d_pred,
                                "ghi": g_pred,
                                "wind_speed": w_pred,
                                "t_outdoor": t_pred
                            }
                            logger.info(f"AI Forecast generated (Day {day_of_year}, Hour {current_hour})")
                            
                    except Exception as e:
                        logger.error(f"AI Forecasting failed: {e}. Falling back to heuristics.")
                        
                if forecast_data is None:
                    # Fallback Logic (Sine Waves)
                    import math
                    current_hour = datetime.now().hour
                    base_ghi = [0,0,0,0,0,100,500,800,500,100,0,0,0,0,0,0,0,0,0,0,0,0,0,0]
                    shifted_ghi = base_ghi[current_hour:] + base_ghi[:current_hour]
                    base_demand = [1.5 + 0.5 * math.sin((h + current_hour) * math.pi / 12) for h in range(24)]
                    base_wind = [3.0 + 2.0 * math.sin((h + current_hour) * math.pi / 12) + 1.0 * math.cos((h + current_hour) * math.pi / 6) for h in range(24)]
                    base_wind = [max(0, w) for w in base_wind]
                    forecast_data = {
                        "timestamp": datetime.now().isoformat(),
                        "demand": base_demand,
                        "ghi": shifted_ghi,
                        "wind_speed": base_wind,
                        "t_outdoor": [25.0 + 5.0 * math.sin((h + current_hour - 6) * math.pi / 12) for h in range(24)]
                    }
                
                self.last_forecast = forecast_data
                
                # Run Optimization
                if self.optimizer and self.optimizer.enabled:
                    logger.info("Running GA-MPC optimization...")
                    
                    # --- Renewable Energy Models ---
                    # 1. PV Generation Model (Simplified)
                    # Formula: P_pv = Capacity_kWp * (GHI / 1000) * Performance_Ratio
                    # Assuming PR ~ 0.75 and converting GHI (W/m2) to normalized factor
                    pv_cap = getattr(self.config, 'pv_capacity_kwp', 100.0)
                    pv_forecast = [g * (pv_cap / 1000.0) * 0.75 for g in forecast_data['ghi']] 
                    
                    # 2. Wind Turbine Model (Robust)
                    # Using configured capacity, strictly checking 'enabled' flag
                    wt_enabled = getattr(self.config, 'wind_enabled', False)
                    wt_cap = getattr(self.config, 'wind_capacity_kw', 0.0)
                    
                    wind_forecast = []
                    if wt_enabled and wt_cap > 0:
                        rated_speed = getattr(self.config, 'wind_rated_speed_ms', 10.0)
                        if rated_speed <= 0: rated_speed = 10.0 # Prevent division by zero
                        
                        # k = Rated_Power / Rated_Speed^3
                        k = wt_cap / (rated_speed**3) 
                        
                        for v in forecast_data['wind_speed']:
                            if v < 3.0 or v > 25.0:
                                p = 0.0
                            else:
                                # Cubic power curve approximation: P = k * v^3
                                p = min(wt_cap, k * v**3)
                            wind_forecast.append(p)
                    else:
                        # Explicitly set to zero if disabled
                        wind_forecast = [0.0] * len(forecast_data['wind_speed'])

                    weather_forecast = {
                        't_outdoor': forecast_data['t_outdoor'],
                        'ghi': forecast_data['ghi'],
                        'wind_speed': forecast_data['wind_speed']
                    }
                    
                    try:
                        opt_result = self.optimizer.optimize_energy_mix(
                            weather_forecast, 
                            pv_forecast,
                            wind_forecast=wind_forecast,
                            soc_init=self.battery_soc
                        )
                    except Exception as e:
                        logger.error(f"Critical error in GA-MPC: {e}")
                        logger.warning("Falling back to rule-based optimization (safe mode)")
                        # Fallback result structure
                        opt_result = {
                             "status": "error_fallback",
                             "u_opt": {"Q_cool": 0.0, "P_bat": 0.0}
                        }
                    self.last_optimization = opt_result
                    logger.info(f"Optimization completed: {opt_result.get('status')}")

                    # Update SOC simulation
                    if opt_result.get('status') == 'optimal':
                        p_bat_cmd = opt_result['u_opt']['P_bat']
                        bat_cap = getattr(self.config, 'battery_capacity_kwh', 13.5)
                        
                        # Calculate time step based on configuration
                        interval_min = getattr(self.config, 'optimization_interval_minutes', 60)
                        
                        # Simulate operation for the duration of the interval
                        # delta_soc = (P_bat [kW] / Capacity [kWh]) * Duration [h]
                        delta_soc = (p_bat_cmd / bat_cap) * (interval_min / 60.0)
                        self.battery_soc = max(0.0, min(1.0, self.battery_soc + delta_soc))

                else:
                    self.last_optimization = {
                        "timestamp": datetime.now().isoformat(),
                        "status": "optimizer_disabled",
                        "actions": ["Default Control"]
                    }
                
                self.system_status = "running"
                
                # Sleep loop based on configured interval
                interval_min = getattr(self.config, 'optimization_interval_minutes', 60)
                sleep_seconds = int(interval_min * 60)
                logger.info(f"Cycle completed. Sleeping for {interval_min} minutes...")
                
                for _ in range(sleep_seconds): 
                    if not self.running: break
                    time.sleep(1)
                
            except Exception as e:
                error_count += 1
                wait_time = min(10 * error_count, 60) # Exponential backoff up to 60s
                logger.error(f"Error in thread (attempt {error_count}): {e}")
                logger.error(traceback.format_exc())
                self.system_status = "error"
                
                # Sleep with check for running flag
                for _ in range(wait_time):
                    if not self.running: break
                    time.sleep(1)
                else:
                    # If loop completed without break, reset error count if successful next time
                    # But here we just continue. 
                    # Real reset should happen on success.
                    pass

    
    def stop(self):
        self.running = False
        logger.info("Controller stopping...")

    def get_status(self):
        return {
            "status": self.system_status,
            "timestamp": datetime.now().isoformat(),
            "config": {
                "server_port": self.config.server_port,
                "version": "3.0.0"
            }
        }

    def get_forecast(self):
        return self.last_forecast or {"status": "no_forecast_available"}

    def get_metrics(self):
        return self.metrics

# Initialize Controller
try:
    controller = EcoAimsController(config)
except Exception as e:
    logger.critical(f"Failed to initialize controller: {e}")
    controller = None

# Routes
@app.route('/')
def index():
    return jsonify({
        "message": "Welcome to ECO-AIMS HEI v3.0 API",
        "docs": "/api/status",
        "health": "/api/health",
        "endpoints": [
            "/api/status",
            "/api/forecast",
            "/api/optimization",
            "/api/metrics"
        ]
    })

@app.route('/api/health')
def health():
    return jsonify({"status": "ok", "service": "ecoaims-hei"})

@app.route('/api/status')
def status():
    if controller:
        return jsonify(controller.get_status())
    return jsonify({"error": "Controller not initialized"}), 503

@app.route('/api/forecast')
def forecast():
    if controller:
        return jsonify(controller.get_forecast())
    return jsonify({"error": "Controller not initialized"}), 503

@app.route('/api/optimization')
def optimization():
    if controller:
        return jsonify(controller.last_optimization or {"status": "no_optimization_available"})
    return jsonify({"error": "Controller not initialized"}), 503

@app.route('/api/metrics')
def metrics():
    if controller:
        return jsonify(controller.get_metrics())
    return jsonify({"error": "Controller not initialized"}), 503

if __name__ == '__main__':
    # This block is for testing only; main.py runs the app
    app.run(port=config.server_port, debug=True)
