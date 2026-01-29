
import sys
import os
import importlib.util
from pathlib import Path
import logging

# --- MAGIC IMPORT FIXER ---
PACKAGE_MAPPING = {
    "core": "1. core",
    "utils": "4. utils",
    "hardware_integration": "5. hardware_integration",
    "optimization": "6. optimization",
    "monitoring": "7. monitoring",
    "visualization": "8. visualization"
}

BASE_DIR = Path(__file__).parent.absolute()

def register_package(name, folder_name):
    folder_path = BASE_DIR / folder_name
    if not folder_path.exists():
        if (BASE_DIR / name).exists():
             folder_path = BASE_DIR / name
        else:
             print(f"Warning: Folder {folder_name} (or {name}) not found for package {name}")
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

# Now import the optimizer
try:
    from core.config import EcoAimsConfig
    from optimization.ga_mpc_optimizer import GAMPCOptimizer
except ImportError as e:
    print(f"Import Error: {e}")
    sys.exit(1)

# Setup logging
# logging.basicConfig(level=logging.INFO) # Already configured by logging_setup
logger = logging.getLogger("VerifyFix")

def test_optimizer():
    logger.info("Initializing Config...")
    config = EcoAimsConfig()
    
    logger.info("Initializing GAMPCOptimizer...")
    optimizer = GAMPCOptimizer(config)
    
    if not optimizer.enabled:
        logger.error("Optimizer is disabled! Check do-mpc/casadi installation.")
        return False
        
    logger.info("Optimizer initialized successfully.")
    
    # Create dummy forecast data
    horizon = config.horizon_hours
    weather_forecast = {
        't_outdoor': [25.0 + i*0.1 for i in range(horizon + 5)], # Slightly varying
        'ghi': [0.0 if i < 6 or i > 18 else 500.0 for i in range(horizon + 5)], # Day/Night cycle
        't_dew': [20.0] * (horizon + 5)
    }
    pv_forecast = [g * 0.001 for g in weather_forecast['ghi']] # Simple conversion
    
    logger.info("Running optimize_energy_mix...")
    try:
        result = optimizer.optimize_energy_mix(weather_forecast, pv_forecast)
        logger.info(f"Optimization Result Status: {result.get('status')}")
        
        if result.get('status') == 'optimal':
            logger.info("First 5 Q_cool values: " + str(result['trajectory']['Q_cool'][:5]))
            logger.info("First 5 T_zone values: " + str(result['trajectory']['T_zone'][:5]))
            return True
        else:
            logger.error(f"Optimization failed or not optimal. Message: {result.get('message')}")
            return False
            
    except Exception as e:
        logger.error(f"Exception during optimization: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    if test_optimizer():
        print("VERIFICATION SUCCESS: GA-MPC Optimizer is working correctly.")
        sys.exit(0)
    else:
        print("VERIFICATION FAILED: Issues detected in GA-MPC Optimizer.")
        sys.exit(1)
