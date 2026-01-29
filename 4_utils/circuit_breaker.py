"""
Modul Circuit Breaker untuk ECO-AIMS HEI.

Menyediakan kelas CircuitBreaker untuk meningkatkan resiliensi
terhadap kegagalan layanan eksternal (misalnya, koneksi ke edge device).
"""
import time
import threading
from enum import Enum
from typing import Callable, Any, Optional

# Impor logger jika struktur logging_setup telah dibuat
# from .logging_setup import get_logger
# logger = get_logger("ECO-AIMS.HEI.CircuitBreaker")

# Jika belum, gunakan logging standar sementara
import logging
logger = logging.getLogger("ECO-AIMS.HEI.CircuitBreaker")


class State(Enum):
    """Enum untuk state Circuit Breaker."""
    CLOSED = "closed"      # Normal operation, requests pass through
    OPEN = "open"          # Tripped, requests fail fast
    HALF_OPEN = "half_open" # Testing if failure condition is resolved


class CircuitBreakerException(Exception):
    """Custom exception untuk Circuit Breaker."""
    pass


class CircuitBreaker:
    """
    Implementasi Circuit Breaker.
    """

    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 60, expected_exception: type = Exception):
        """
        Inisialisasi Circuit Breaker.

        Args:
            failure_threshold (int): Jumlah kegagalan sebelum tripping (default 5).
            recovery_timeout (int): Waktu dalam detik sebelum mencoba reset ke HALF_OPEN (default 60).
            expected_exception (type): Tipe exception yang dianggap sebagai kegagalan.
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception

        self.state = State.CLOSED
        self.failure_count = 0
        self.last_failure_time = None
        self._lock = threading.Lock()

    def call(self, func: Callable, *args, **kwargs) -> Any:
        """
        Memanggil fungsi dengan melalui circuit breaker.

        Args:
            func (Callable): Fungsi yang akan dipanggil.
            *args: Argumen posisional untuk fungsi.
            **kwargs: Argumen kata kunci untuk fungsi.

        Returns:
            Any: Hasil dari pemanggilan fungsi.

        Raises:
            CircuitBreakerException: Jika circuit breaker dalam state OPEN.
            Original exception: Jika fungsi yang dipanggil gagal.
        """
        with self._lock:
            if self.state == State.OPEN:
                if self._should_attempt_reset():
                    logger.info("Circuit breaker attempting reset (HALF_OPEN).")
                    self.state = State.HALF_OPEN
                else:
                    logger.warning(f"Circuit breaker OPEN. Call to {func.__name__} failed fast.")
                    raise CircuitBreakerException(f"Circuit breaker is OPEN. Call to {func.__name__} blocked.")

        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except self.expected_exception as ex:
            self._on_failure()
            raise ex # Re-raise exception asal

    def _should_attempt_reset(self) -> bool:
        """Memeriksa apakah sudah waktunya mencoba reset."""
        if self.last_failure_time is None:
            return False
        return (time.time() - self.last_failure_time) >= self.recovery_timeout

    def _on_success(self):
        """Menangani keberhasilan panggilan fungsi."""
        with self._lock:
            if self.state == State.HALF_OPEN:
                logger.info("Circuit breaker reset successful. Moving to CLOSED.")
            self.state = State.CLOSED
            self.failure_count = 0

    def _on_failure(self):
        """Menangani kegagalan panggilan fungsi."""
        with self._lock:
            self.failure_count += 1
            self.last_failure_time = time.time()

            if self.state == State.HALF_OPEN:
                # Jika gagal saat HALF_OPEN, kembali ke OPEN
                logger.warning("Circuit breaker test failed. Moving back to OPEN.")
                self.state = State.OPEN
            elif self.state == State.CLOSED and self.failure_count >= self.failure_threshold:
                # Jika gagal saat CLOSED dan threshold tercapai, trip ke OPEN
                logger.warning(f"Circuit breaker tripped to OPEN after {self.failure_count} failures.")
                self.state = State.OPEN

    def get_state_info(self) -> dict:
        """
        Mendapatkan informasi status circuit breaker.

        Returns:
            dict: Informasi state, failure count, dll.
        """
        with self._lock:
            return {
                "state": self.state.value,
                "failure_count": self.failure_count,
                "last_failure_time": self.last_failure_time,
                "is_closed": self.state == State.CLOSED,
                "is_open": self.state == State.OPEN,
                "is_half_open": self.state == State.HALF_OPEN,
                "failure_threshold": self.failure_threshold,
                "recovery_timeout": self.recovery_timeout
            }
