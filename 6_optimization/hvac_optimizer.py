"""
Modul optimasi HVAC fallback untuk ECO-AIMS HEI.

Menyediakan kelas HVACOptimizer untuk mengoptimalkan setpoint HVAC
menggunakan algoritma genetika (DEAP) sebagai fallback jika GA-MPC gagal.
"""
import numpy as np
import logging
from datetime import datetime
from typing import List, Dict, Any, Tuple

try:
    import deap
    from deap import base, creator, tools, algorithms
    DEAP_AVAILABLE = True
except ImportError:
    DEAP_AVAILABLE = False
    logging.warning("⚠️ DEAP tidak tersedia. Optimizer HVAC (fallback) akan dinonaktifkan.")

# Impor dari modul lain
from utils.logging_setup import get_logger # Ganti path jika struktur utils berbeda
from utils.safety_monitor import SafetyMonitor # Ganti path jika struktur utils berbeda

logger = get_logger("ECO-AIMS.HEI.HVACOptimizer")

class HVACOptimizer:
    """
    Optimizer fallback untuk setpoint HVAC menggunakan DEAP (Genetic Algorithm).
    """
    def __init__(self, config):
        """
        Inisialisasi HVACOptimizer.

        Args:
            config: Instance dari kelas EcoAimsConfig.
        """
        self.config = config

        # Cek ketersediaan library
        if not DEAP_AVAILABLE:
            logger.error("DEAP tidak tersedia. Optimizer HVAC (fallback) dinonaktifkan.")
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
        self.UA = config.UA # Digunakan dalam simulasi termal

        # Setup DEAP
        self.deap_ready = self._setup_deap()

    def _setup_deap(self) -> bool:
        """
        Inisialisasi struktur DEAP (creator, toolbox).
        """
        try:
            # Hapus creator jika sudah ada (untuk mencegah error saat reload)
            if hasattr(creator, "FitnessMin"):
                del creator.FitnessMin
            if hasattr(creator, "Individual"):
                del creator.Individual

            # Definisikan Fitness (minimasi) dan Individual
            creator.create("FitnessMin", base.Fitness, weights=(-1.0, -1.0)) # 2 objektif: biaya, kenyamanan
            creator.create("Individual", list, fitness=creator.FitnessMin)

            self.toolbox = base.Toolbox()

            # Fungsi untuk menghasilkan gen (suhu setpoint)
            def attr_float():
                return np.random.uniform(self.t_min, self.t_max)

            # Registrasi operasi ke toolbox
            self.toolbox.register("attr_temp", attr_float)
            self.toolbox.register("individual", tools.initRepeat, creator.Individual, self.toolbox.attr_temp, n=24) # 24 jam
            self.toolbox.register("population", tools.initRepeat, list, self.toolbox.individual)

            self.toolbox.register("mate", tools.cxTwoPoint)
            self.toolbox.register("mutate", tools.mutGaussian, mu=0, sigma=0.5, indpb=0.2)
            self.toolbox.register("select", tools.selNSGA2) # NSGA-II untuk multi-objective
            # self.toolbox.register("evaluate", self.evaluate_schedule) # Akan diregister saat evaluasi
            logger.info("✅ Struktur DEAP berhasil diinisialisasi untuk HVACOptimizer.")
            return True
        except Exception as e:
            logger.error(f"❌ Gagal menginisialisasi DEAP: {e}")
            logger.error(traceback.format_exc())
            return False

    def _simulate_hourly(self, individual: List[float], t_outdoor_forecast: List[float]) -> Dict[str, List[float]]:
        """
        Simulasi model termal sederhana untuk menghitung konsumsi energi HVAC dan suhu ruangan.

        Args:
            individual (List[float]): Individu DEAP (jadwal 24-jam setpoint suhu).
            t_outdoor_forecast (List[float]): Forecast suhu luar ruangan.

        Returns:
            Dict[str, List[float]]: Histori suhu ruangan ('tz_history'), konsumsi HVAC ('q_hvac_history'),
                                    dan flag risiko embun ('risk_flags').
        """
        # Parameter fisika sederhana
        dt = 3600.0  # 1 jam dalam detik
        C_air = 1000.0 * 1.2 * 100.0  # Kapasitas panas (J/K) (massa * cp * volume rough estimate)
        UA = self.UA # Dari konfigurasi

        tz_history = []
        q_hvac_history = []
        risk_flags = []

        # Asumsikan suhu awal ruangan adalah rata-rata dari setpoint dan suhu luar
        t_prev = (individual[0] + t_outdoor_forecast[0]) / 2.0

        for i in range(24):
            t_setpoint = individual[i]
            t_out = t_outdoor_forecast[i]

            # Model sederhana: Q_ac = UA * (T_zone - T_setpoint) jika T_zone > T_setpoint
            # Asumsikan AC aktif jika suhu zona > setpoint (dengan deadband kecil)
            deadband = 0.5
            q_ac = 0.0
            if t_prev > (t_setpoint + deadband):
                # Gaya dorong pendinginan berdasarkan selisih suhu
                q_ac = UA * (t_prev - t_setpoint)
                # Batasi daya maksimum AC (sederhana)
                q_ac = min(q_ac, 5000.0) # Misalnya 5 kW max
            elif t_prev < (t_setpoint - deadband):
                # AC mati jika suhu zona < setpoint - deadband
                q_ac = 0.0
            else:
                # Dalam deadband, AC tidak aktif
                q_ac = 0.0

            # Perubahan suhu karena lingkungan dan AC
            q_env = UA * (t_out - t_prev)
            q_net = q_env - q_ac # AC menyerap panas, jadi negatif
            dT = (q_net * dt) / C_air
            t_new = t_prev + dT

            tz_history.append(t_new)
            q_hvac_history.append(q_ac)
            # Hitung risiko embun untuk suhu ruangan baru
            # Asumsikan RH rata-rata 60% untuk simulasi
            rh_avg = 60.0
            dp = SafetyMonitor.calculate_dew_point(t_new, rh_avg)
            risk_flag = 1 if t_setpoint < (dp + self.config.dew_margin) else 0
            risk_flags.append(risk_flag)

            t_prev = t_new

        return {
            'tz_history': tz_history,
            'q_hvac_history': q_hvac_history,
            'risk_flags': risk_flags
        }


    def evaluate_schedule(self, individual: List[float], t_outdoor_forecast: List[float]) -> Tuple[float, float]:
        """
        Fungsi evaluasi untuk DEAP. Menghitung fitness individu.

        Args:
            individual (List[float]): Individu DEAP (jadwal 24-jam setpoint suhu).
            t_outdoor_forecast (List[float]): Forecast suhu luar ruangan.

        Returns:
            Tuple[float, float]: (biaya total, pelanggaran kenyamanan) untuk minimasi.
        """
        # Simulasi
        sim_results = self._simulate_hourly(individual, t_outdoor_forecast)
        tz_history = sim_results['tz_history']
        q_hvac_history = sim_results['q_hvac_history']
        risk_flags = sim_results['risk_flags']

        # --- Hitung Biaya Energi (dari grid) ---
        # Asumsikan semua konsumsi HVAC berasal dari grid jika tidak ada PV di sini
        # (dalam skenario nyata, bisa digabungkan dengan forecast PV)
        ac_kwh = np.array(q_hvac_history) / 1000.0 # kW ke kWh per jam
        # Misalnya, jika PV bisa cover sebagian, hitung sisa yang dari grid
        # pv_gen_kwh = self.calculate_pv_generation(ghi_forecast) # Fungsi ini harus diimplementasikan
        # pv_gen_kwh = np.array(ghi_forecast) / 1000.0 * self.config.pv_capacity_kwp * 0.2 # Estimasi sederhana
        # pv_gen_kwh = np.array(pv_gen_kwh[:24]) if len(pv_gen_kwh) >= 24 else np.zeros(24)
        # grid_kwh = np.maximum(ac_kwh - pv_gen_kwh, 0.0)
        grid_kwh = ac_kwh # Asumsikan semua dari grid untuk fallback ini
        energy_cost = float(np.sum(grid_kwh) * self.grid_tariff)

        # --- Hitung Pelanggaran Kenyamanan ---
        comfort_violations = 0
        for t_z in tz_history:
            if not (self.t_min <= t_z <= self.t_max):
                comfort_violations += abs(t_z - (self.t_min + self.t_max) / 2.0)

        # --- Hitung Penalty Risiko Embun ---
        dew_penalty = float(np.sum(risk_flags)) * 500.0 # Bobot tinggi untuk risiko embun

        # --- Hitung Penalty Perubahan Halus (Ramping) ---
        ramping_penalty = float(np.sum(np.abs(np.diff(np.array(individual))))) * 10.0

        # Total biaya sebagai satu objektif (bisa digabung atau digunakan NSGA-II)
        total_cost = energy_cost + comfort_violations * 100.0 + dew_penalty + ramping_penalty

        # Untuk NSGA-II (dua objektif), kita bisa memisahkan biaya dan kenyamanan
        # Obj 1: Biaya energi + risiko embun
        # Obj 2: Pelanggaran kenyamanan + ramping
        obj1 = energy_cost + dew_penalty
        obj2 = comfort_violations * 100.0 + ramping_penalty

        return obj1, obj2

    def optimize_setpoint_schedule(self, t_outdoor_forecast: List[float], supply_forecast: List[float] = None) -> Dict[str, Any]:
        """
        Menjalankan proses optimasi DEAP untuk mendapatkan jadwal setpoint HVAC.

        Args:
            t_outdoor_forecast (List[float]): Forecast suhu luar ruangan (24 jam).
            supply_forecast (List[float], optional): Forecast pasokan energi (misalnya GHI). Tidak digunakan secara langsung di sini.

        Returns:
            Dict[str, Any]: Hasil optimasi (skedul, histori simulasi, dll).
        """
        if not self.enabled or not self.deap_ready:
            logger.warning("HVACOptimizer tidak aktif atau DEAP tidak siap. Mengembalikan jadwal statis.")
            schedule = [ (self.t_min + self.t_max) / 2.0 ] * 24
            # Simulasi fallback
            sim_results = self._simulate_hourly(schedule, t_outdoor_forecast)
            return {
                'schedule_arr': schedule,
                'tz_history': sim_results['tz_history'],
                'q_hvac_history': sim_results['q_hvac_history'],
                'risk_flags': sim_results['risk_flags']
            }

        logger.info("Memulai optimasi GA DEAP untuk setpoint HVAC (fallback).")

        try:
            # Register fungsi evaluasi dengan forecast saat ini
            self.toolbox.register("evaluate", self.evaluate_schedule, t_outdoor_forecast=t_outdoor_forecast)

            # Buat populasi
            pop = self.toolbox.population(n=self.ga_pop) # Gunakan parameter dari config jika disediakan, atau default lokal

            # Hall of Fame untuk menyimpan solusi terbaik
            hof = tools.HallOfFame(1)

            # Statistik
            stats = tools.Statistics(lambda ind: ind.fitness.values)
            stats.register("avg", np.mean, axis=0)
            stats.register("min", np.min, axis=0)
            stats.register("max", np.max, axis=0)

            # Jalankan algoritma evolusi (NSGA-II untuk multi-objective)
            pop, logbook = algorithms.eaMuPlusLambda(
                pop, self.toolbox,
                mu=50, lambda_=100, cxpb=0.5, mutpb=0.2, ngen=15,
                stats=stats, halloffame=hof, verbose=False
            )

            # Ambil individu terbaik dari Hall of Fame
            if hof:
                best_individual = np.clip(np.array(hof[0]), self.t_min, self.t_max).tolist()
            else:
                logger.warning("Hall of Fame kosong, menggunakan individu terbaik dari populasi akhir.")
                fits = [ind.fitness.values for ind in pop]
                best_idx = np.argmin([sum(f) for f in fits]) # Minimasi jumlah objektif
                best_individual = pop[best_idx]

            # Simulasi dengan jadwal terbaik untuk mendapatkan histori
            sim_results = self._simulate_hourly(best_individual, t_outdoor_forecast)

            logger.info(f"Optimasi GA DEAP selesai. Best fitness: {hof[0].fitness.values if hof else 'N/A'}")

            return {
                'schedule_arr': best_individual,
                'tz_history': sim_results['tz_history'],
                'q_hvac_history': sim_results['q_hvac_history'],
                'risk_flags': sim_results['risk_flags']
            }

        except Exception as e:
            logger.error(f"Kesalahan saat menjalankan optimasi GA DEAP: {e}")
            logger.error(traceback.format_exc())
            # Kembali ke fallback statis jika GA gagal
            schedule = [ (self.t_min + self.t_max) / 2.0 ] * 24
            sim_results = self._simulate_hourly(schedule, t_outdoor_forecast)
            return {
                'schedule_arr': schedule,
                'tz_history': sim_results['tz_history'],
                'q_hvac_history': sim_results['q_hvac_history'],
                'risk_flags': sim_results['risk_flags']
            }

    # Parameter GA bisa disesuaikan lewat konfigurasi
    @property
    def ga_pop(self):
        return getattr(self.config, 'ga_pop', 50)

    @property
    def ga_gen(self):
        return getattr(self.config, 'ga_gen', 15)

    @property
    def ga_mutpb(self):
        return getattr(self.config, 'ga_mutpb', 0.2)

    @property
    def ga_cxpb(self):
        return getattr(self.config, 'ga_cxpb', 0.5)
