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

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("VerifyServices")

try:
    from core.config import EcoAimsConfig
    from core.services import OptimizerService
except ImportError as e:
    logger.error(f"Import Error: {e}")
    sys.exit(1)

def test_services():
    logger.info("Initializing Config...")
    config = EcoAimsConfig()
    
    logger.info("Initializing OptimizerService...")
    service = OptimizerService(config)
    
    logger.info("Checking 'enabled' property...")
    try:
        is_enabled = service.enabled
        logger.info(f"OptimizerService.enabled: {is_enabled}")
    except AttributeError:
        logger.error("OptimizerService has no attribute 'enabled'!")
        return False
        
    return True

if __name__ == "__main__":
    if test_services():
        logger.info("VERIFICATION SUCCESS: OptimizerService is fixed.")
        sys.exit(0)
    else:
        logger.error("VERIFICATION FAILED")
        sys.exit(1)
