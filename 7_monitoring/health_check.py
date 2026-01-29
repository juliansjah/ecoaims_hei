"""
Modul Health Check untuk ECO-AIMS HEI.

Menyediakan kelas HealthCheck untuk memantau kesehatan layanan internal
dan eksternal (seperti perangkat edge).
"""
import requests
import logging
from datetime import datetime
from typing import Dict, Any, List

# Impor dari modul lain
from utils.logging_setup import get_logger # Ganti path jika struktur utils berbeda
from hardware_integration.edge_connector import EdgeConnector # Ganti path jika struktur berbeda

logger = get_logger("ECO-AIMS.HEI.HealthCheck")

class HealthCheck:
    """
    Kelas untuk memeriksa kesehatan layanan internal dan eksternal.
    """
    def __init__(self, config):
        """
        Inisialisasi HealthCheck.

        Args:
            config: Instance dari kelas EcoAimsConfig.
        """
        self.config = config
        self.edge_connector: EdgeConnector = None # Akan diinisialisasi jika diperlukan
        self.status = {
            'overall': 'unknown',
            'timestamp': datetime.now().isoformat(),
            'services': {},
            'external_connectivity': {}
        }

    def register_edge_connector(self, edge_connector: EdgeConnector):
        """
        Mendaftarkan instance EdgeConnector untuk pemeriksaan kesehatan.
        """
        self.edge_connector = edge_connector

    def check_internal_services(self) -> Dict[str, Any]:
        """
        Memeriksa layanan internal (contoh: Flask server, DB connections).
        Dalam konteks script asli, ini bisa berarti kesiapan komponen-komponen utama.

        Returns:
            Dict[str, Any]: Hasil pemeriksaan layanan internal.
        """
        checks = {}
        # Contoh pemeriksaan internal sederhana
        # Misalnya, apakah model telah dimuat, apakah konfigurasi valid, dll.
        checks['model_loaded'] = getattr(self.config, '_model_loaded', True) # Asumsikan flag ini diset di controller/model_manager
        checks['config_valid'] = self._validate_config()
        checks['forecast_service_ready'] = getattr(self.config, '_forecast_ready', True) # Asumsikan flag ini diset
        checks['optimizer_ready'] = getattr(self.config, '_optimizer_ready', True) # Asumsikan flag ini diset
        checks['last_update'] = datetime.now().isoformat()
        return checks

    def _validate_config(self) -> bool:
        """
        Memvalidasi konfigurasi dasar.

        Returns:
            bool: True jika konfigurasi tampak valid.
        """
        # Tambahkan validasi konfigurasi sesuai kebutuhan
        try:
            assert hasattr(self.config, 'server_port')
            assert hasattr(self.config, 'edge_device_url')
            assert self.config.pv_capacity_kwp > 0
            return True
        except (AssertionError, AttributeError):
            return False

    def check_external_connectivity(self) -> Dict[str, Any]:
        """
        Memeriksa konektivitas ke layanan eksternal (misalnya perangkat edge).

        Returns:
            Dict[str, Any]: Hasil pemeriksaan konektivitas eksternal.
        """
        checks = {}

        if self.edge_connector:
            # Gunakan state dari Circuit Breaker untuk mendapatkan status
            cb_state = self.edge_connector.get_circuit_breaker_state()
            checks['edge_device'] = {
                'url': self.config.edge_device_url,
                'circuit_breaker_state': cb_state['state'],
                'is_operational': cb_state['is_closed'], # Operational jika CLOSED
                'last_failure_time': cb_state['last_failure_time'],
                'failure_count': cb_state['failure_count'],
                'last_check': datetime.now().isoformat()
            }
        else:
            logger.warning("EdgeConnector tidak terdaftar, tidak dapat memeriksa kesehatan perangkat edge.")
            checks['edge_device'] = {
                'url': self.config.edge_device_url,
                'error': 'EdgeConnector not registered',
                'is_operational': False,
                'last_check': datetime.now().isoformat()
            }

        # Contoh: Cek koneksi ke layanan eksternal lain jika ada
        # Misalnya, cek koneksi ke database eksternal, API cuaca, dll.
        # external_api_url = "https://..."
        # try:
        #     resp = requests.get(external_api_url, timeout=5)
        #     checks['external_api'] = {'reachable': resp.status_code == 200}
        # except requests.RequestException as e:
        #     checks['external_api'] = {'reachable': False, 'error': str(e)}

        return checks

    def run_health_check(self) -> Dict[str, Any]:
        """
        Menjalankan semua pemeriksaan kesehatan.

        Returns:
            Dict[str, Any]: Laporan kesehatan keseluruhan.
        """
        logger.debug("Menjalankan pemeriksaan kesehatan sistem...")

        self.status['timestamp'] = datetime.now().isoformat()
        self.status['services'] = self.check_internal_services()
        self.status['external_connectivity'] = self.check_external_connectivity()

        # Tentukan status overall
        overall_status = 'healthy'
        if not all(self.status['services'].values()):
            overall_status = 'degraded' # Jika ada layanan internal yang tidak ready
        if not self.status['external_connectivity'].get('edge_device', {}).get('is_operational', True):
            overall_status = 'degraded' # Jika edge device tidak operational

        self.status['overall'] = overall_status

        logger.info(f"Pemeriksaan kesehatan selesai. Status: {overall_status}")
        return self.status

    def get_status_summary(self) -> Dict[str, Any]:
        """
        Mendapatkan ringkasan status terbaru.

        Returns:
            Dict[str, Any]: Ringkasan status.
        """
        return {
            'overall': self.status['overall'],
            'timestamp': self.status['timestamp'],
            'summary': {
                'internal_services_ok': all(self.status['services'].values()),
                'external_connectivity_ok': self.status['external_connectivity'].get('edge_device', {}).get('is_operational', False)
            }
        }
