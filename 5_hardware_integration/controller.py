"""
Modul kontrol perangkat keras untuk ECO-AIMS HEI.

Menyediakan abstraksi untuk mengirim perintah kontrol ke perangkat edge (misalnya RPi5),
seperti mengatur setpoint HVAC.
"""
import requests
import time
import base64
from typing import Dict, Any, Optional

# Impor dari modul lain
from utils.circuit_breaker import CircuitBreaker, CircuitBreakerException
from utils.logging_setup import get_logger # Ganti path jika struktur utils berbeda

logger = get_logger("ECO-AIMS.HEI.HardwareController")

class HardwareController:
    """
    Kelas untuk mengontrol perangkat keras melalui perangkat edge.
    """
    def __init__(self, edge_url: str, auth_user: str, auth_pass: str, config=None):
        """
        Inisialisasi HardwareController.

        Args:
            edge_url (str): URL dasar perangkat edge (misalnya, http://192.168.1.100:5001).
            auth_user (str): Username untuk autentikasi ke perangkat edge.
            auth_pass (str): Password untuk autentikasi ke perangkat edge.
            config: Instance EcoAimsConfig (opsional, untuk parameter tambahan).
        """
        self.edge_url = edge_url.rstrip('/') # Hilangkan trailing slash
        self.auth_user = auth_user
        self.auth_pass = auth_pass
        self.config = config

        # Setup Circuit Breaker untuk endpoint kontrol
        # Misalnya, trip jika 3 kegagalan dalam 60 detik
        cb_config = getattr(config, 'circuit_breaker', {}) if config else {}
        failure_threshold = cb_config.get('failure_threshold', 3)
        recovery_timeout = cb_config.get('recovery_timeout', 60)
        self.circuit_breaker = CircuitBreaker(
            failure_threshold=failure_threshold,
            recovery_timeout=recovery_timeout,
            expected_exception=requests.exceptions.RequestException # Tangani exception dari requests
        )

        # Setup autentikasi
        credentials = f"{auth_user}:{auth_pass}"
        self.basic_auth_header = {
            "Authorization": f"Basic {base64.b64encode(credentials.encode()).decode()}"
        }

    def _send_command_to_edge(self, command_endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Fungsi internal untuk mengirim perintah ke perangkat edge.
        Dipanggil oleh method yang dilindungi circuit breaker.

        Args:
            command_endpoint (str): Endpoint API untuk perintah kontrol (misalnya, '/set_hvac').
            payload (Dict[str, Any]): Payload JSON perintah.

        Returns:
            Dict[str, Any]: Respons JSON dari perangkat edge.
        """
        endpoint = f"{self.edge_url}{command_endpoint}"
        logger.debug(f"Mengirim perintah ke endpoint: {endpoint}, payload: {payload}")

        response = requests.post(
            endpoint,
            json=payload,
            headers=self.basic_auth_header,
            timeout=10
        )
        response.raise_for_status() # Akan raise HTTPError untuk kode status 4xx/5xx
        result = response.json()
        logger.debug(f"Respons dari edge: {result}")
        return result

    def set_hvac_setpoint(self, zone_id: str, temperature: float, fan_speed: Optional[str] = None) -> bool:
        """
        Mengirim perintah untuk mengatur setpoint HVAC untuk zona tertentu.

        Args:
            zone_id (str): ID zona (misalnya, 'zone_1', 'office_area_A').
            temperature (float): Suhu setpoint dalam derajat Celsius.
            fan_speed (Optional[str]): Kecepatan kipas ('low', 'medium', 'high', 'auto'). Opsional.

        Returns:
            bool: True jika perintah berhasil dikirim dan diterima oleh edge, False jika tidak.
        """
        command_endpoint = "/set_hvac"
        payload = {
            "zone_id": zone_id,
            "setpoint_temperature": round(temperature, 2) # Bulatkan ke 2 desimal
        }
        if fan_speed:
            payload["fan_speed"] = fan_speed

        try:
            # Panggil fungsi yang dilindungi oleh Circuit Breaker
            response_data = self.circuit_breaker.call(self._send_command_to_edge, command_endpoint, payload)

            # Asumsikan respons dari edge memiliki field 'status' atau 'success'
            success_indicator = response_data.get('success', response_data.get('status') == 'ok')
            if success_indicator:
                logger.info(f"Setpoint HVAC untuk zona '{zone_id}' diatur ke {temperature}°C (Fan: {fan_speed or 'N/A'}).")
                return True
            else:
                logger.warning(f"Perangkat edge menolak perintah setpoint untuk zona '{zone_id}'. Respons: {response_data}")
                return False

        except CircuitBreakerException:
            logger.error("Circuit Breaker OPEN: Tidak dapat mengirim perintah ke perangkat edge.")
            return False
        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP error saat mengirim perintah ke perangkat edge: {e}")
            logger.error(f"Payload: {payload}")
            return False
        except requests.exceptions.Timeout:
            logger.error("Timeout saat mengirim perintah ke perangkat edge.")
            logger.error(f"Payload: {payload}")
            return False
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Connection error saat mengirim perintah ke perangkat edge: {e}")
            logger.error(f"Payload: {payload}")
            return False
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error umum saat mengirim perintah ke perangkat edge: {e}")
            logger.error(f"Payload: {payload}")
            return False
        except Exception as e:
            logger.error(f"Error tak terduga saat mengirim perintah ke perangkat edge: {e}")
            logger.error(traceback.format_exc())
            logger.error(f"Payload: {payload}")
            return False

    # Fungsi kontrol lainnya bisa ditambahkan di sini
    # def turn_on_device(self, device_id: str) -> bool: ...
    # def turn_off_device(self, device_id: str) -> bool: ...
    # def adjust_lighting(self, zone_id: str, brightness: int) -> bool: ...

    def get_circuit_breaker_state(self) -> dict:
        """
        Mendapatkan informasi status circuit breaker.

        Returns:
            dict: Informasi state circuit breaker.
        """
        return self.circuit_breaker.get_state_info()
