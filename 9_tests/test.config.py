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