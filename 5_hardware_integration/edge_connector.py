"""
Modul konektor perangkat edge untuk ECO-AIMS HEI.

Menyediakan kelas EdgeConnector untuk mengambil data dari perangkat edge (misalnya RPi5)
dengan mekanisme Circuit Breaker untuk meningkatkan resiliensi.
"""
import requests
import pandas as pd
from datetime import datetime
import time
import base64

# Impor dari modul lain
from utils.circuit_breaker import CircuitBreaker, CircuitBreakerException
from utils.api_security import APISecurity # Asumsikan kelas ini menyediakan generate_token
from utils.logging_setup import get_logger # Ganti path jika struktur utils berbeda

logger = get_logger("ECO-AIMS.HEI.EdgeConnector")

class EdgeConnector:
    """
    Kelas untuk berkomunikasi dengan perangkat edge (RPi5).
    Menggunakan Circuit Breaker untuk mengatasi kegagalan jaringan atau layanan.
    """
    def __init__(self, edge_url: str, auth_user: str, auth_pass: str, config=None):
        """
        Inisialisasi EdgeConnector.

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

        # Setup Circuit Breaker untuk endpoint get_data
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
        # Gunakan Basic Auth sebagai contoh
        credentials = f"{auth_user}:{auth_pass}"
        self.basic_auth_header = {
            "Authorization": f"Basic {base64.b64encode(credentials.encode()).decode()}"
        }
        # Atau setup API Security token jika digunakan
        # self.api_security = APISecurity(secret_key="...") # Gantilah dengan secret key yang aman
        # self.token = None
        # self.token_expiry = 0

    def _refresh_token(self):
        """
        (Opsional) Refresh token jika menggunakan API Security berbasis token.
        """
        # if time.time() > self.token_expiry - 60: # Refresh 60 detik sebelum kadaluarsa
        #     payload = {"user": self.auth_user, "exp": int(time.time()) + 3600}
        #     self.token = self.api_security.generate_token(payload)
        #     self.token_expiry = payload['exp']
        pass # Implementasi token belum digunakan di sini

    def _fetch_data_from_edge(self) -> dict:
        """
        Fungsi internal untuk mengambil data mentah dari perangkat edge.
        Dipanggil oleh method yang dilindungi circuit breaker.

        Returns:
            dict: Data JSON dari endpoint perangkat edge.
        """
        endpoint = f"{self.edge_url}/get_data"
        logger.debug(f"Mengambil data dari endpoint: {endpoint}")

        # Siapkan headers
        headers = self.basic_auth_header.copy() # Salin header agar tidak termodifikasi
        # Jika menggunakan token
        # self._refresh_token()
        # headers.update({"Authorization": f"Bearer {self.token}"})

        response = requests.get(endpoint, headers=headers, timeout=10)
        response.raise_for_status() # Akan raise HTTPError untuk kode status 4xx/5xx
        data = response.json()
        logger.debug(f"Data diterima dari edge: {data}")
        return data

    def fetch_data(self) -> pd.DataFrame:
        """
        Mengambil data dari perangkat edge, membungkus fungsi internal dengan Circuit Breaker.

        Returns:
            pd.DataFrame: DataFrame dengan kolom ['datetime', 'temperature', 'humidity', 'co2'].
                         Akan mengembalikan DataFrame kosong jika gagal.
        """
        try:
            # Panggil fungsi yang dilindungi oleh Circuit Breaker
            raw_data = self.circuit_breaker.call(self._fetch_data_from_edge)

            # Proses data menjadi DataFrame
            # Contoh struktur data dari edge (sesuaikan dengan API perangkat edge Anda):
            # raw_data = {
            #   "datetime": "2023-10-27T10:30:00",
            #   "temperature": 25.5,
            #   "humidity": 60.0,
            #   "co2": 450
            # }
            # Atau bisa berupa array jika banyak data
            # raw_data = [{"datetime": ..., "temp": ...}, ...]

            # Asumsikan raw_data adalah dictionary tunggal
            if isinstance(raw_data, dict):
                df = pd.DataFrame([raw_data])
            elif isinstance(raw_data, list):
                df = pd.DataFrame(raw_data)
            else:
                logger.error(f"Format data dari edge tidak dikenal: {type(raw_data)}")
                return pd.DataFrame(columns=['datetime', 'temperature', 'humidity', 'co2'])

            # Konversi kolom datetime
            if 'datetime' in df.columns:
                df['datetime'] = pd.to_datetime(df['datetime'], utc=True)

            # Pastikan kolom yang dibutuhkan ada
            required_columns = ['datetime', 'temperature', 'humidity', 'co2']
            for col in required_columns:
                if col not in df.columns:
                    logger.warning(f"Kolom '{col}' tidak ditemukan di data edge. Mengisi dengan NaN.")
                    df[col] = pd.NA

            df = df[required_columns] # Urutkan kolom
            logger.info(f"Berhasil mengambil {len(df)} baris data dari edge.")
            return df

        except CircuitBreakerException:
            logger.error("Circuit Breaker OPEN: Tidak dapat menghubungi perangkat edge.")
            # Kembalikan DataFrame kosong atau nilai default sesuai kebijakan
            return pd.DataFrame(columns=['datetime', 'temperature', 'humidity', 'co2'])
        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP error saat menghubungi perangkat edge: {e}")
            return pd.DataFrame(columns=['datetime', 'temperature', 'humidity', 'co2'])
        except requests.exceptions.Timeout:
            logger.error("Timeout saat menghubungi perangkat edge.")
            return pd.DataFrame(columns=['datetime', 'temperature', 'humidity', 'co2'])
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Connection error saat menghubungi perangkat edge: {e}")
            return pd.DataFrame(columns=['datetime', 'temperature', 'humidity', 'co2'])
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error umum saat menghubungi perangkat edge: {e}")
            return pd.DataFrame(columns=['datetime', 'temperature', 'humidity', 'co2'])
        except Exception as e:
            logger.error(f"Error tak terduga saat mengambil data dari edge: {e}")
            logger.error(traceback.format_exc())
            return pd.DataFrame(columns=['datetime', 'temperature', 'humidity', 'co2'])

    def get_circuit_breaker_state(self) -> dict:
        """
        Mendapatkan informasi status circuit breaker.

        Returns:
            dict: Informasi state circuit breaker.
        """
        return self.circuit_breaker.get_state_info()
