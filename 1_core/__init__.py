"""
Inisialisasi paket core untuk ECO-AIMS HEI.

Modul ini menyediakan titik masuk untuk komponen inti seperti konfigurasi,
layanan prediksi, dan layanan optimasi.
"""
# Contoh ekspor kelas utama jika diperlukan di tempat lain
# Misalnya, EcoAimsConfig sering diakses dari luar core.
# Dengan baris di bawah, kode lain bisa langsung melakukan:
# from core import EcoAimsConfig
from .config import EcoAimsConfig

# Demikian pula untuk layanan utama jika perlu diakses tingkat atas
# from .services import EnergyForecaster, OptimizerService

# Anda bisa menambahkan ekspor lainnya di sini sesuai kebutuhan
# from .services import ValidationService
# from .models.management import ModelManager

# Atau ekspor submodule jika digunakan secara luas
# from . import models
# from . import utils

# Versi modul (opsional)
__version__ = "3.0.0"