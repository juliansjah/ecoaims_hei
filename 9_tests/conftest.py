import sys
import os
import importlib.util
from pathlib import Path

# --- MAGIC IMPORT FIXER ---
# Maps standard package names to the existing numbered directories
PACKAGE_MAPPING = {
    "core": "1. core",
    "utils": "4. utils",
    "hardware_integration": "5. hardware_integration",
    "optimization": "6. optimization",
    "monitoring": "7. monitoring",
    "visualization": "8. visualization"
}

BASE_DIR = Path(__file__).parent.parent.absolute()

def register_package(name, folder_name):
    folder_path = BASE_DIR / folder_name
    if not folder_path.exists():
        # Fallback if directories were renamed
        if (BASE_DIR / name).exists():
             folder_path = BASE_DIR / name
        else:
             # print(f"Warning: Folder {folder_name} (or {name}) not found for package {name}")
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

# Register all packages
for pkg_name, folder in PACKAGE_MAPPING.items():
    register_package(pkg_name, folder)
# --- END MAGIC IMPORT FIXER ---

import pytest
from core.config import EcoAimsConfig
import os
import tempfile
import json

def test_load_from_json(sample_config):
    """Test bahwa konfigurasi dapat dimuat dari file JSON."""
    config = sample_config
    assert config.server_port == 5001 # Gunakan nilai dari fixture
    assert config.pv_capacity_kwp == 1.0

def test_override_with_env_vars():
    """Test bahwa variabel lingkungan menggantikan nilai dari JSON."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump({"server": {"port": 5000}}, f)

    os.environ['ECOAIMS_SERVER_PORT'] = '9999'
    config = EcoAimsConfig(config_file_path=f.name)
    
    assert config.server_port == 9999
    
    # Cleanup
    os.unlink(f.name)
    del os.environ['ECOAIMS_SERVER_PORT']

def test_default_values():
    """Test bahwa nilai default digunakan jika tidak ditemukan."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump({}, f) # File kosong

    config = EcoAimsConfig(config_file_path=f.name)
    # Asumsikan nilai default ada di kelas EcoAimsConfig
    assert config.server_port == 5000 # Default dari kelas
    assert config.api_user == 'admin' # Default dari kelas
    
    # Cleanup
    os.unlink(f.name)