"""
Inisialisasi paket hardware_integration untuk ECO-AIMS HEI.

Submodul ini menyediakan komponen-komponen untuk berinteraksi
dengan perangkat keras/edge, seperti Raspberry Pi.
"""
# Ekspor kelas utama dari submodulnya agar bisa diakses langsung
# Misalnya, kode lain bisa melakukan:
# from hardware_integration import EdgeConnector, HardwareController
from .edge_connector import EdgeConnector # Asumsikan nama kelasnya adalah EdgeConnector
# from .controller import HardwareController # Jika ada kelas controller

# Anda bisa menambahkan ekspor lainnya di sini sesuai kebutuhan
# from . import other_submodule_if_needed

# Versi submodul (opsional)
__version__ = "3.0.0"