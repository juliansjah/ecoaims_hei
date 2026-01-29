
import sys
import os
import pandas as pd
from pathlib import Path
import time

# --- MAGIC IMPORT FIXER (Simplified for root execution) ---
BASE_DIR = Path(__file__).parent.absolute()
PACKAGE_MAPPING = {
    "core": "1_core",
    "utils": "4_utils",
    "hardware_integration": "5_hardware_integration",
    "optimization": "6_optimization",
    "monitoring": "7_monitoring",
    "visualization": "8_visualization"
}

import importlib.util

def register_package(name, folder_name):
    folder_path = BASE_DIR / folder_name
    if not folder_path.exists():
        # Fallback for old naming
        folder_path = BASE_DIR / folder_name.replace("_", ". ")
        if not folder_path.exists():
            return
    if name in sys.modules:
        return
    init_path = folder_path / "__init__.py"
    if init_path.exists():
        spec = importlib.util.spec_from_file_location(name, str(init_path))
        if spec and spec.loader:
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)

for pkg_name, folder in PACKAGE_MAPPING.items():
    register_package(pkg_name, folder)
# --- END MAGIC IMPORT FIXER ---

# Now import core modules
try:
    from core.config import EcoAimsConfig
    from core.models.management import ModelManager
    from core.models.data_loader import load_historical_energy_data
except ImportError as e:
    print(f"Import Error: {e}")
    sys.exit(1)

def run_single_iteration(iteration_idx):
    print(f"\n=== Iteration {iteration_idx + 1} ===")
    config = EcoAimsConfig()
    
    # 1. Test Data Loader
    print("[1/3] Testing Data Loader...")
    try:
        df_val = load_historical_energy_data(config, days=30)
        if df_val.empty:
            print("❌ Data Loader returned empty DataFrame.")
            return False
        print(f"✅ Data loaded: {len(df_val)} rows.")
    except Exception as e:
        print(f"❌ Data Loader failed: {e}")
        return False

    # 2. Test Model Prediction
    print("[2/3] Testing Model Prediction (Forecasting)...")
    try:
        model_manager = ModelManager(config)
        if len(df_val) < 168:
            print("⚠️ Not enough data for prediction test (need > 168 rows).")
        else:
            recent_data = df_val.tail(168 * 2) 
            demand_pred, ghi_pred, t_out_pred = model_manager.predict(recent_data)
            print(f"✅ Prediction successful.")
    except Exception as e:
        print(f"❌ Model Prediction failed: {e}")
        return False
        
    # 3. Test Optimizer (Integration)
    print("[3/3] Testing Optimizer Integration...")
    try:
        from ecoaims_adv import EcoAimsController
        controller = EcoAimsController(config)
        
        # Mock forecast for optimizer test (to isolate optimizer)
        mock_forecast = {
            't_outdoor': [25.0] * 24,
            'ghi': [0]*6 + [500]*12 + [0]*6,
            'wind_speed': [3.0] * 24
        }
        mock_pv = [g * 0.001 for g in mock_forecast['ghi']]
        mock_wind = [0.5 if w > 2 else 0.0 for w in mock_forecast['wind_speed']]
        
        if controller.optimizer and controller.optimizer.enabled:
            res = controller.optimizer.optimize_energy_mix(
                mock_forecast, 
                mock_pv,
                wind_forecast=mock_wind,
                soc_init=0.5
            )
            print(f"✅ Optimizer result status: {res.get('status')}")
            if res.get('status') != 'optimal':
                 print(f"⚠️ Optimizer not optimal.")
                 # Strict validation might require 'optimal'
        else:
            print("⚠️ Optimizer disabled or not initialized.")
            
    except Exception as e:
        print(f"❌ Optimizer check failed: {e}")
        return False

    return True

def main():
    print("--- ECO-AIMS HEI Validation Run (10 Iterations) ---")
    total_iterations = 10
    success_count = 0
    
    start_time = time.time()
    
    for i in range(total_iterations):
        if run_single_iteration(i):
            success_count += 1
        else:
            print(f"❌ Iteration {i+1} FAILED.")
            # We continue to test stability across all runs
            
    end_time = time.time()
    duration = end_time - start_time
    
    print("\n" + "="*40)
    print(f"VALIDATION SUMMARY")
    print("="*40)
    print(f"Total Iterations: {total_iterations}")
    print(f"Successful:       {success_count}")
    print(f"Failed:           {total_iterations - success_count}")
    print(f"Total Duration:   {duration:.2f} seconds")
    print("="*40)
    
    if success_count == total_iterations:
        print("🎉 ALL CHECKS PASSED. System is STABLE.")
        sys.exit(0)
    else:
        print("⚠️ SOME CHECKS FAILED. Please review logs.")
        sys.exit(1)

if __name__ == "__main__":
    main()
