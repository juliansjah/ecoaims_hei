"""
Modul optimasi multi-objektif untuk ECO-AIMS HEI.

Menyediakan kelas MultiObjectiveOptimizer untuk mengoptimalkan
beberapa tujuan sekaligus: efisiensi energi, kenyamanan termal, dan keausan perangkat.
"""
import numpy as np
import logging
from typing import List, Dict, Any, Tuple

try:
    import deap
    from deap import base, creator, tools, algorithms
    DEAP_AVAILABLE = True
except ImportError:
    DEAP_AVAILABLE = False
    logging.warning("⚠️ DEAP tidak tersedia. Optimizer Multi-Objective akan dinonaktifkan.")

# Impor dari modul lain
from utils.logging_setup import get_logger # Ganti path jika struktur utils berbeda
from utils.safety_monitor import SafetyMonitor # Ganti path jika struktur utils berbeda
from .hvac_optimizer import HVACOptimizer # Impor HVACOptimizer untuk simulasi

logger = get_logger("ECO-AIMS.HEI.MultiObjectiveOptimizer")

class MultiObjectiveOptimizer:
    """
    Optimizer untuk tujuan ganda/triple: Energi, Kenyamanan, Keausan.
    Menggunakan algoritma genetika (DEAP) seperti NSGA-II.
    """
    def __init__(self, config):
        """
        Inisialisasi MultiObjectiveOptimizer.

        Args:
            config: Instance dari kelas EcoAimsConfig.
        """
        self.config = config

        # Cek ketersediaan library
        if not DEAP_AVAILABLE:
            logger.error("DEAP tidak tersedia. Optimizer Multi-Objective dinonaktifkan.")
            self.enabled = False
            self.deap_ready = False
            return

        self.enabled = True

        # Parameter Konfigurasi
        self.t_min = config.t_min
        self.t_max = config.t_max
        self.t_safe_min = config.t_safe_min
        self.t_safe_max = config.t_safe_max
        self.grid_tariff = float(config.grid_tariff)
        self.UA = config.UA

        # Setup DEAP
        self.deap_ready = self._setup_deap()

        # Gunakan simulasi dari HVACOptimizer sebagai basis
        self.hvac_sim = HVACOptimizer(config)

    def _setup_deap(self) -> bool:
        """
        Inisialisasi struktur DEAP untuk multi-objective (3 objektif).
        """
        try:
            # Hapus creator jika sudah ada
            if hasattr(creator, "FitnessMultiObj"):
                del creator.FitnessMultiObj
            if hasattr(creator, "IndividualMO"):
                del creator.IndividualMO

            # Definisikan Fitness untuk 3 objektif (minimasi semua)
            creator.create("FitnessMultiObj", base.Fitness, weights=(-1.0, -1.0, -1.0)) # Energi, Kenyamanan, Keausan (negatif untuk minimasi)
            creator.create("IndividualMO", list, fitness=creator.FitnessMultiObj)

            self.toolbox = base.Toolbox()

            # Fungsi untuk menghasilkan gen (suhu setpoint)
            def attr_float():
                return np.random.uniform(self.t_min, self.t_max)

            # Registrasi operasi ke toolbox
            self.toolbox.register("attr_temp", attr_float)
            self.toolbox.register("individual", tools.initRepeat, creator.IndividualMO, self.toolbox.attr_temp, n=24)
            self.toolbox.register("population", tools.initRepeat, list, self.toolbox.individual)

            self.toolbox.register("mate", tools.cxTwoPoint)
            self.toolbox.register("mutate", tools.mutGaussian, mu=0, sigma=0.5, indpb=0.2)
            self.toolbox.register("select", tools.selNSGA2) # NSGA-II
            logger.info("✅ Struktur DEAP untuk Multi-Objective berhasil diinisialisasi.")
            return True
        except Exception as e:
            logger.error(f"❌ Gagal menginisialisasi DEAP MO: {e}")
            logger.error(traceback.format_exc())
            return False

    def _calculate_wear_cost(self, schedule: List[float]) -> float:
        """
        Menghitung biaya keausan berdasarkan frekuensi switching dan perubahan besar pada kontrol.

        Args:
            schedule (List[float]): Jadwal setpoint suhu.

        Returns:
            float: Estimasi biaya keausan (semakin tinggi, semakin cepat aus).
        """
        # Contoh sederhana: jumlah perubahan signifikan (lebih dari delta_threshold)
        delta_threshold = 1.0 # Derajat perubahan yang dianggap besar
        wear_score = 0.0
        for i in range(1, len(schedule)):
            if abs(schedule[i] - schedule[i-1]) > delta_threshold:
                wear_score += 1.0
        # Tambahkan penalti untuk switching AC on/off berdasarkan simulasi
        # (ini lebih kompleks, asumsikan proporsional terhadap jumlah perubahan besar)
        return wear_score * 10.0 # Bobot arbitrer

    def evaluate_schedule_mo(self, individual: List[float], t_outdoor_forecast: List[float]) -> Tuple[float, float, float]:
        """
        Fungsi evaluasi multi-objektif untuk DEAP.

        Args:
            individual (List[float]): Individu DEAP (jadwal 24-jam setpoint suhu).
            t_outdoor_forecast (List[float]): Forecast suhu luar ruangan.

        Returns:
            Tuple[float, float, float]: (cost_energi, cost_comfort, cost_wear) untuk minimasi.
        """
        # Gunakan simulasi dari HVACOptimizer untuk mendapatkan konsumsi dan kenyamanan
        # Kita perlu memanggil fungsi simulasi secara langsung atau menyesuaikan
        # simulasi untuk mengembalikan semua metrik yang dibutuhkan.
        # Kita ulangi logika simulasi di sini atau buat fungsi terpisah yang lebih umum.
        # Atau, kita bisa meng-overwrite atau memperluas HVACOptimizer.

        # *** PENDEKATAN SEDERHANA ***
        # Gunakan simulasi dari HVACOptimizer dan ekstrak metriknya
        # Simulasi hanya untuk mendapatkan q_hvac_history dan tz_history
        # Kita asumsikan evaluate_schedule dari HVACOptimizer mengembalikan obj1 (energi+risk), obj2 (comfort+ramping)
        # Kita pisahkan komponen-komponennya.

        # Kita buat simulasi langsung di sini untuk menghitung ketiga komponen secara independen.
        sim_results = self.hvac_sim._simulate_hourly(individual, t_outdoor_forecast)
        tz_history = sim_results['tz_history']
        q_hvac_history = sim_results['q_hvac_history']
        risk_flags = sim_results['risk_flags']

        # --- 1. Biaya Energi (Objektif 1) ---
        ac_kwh = np.array(q_hvac_history) / 1000.0 # kW ke kWh per jam
        energy_cost = float(np.sum(ac_kwh) * self.grid_tariff)

        # --- 2. Biaya Kenyamanan (Objektif 2) ---
        comfort_violations = 0
        for t_z in tz_history:
            if not (self.t_min <= t_z <= self.t_max):
                comfort_violations += abs(t_z - (self.t_min + self.t_max) / 2.0)
        comfort_cost = comfort_violations * 100.0 # Bobot arbitrer

        # --- 3. Biaya Keausan (Objektif 3) ---
        wear_cost = self._calculate_wear_cost(individual)

        # *** Alternatif: Bobot manual ***
        # Jika ingin menggabungkan ke dalam satu fitness, gunakan bobot
        # combined_fitness = w1 * energy_cost + w2 * comfort_cost + w3 * wear_cost
        # return (combined_fitness,)

        # Kembalikan tiga nilai untuk NSGA-II
        return energy_cost, comfort_cost, wear_cost

    def optimize(self, t_outdoor_forecast: List[float], ghi_forecast: List[float] = None) -> Dict[str, Any]:
        """
        Menjalankan proses optimasi multi-objektif.

        Args:
            t_outdoor_forecast (List[float]): Forecast suhu luar ruangan (24 jam).
            ghi_forecast (List[float], optional): Forecast GHI (solar irradiance).

        Returns:
            Dict[str, Any]: Hasil optimasi (Pareto front, jadwal terbaik, dll).
        """
        if not self.enabled or not self.deap_ready:
            logger.warning("MultiObjectiveOptimizer tidak aktif atau DEAP tidak siap.")
            # Kembalikan hasil fallback
            default_schedule = [ (self.t_min + self.t_max) / 2.0 ] * 24
            sim_results = self.hvac_sim._simulate_hourly(default_schedule, t_outdoor_forecast)
            return {
                'best_schedule': default_schedule,
                'pareto_front': [default_schedule],
                'objectives': [self.evaluate_schedule_mo(default_schedule, t_outdoor_forecast)],
                'tz_history': sim_results['tz_history'],
                'q_hvac_history': sim_results['q_hvac_history']
            }

        logger.info("Memulai optimasi multi-objektif (Energi, Kenyamanan, Keausan).")

        try:
            # Register fungsi evaluasi
            self.toolbox.register("evaluate", self.evaluate_schedule_mo, t_outdoor_forecast=t_outdoor_forecast)

            # Buat populasi
            pop = self.toolbox.population(n=100) # Ukuran populasi untuk MO

            # Hall of Fame
            hof = tools.HallOfFame(10) # Simpan 10 solusi terbaik dari Pareto front

            # Statistik
            stats = tools.Statistics(lambda ind: ind.fitness.values)
            stats.register("avg", np.mean, axis=0)
            stats.register("min", np.min, axis=0)
            stats.register("max", np.max, axis=0)

            # Jalankan NSGA-II
            pop, logbook = algorithms.eaMuPlusLambda(
                pop, self.toolbox,
                mu=100, lambda_=200, cxpb=0.7, mutpb=0.3, ngen=50, # Generasi bisa lebih banyak untuk MO
                stats=stats, halloffame=hof, verbose=False
            )

            # Ambil hasil Pareto front (solusi non-dominated dari populasi akhir)
            pareto_front = tools.sortNondominated(pop, k=len(pop), first_front_only=True)[0]

            # Ambil satu solusi terbaik dari Hall of Fame untuk simulasi detail
            best_schedule = hof[0] if hof else pareto_front[0]
            sim_results = self.hvac_sim._simulate_hourly(best_schedule, t_outdoor_forecast)

            # Hitung objektif untuk solusi terbaik
            objectives_best = self.evaluate_schedule_mo(best_schedule, t_outdoor_forecast)

            logger.info(f"Optimasi MO selesai. Jumlah solusi Pareto: {len(pareto_front)}, Best Obj: {objectives_best}")

            return {
                'best_schedule': best_schedule,
                'pareto_front': [list(ind) for ind in pareto_front], # Konversi ke list
                'objectives': [ind.fitness.values for ind in pareto_front],
                'objectives_best': objectives_best,
                'tz_history': sim_results['tz_history'],
                'q_hvac_history': sim_results['q_hvac_history']
            }

        except Exception as e:
            logger.error(f"Kesalahan saat menjalankan optimasi multi-objektif: {e}")
            logger.error(traceback.format_exc())
            # Kembali ke fallback
            default_schedule = [ (self.t_min + self.t_max) / 2.0 ] * 24
            sim_results = self.hvac_sim._simulate_hourly(default_schedule, t_outdoor_forecast)
            return {
                'best_schedule': default_schedule,
                'pareto_front': [default_schedule],
                'objectives': [self.evaluate_schedule_mo(default_schedule, t_outdoor_forecast)],
                'tz_history': sim_results['tz_history'],
                'q_hvac_history': sim_results['q_hvac_history']
            }
