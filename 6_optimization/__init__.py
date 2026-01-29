"""
Inisialisasi paket optimization untuk ECO-AIMS HEI.

Submodul ini menyediakan komponen-komponen untuk algoritme optimasi,
seperti GA-MPC dan optimizer HVAC.
"""
# Ekspor kelas utama dari submodulnya agar bisa diakses langsung
# Misalnya, kode lain bisa melakukan:
# from optimization import GAMPCOptimizer, HVACOptimizer
from .ga_mpc_optimizer import GAMPCOptimizer # Asumsikan nama kelasnya adalah GAMPCOptimizer
from .hvac_optimizer import HVACOptimizer # Asumsikan nama kelasnya adalah HVACOptimizer
# from .multi_objective_opt import MultiObjectiveOptimizer # Jika ada

# Anda bisa menambahkan ekspor lainnya di sini sesuai kebutuhan
# from . import other_submodule_if_needed

# Versi submodul (opsional)
__version__ = "3.0.0"