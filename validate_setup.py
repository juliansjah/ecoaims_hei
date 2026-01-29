#!/usr/bin/env python3
"""
Static Validation Script for ECO-AIMS HEI Setup
"""
import os
import json
import sys
from pathlib import Path

# Fix Matplotlib writable directory issue
os.environ['MPLCONFIGDIR'] = str(Path(__file__).parent / 'mpl_config')
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'

def check_file(path, description):
    p = Path(path)
    if p.exists():
        print(f"✅ [OK] {description}: {p}")
        return True
    else:
        print(f"❌ [MISSING] {description}: {p}")
        return False

def check_import(module_name):
    try:
        __import__(module_name)
        print(f"✅ [OK] Import {module_name}")
        return True
    except ImportError as e:
        print(f"❌ [FAIL] Import {module_name}: {e}")
        return False

def main():
    print("--- ECO-AIMS HEI Static Validation ---")
    base_dir = Path(__file__).parent.absolute()
    
    # 1. Load Config to find paths
    config_path = base_dir / "config_enterprise.json"
    data_dir = base_dir / "data" # Default fallback
    demand_file = "D_2006_2024.csv"
    supply_file = "S_2006_2024.csv"
    
    if config_path.exists():
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
                paths = config.get("paths", {})
                configured_data_dir = paths.get("energy_data_dir", "data")
                data_dir = base_dir / configured_data_dir
                
                energy = config.get("energy", {})
                demand_file = energy.get("demand_csv", demand_file)
                supply_file = energy.get("supply_csv", supply_file)
                
            print("✅ [OK] Config JSON is valid")
        except json.JSONDecodeError as e:
            print(f"❌ [FAIL] Config JSON is invalid: {e}")
            return
    else:
        print(f"❌ [MISSING] Configuration: {config_path}")
        return

    # 2. Check Critical Files
    files_to_check = [
        (base_dir / "ecoaims_adv.py", "Core Module"),
        (base_dir / "main.py", "Entry Point"),
        (config_path, "Configuration"),
        (base_dir / "requirements.txt", "Requirements"),
        (data_dir / demand_file, "Demand Data"),
        (data_dir / supply_file, "Supply Data"),
        (base_dir / "models/lstm_energy.h5", "LSTM Model"),
        (base_dir / "models/scaler.pkl", "Scaler Object")
    ]
    
    all_files_ok = True
    for fpath, desc in files_to_check:
        if not check_file(fpath, desc):
            all_files_ok = False
            
    # 3. Check Dependencies (Light)
    deps = [
        "flask", "numpy", "pandas", "tensorflow", "structlog", "requests", "pydantic",
        "matplotlib", "scipy", "casadi", "psutil", "do_mpc"
    ]
    all_deps_ok = True
    for dep in deps:
        if not check_import(dep):
            all_deps_ok = False
            
    if all_files_ok and all_deps_ok:
        print("\n🎉 Static Validation Passed! System is ready to run.")
    else:
        print("\n⚠️ Static Validation Failed. Please fix missing files or dependencies.")

if __name__ == "__main__":
    main()
