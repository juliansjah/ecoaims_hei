
import unittest
import sys
import os
import logging
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent.parent.absolute()))

# Magic import fixer (must be before imports)
from ecoaims_adv import EcoAimsController, EcoAimsConfig

# Configure logger to suppress output during tests
logging.basicConfig(level=logging.ERROR)

class TestEdgeCases(unittest.TestCase):
    def setUp(self):
        # Create a dummy config object
        # We can subclass or mock EcoAimsConfig, or just instantiate it and modify attributes
        # Since EcoAimsConfig loads from file, we might want to patch it, but for simplicity
        # we will instantiate it and then manually override values before passing to Controller
        # assuming Controller uses the passed object.
        pass

    def test_gampc_without_wind_turbine(self):
        """
        Test Case: Validasi GA-MPC berjalan tanpa wind turbine (Edge Case 1)
        Verifies that disabling wind turbine in config results in correct internal state.
        """
        print("\n[Test] Running test_gampc_without_wind_turbine...")
        
        # 1. Initialize Config with Wind Disabled
        try:
            config = EcoAimsConfig()
            # Manually force disable wind
            config.wind_enabled = False
            config.wind_capacity_kw = 0.0
            config.wind_rated_speed_ms = 0.0
        except Exception as e:
            self.fail(f"Failed to initialize config: {e}")

        # 2. Initialize Controller
        try:
            controller = EcoAimsController(config)
        except Exception as e:
            self.fail(f"Failed to initialize controller: {e}")

        # 3. Verify Config State
        self.assertFalse(controller.config.wind_enabled, "Wind should be disabled")
        self.assertEqual(controller.config.wind_capacity_kw, 0.0, "Wind capacity should be 0.0")

        # 4. Verify Internal State (if applicable)
        # Check if services initialized correctly (optimizer might still be there, but using 0 wind)
        self.assertIsNotNone(controller.optimizer, "Optimizer should still be initialized")
        
        print("[Test] Passed: Controller initialized safely without wind turbine.")

    def test_pre_flight_validation_zero_capacity(self):
        """
        Test Case: Pre-flight validation for zero capacity (Solusi 2)
        Verifies that wind is auto-disabled if capacity is <= 0.
        """
        print("\n[Test] Running test_pre_flight_validation_zero_capacity...")
        
        # 1. Initialize Config with Wind Enabled BUT Capacity 0
        config = EcoAimsConfig()
        config.wind_enabled = True
        config.wind_capacity_kw = 0.0 # Invalid!
        config.wind_rated_speed_ms = 10.0

        # 2. Initialize Controller (should trigger validate_energy_sources)
        controller = EcoAimsController(config)

        # 3. Verify Auto-Correction
        self.assertFalse(controller.config.wind_enabled, "Wind should be auto-disabled due to 0 capacity")
        self.assertEqual(controller.config.wind_capacity_kw, 0.0)
        
        print("[Test] Passed: Pre-flight validation correctly disabled invalid wind config.")

    def test_pre_flight_validation_zero_rated_speed(self):
        """
        Test Case: Pre-flight validation for zero rated speed
        Verifies that wind is auto-disabled if rated speed is <= 0.
        """
        print("\n[Test] Running test_pre_flight_validation_zero_rated_speed...")
        
        # 1. Initialize Config with Wind Enabled BUT Rated Speed 0
        config = EcoAimsConfig()
        config.wind_enabled = True
        config.wind_capacity_kw = 5.0 
        config.wind_rated_speed_ms = 0.0 # Invalid!

        # 2. Initialize Controller (should trigger validate_energy_sources)
        controller = EcoAimsController(config)

        # 3. Verify Auto-Correction
        self.assertFalse(controller.config.wind_enabled, "Wind should be auto-disabled due to 0 rated speed")
        
        print("[Test] Passed: Pre-flight validation correctly disabled invalid wind rated speed.")

if __name__ == '__main__':
    unittest.main()
