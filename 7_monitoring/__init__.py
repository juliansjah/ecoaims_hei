"""
Inisialisasi paket monitoring untuk ECO-AIMS HEI.

Submodul ini menyediakan komponen-komponen untuk pemantauan kesehatan sistem,
validasi model, dan pengelolaan alert.
"""
# Ekspor kelas utama dari submodulnya agar bisa diakses langsung
# Misalnya, kode lain bisa melakukan:
# from monitoring import HealthCheck, AlertManager, ValidationService
from .health_check import HealthCheck # Asumsikan nama kelasnya adalah HealthCheck
from .alert_manager import AlertManager # Asumsikan nama kelasnya adalah AlertManager
# from .validation import ValidationService # Jika ada file validation.py di monitoring

# Anda bisa menambahkan ekspor lainnya di sini sesuai kebutuhan
# from . import other_submodule_if_needed

# Versi submodul (opsional)
__version__ = "3.0.0"