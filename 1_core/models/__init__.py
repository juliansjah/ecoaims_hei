"""
Inisialisasi paket core.models untuk ECO-AIMS HEI.

Submodul ini menyediakan komponen-komponen terkait model AI/Statistik,
seperti preprocessor, forecaster LSTM, dan manajemen model.
"""
# Ekspor kelas utama dari submodulnya agar bisa diakses langsung dari core.models
# Misalnya, kode lain bisa melakukan:
# from core.models import MultivariateLSTMForecaster, ModelManager, DataPreprocessor
from .lstm_forecaster import MultivariateLSTMForecaster
from .management import ModelManager
from .preprocess import DataPreprocessor
from .data_loader import load_historical_energy_data

# Versi submodul (opsional)
__version__ = "3.0.0"
