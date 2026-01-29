"""
Inisialisasi paket utils untuk ECO-AIMS HEI.

Submodul ini menyediakan fungsi-fungsi utilitas umum seperti logging,
keamanan API, circuit breaker, dan validasi.
"""
# Ekspor fungsi atau kelas utama dari submodulnya agar bisa diakses langsung
# Misalnya, kode lain bisa melakukan:
# from utils import get_logger, APISecurity, CircuitBreaker, calculate_dew_point
from .logging_setup import get_logger
from .api_security import APISecurity
from .circuit_breaker import CircuitBreaker
from .safety_monitor import SafetyMonitor
# Expose static method directly for convenience
calculate_dew_point = SafetyMonitor.calculate_dew_point
from .validation import compute_error_metrics # atau fungsi spesifik lainnya

# Anda bisa menambahkan ekspor lainnya di sini sesuai kebutuhan
# from . import other_utility_module_if_needed

# Versi submodul (opsional)
__version__ = "3.0.0"