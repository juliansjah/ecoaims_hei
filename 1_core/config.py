"""
Modul konfigurasi inti untuk ECO-AIMS HEI.

Kelas EcoAimsConfig bertugas membaca dan menyimpan semua konfigurasi sistem
dari file JSON (jika ada) dan menggabungkannya dengan nilai default serta
variabel lingkungan.
"""
import json
import os
from pathlib import Path


class EcoAimsConfig:
    """
    Kelas untuk mengelola konfigurasi sistem ECO-AIMS HEI.
    """

    def __init__(self, config_file_path: str = "config_enterprise.json"):
        """
        Inisialisasi konfigurasi.

        Args:
            config_file_path (str): Nama atau path relatif ke file konfigurasi JSON.
                                     Akan dicari relatif terhadap base_dir.
        """
        self.base_dir = self._get_base_dir()
        self.config_file_path = self.base_dir / config_file_path
        self.user_config = self._load_user_config()

        # Server
        self.server_host = os.getenv('ECOAIMS_SERVER_HOST', self.user_config.get('server', {}).get('host', '0.0.0.0'))
        self.server_port = int(os.getenv('ECOAIMS_SERVER_PORT', self.user_config.get('server', {}).get('port', 5000)))

        # Autentikasi API
        self.api_user_env = os.getenv('ECOAIMS_API_USER')
        self.api_pass_env = os.getenv('ECOAIMS_API_PASS')
        # Gunakan env var jika diset, jika tidak ambil dari file konfigurasi atau default
        self.api_user = self.api_user_env or self.user_config.get('api', {}).get('user', 'admin')
        self.api_pass = self.api_pass_env or self.user_config.get('api', {}).get('pass', 'admin123')

        # Autentikasi Edge Device
        edge_cfg = self.user_config.get('edge', {})
        self.edge_device_url = edge_cfg.get('edge_device_url', 'http://192.168.1.100:5001')
        self.edge_auth_user = os.getenv('ECOAIMS_EDGE_USER', edge_cfg.get('user', self.api_user)) # Fallback ke api_user
        self.edge_auth_pass = os.getenv('ECOAIMS_EDGE_PASS', edge_cfg.get('pass', self.api_pass)) # Fallback ke api_pass

        # Path Data
        self.energy_data_dir = self.base_dir / self.user_config.get('paths', {}).get('energy_data_dir', 'data')
        # Nama file dari konfigurasi atau default
        en_cfg = self.user_config.get('energy', {})
        self.demand_file = en_cfg.get('demand_csv', 'D_2006_2024.csv')
        self.supply_file = en_cfg.get('supply_csv', 'S_2006_2024.csv')

        # Parameter Energi
        self.pv_capacity_kwp = float(en_cfg.get('pv_capacity_kwp', 10.0))
        self.grid_tariff = float(en_cfg.get('grid_tariff', 1467.0))
        self.battery_capacity_kwh = float(en_cfg.get('battery_capacity_kwh', 13.5))
        self.battery_max_power_kw = float(en_cfg.get('battery_max_power_kw', 5.0))

        # Parameter Wind Turbine (Added for robustness)
        wind_cfg = self.user_config.get('wind_turbine', {})
        self.wind_enabled = bool(wind_cfg.get('enabled', False))
        self.wind_capacity_kw = float(wind_cfg.get('capacity_kw', 0.0))
        self.wind_rated_speed_ms = float(wind_cfg.get('rated_speed_ms', 0.0))

        # Parameter Sistem Termal
        therm_cfg = self.user_config.get('thermal', {})
        self.t_min = float(therm_cfg.get('target_temp_min', 23.0))
        self.t_max = float(therm_cfg.get('target_temp_max', 26.0))
        self.t_safe_min = float(therm_cfg.get('safe_temp_min', 18.0))
        self.t_safe_max = float(therm_cfg.get('safe_temp_max', 32.0))
        self.dew_margin = float(therm_cfg.get('dew_margin', 2.0))
        # Konstanta fisika
        phys_cfg = self.user_config.get('physics', {})
        self.R = float(phys_cfg.get('R', 0.005))
        self.C = float(phys_cfg.get('C', 6e6))
        self.UA = float(phys_cfg.get('UA', 2500))

        # Parameter Optimasi
        opt_cfg = self.user_config.get('optimization', {})
        self.horizon_hours = int(opt_cfg.get('horizon_hours', 24))
        self.optimization_interval_minutes = int(opt_cfg.get('interval_minutes', 60))

        # RL
        rl_cfg = self.user_config.get('rl', {})
        self.enable_rl = bool(rl_cfg.get('enabled', False))

        # Path Ekspor Profil (untuk validasi, ringkasan, dll)
        self.profil_export_dir = self.base_dir / self.user_config.get('paths', {}).get('profil_export_dir', 'exports_profil')

    def _get_base_dir(self) -> Path:
        """
        Menentukan direktori dasar aplikasi.

        Prioritas:
        1. Variabel lingkungan ECOAIMS_BASE_DIR
        2. Direktori tempat script ini berada
        3. Current working directory
        """
        if 'ECOAIMS_BASE_DIR' in os.environ:
            return Path(os.environ['ECOAIMS_BASE_DIR'])
        # Asumsikan file ini ada di eco_aims_hei/core/config.py
        script_dir = Path(__file__).parent.parent.absolute()
        if (script_dir / 'config_enterprise.json').exists():
            return script_dir
        return Path.cwd()

    def _load_user_config(self) -> dict:
        """
        Memuat konfigurasi dari file JSON.

        Returns:
            dict: Konfigurasi dari file atau dictionary kosong jika file tidak ditemukan.
        """
        if self.config_file_path.exists():
            try:
                with open(self.config_file_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, FileNotFoundError) as e:
                print(f"Warning: Could not load config file {self.config_file_path}: {e}. Using defaults where possible.")
                return {}
        else:
            print(f"Info: Config file {self.config_file_path} not found. Using defaults where possible.")
            return {}

    def get_all_as_dict(self) -> dict:
        """
        Mengembalikan semua parameter konfigurasi sebagai dictionary.

        Returns:
            dict: Semua atribut publik dari instance ini.
        """
        return {k: v for k, v in self.__dict__.items() if not k.startswith('_')}

    def __repr__(self):
        return f"EcoAimsConfig(base_dir='{self.base_dir}', server='{self.server_host}:{self.server_port}')"