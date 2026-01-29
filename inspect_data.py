
import sys
import importlib.util
from pathlib import Path
import pandas as pd
import numpy as np

# --- MAGIC IMPORT FIXER ---
BASE_DIR = Path(__file__).resolve().parent

PACKAGE_MAPPING = {
    "core": "1_core",
    "utils": "4_utils",
    "hardware_integration": "5_hardware_integration",
    "optimization": "6_optimization",
    "monitoring": "7_monitoring",
    "visualization": "8_visualization"
}

def register_package(name, folder_name):
    # Try finding the folder (handle both with and without numbering if needed, 
    # but here we assume the structure matches user environment)
    # The user env seems to use "1_core" not "1. core" based on file list, 
    # but let's check the LS output from before.
    # LS output: "1_core", "4_utils".
    
    folder_path = BASE_DIR / folder_name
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

from core.config import EcoAimsConfig
from core.models.data_loader import load_historical_energy_data

def check_data_quality():
    config = EcoAimsConfig()
    print("Loading data...")
    df = load_historical_energy_data(config, days=None)
    
    if df.empty:
        print("DF is empty!")
        return

    print("\n--- Temperature Statistics ---")
    print(df['t_outdoor'].describe())
    
    min_temp = df['t_outdoor'].min()
    print(f"\nMinimum Temperature: {min_temp}")
    
    if min_temp < -100:
        print("⚠️ Potential missing value placeholder detected (e.g., -999)")
        bad_values = df[df['t_outdoor'] < -50]
        print(f"Count of values < -50: {len(bad_values)}")
        print("Sample bad values:")
        print(bad_values['t_outdoor'].head())
    else:
        print("✅ Temperature values look reasonable (no large negatives).")

if __name__ == "__main__":
    check_data_quality()
