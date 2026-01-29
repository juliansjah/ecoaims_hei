"""
Modul keamanan API untuk ECO-AIMS HEI.

Menyediakan kelas APISecurity untuk menghasilkan dan memverifikasi token.
Token dirancang mirip JWT tetapi dengan implementasi sederhana menggunakan HMAC.
"""
import json
import base64
import hmac
import hashlib
from datetime import datetime, timedelta
from typing import Dict, Any

# Impor logger jika struktur logging_setup telah dibuat
# from .logging_setup import get_logger
# logger = get_logger("ECO-AIMS.HEI.APISecurity")

# Jika belum, gunakan logging standar sementara
import logging
logger = logging.getLogger("ECO-AIMS.HEI.APISecurity")


class APISecurity:
    """
    Kelas untuk mengelola keamanan API sederhana menggunakan token HMAC.
    Token memiliki masa berlaku (expiration).
    """

    def __init__(self, secret_key: str):
        """
        Inisialisasi APISecurity.

        Args:
            secret_key (str): Kunci rahasia yang digunakan untuk menandatangani token.
                              Harus dijaga kerahasiaannya.
        """
        self.secret_key = secret_key.encode() if isinstance(secret_key, str) else secret_key

    def generate_token(self, payload: Dict[str, Any], expires_in: int = 3600) -> str:
        """
        Generate token HMAC-based sederhana.

        Args:
            payload (Dict[str, Any]): Data yang ingin disertakan dalam token (selain exp).
            expires_in (int): Lama token berlaku dalam detik (default 3600 detik = 1 jam).

        Returns:
            str: String token yang telah ditandatangani.
        """
        # Header sederhana
        header = {"typ": "JWT", "alg": "HS256"}

        # Tambahkan timestamp kedaluwarsa ke payload
        now = datetime.now().timestamp()
        payload_with_exp = payload.copy()
        payload_with_exp["exp"] = int(now + expires_in)

        # Encode header dan payload ke string base64
        header_encoded = base64.urlsafe_b64encode(json.dumps(header).encode()).decode().rstrip('=')
        payload_encoded = base64.urlsafe_b64encode(json.dumps(payload_with_exp).encode()).decode().rstrip('=')

        # Gabungkan header dan payload
        signing_input = f"{header_encoded}.{payload_encoded}"

        # Hitung signature HMAC-SHA256
        signature = hmac.new(
            self.secret_key,
            signing_input.encode(),
            hashlib.sha256
        ).digest()

        # Encode signature ke base64
        signature_encoded = base64.urlsafe_b64encode(signature).decode().rstrip('=')

        # Gabungkan semua bagian menjadi token
        token = f"{signing_input}.{signature_encoded}"
        logger.debug(f"Generated API token for payload: {payload}")
        return token

    def verify_token(self, token: str) -> bool:
        """
        Verify token signature dan expiration.

        Args:
            token (str): Token yang akan diverifikasi.

        Returns:
            bool: True jika token valid, False jika tidak.
        """
        try:
            parts = token.split('.')
            if len(parts) != 3:
                logger.warning("Invalid token format: incorrect number of parts.")
                return False

            encoded_header, encoded_payload, encoded_signature = parts

            # Rekonstruksi input yang ditandatangani
            signing_input = f"{encoded_header}.{encoded_payload}"

            # Decode signature yang diterima
            try:
                expected_signature_bytes = base64.urlsafe_b64decode(encoded_signature + '==')
            except Exception as e:
                logger.warning(f"Invalid signature encoding: {e}")
                return False

            # Hitung signature yang seharusnya
            calculated_signature = hmac.new(
                self.secret_key,
                signing_input.encode(),
                hashlib.sha256
            ).digest()

            # Bandingkan signature secara aman
            if not hmac.compare_digest(calculated_signature, expected_signature_bytes):
                logger.warning("Token signature verification failed.")
                return False

            # Decode payload untuk cek expiration
            try:
                # Tambahkan padding jika perlu
                missing_padding = len(encoded_payload) % 4
                if missing_padding:
                    encoded_payload += '=' * (4 - missing_padding)
                payload_decoded_bytes = base64.urlsafe_b64decode(encoded_payload)
                payload = json.loads(payload_decoded_bytes.decode())
            except Exception as e:
                logger.warning(f"Invalid payload encoding or JSON: {e}")
                return False

            # Periksa expiration
            exp_timestamp = payload.get('exp', 0)
            if exp_timestamp < datetime.now().timestamp():
                logger.warning("Token has expired.")
                return False

            logger.debug("Token verified successfully.")
            return True

        except Exception as e:
            logger.error(f"Unexpected error during token verification: {e}")
            logger.error(traceback.format_exc())
            return False # Jika ada error tak terduga, anggap tidak valid
