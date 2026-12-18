import tempfile
import unittest
from pathlib import Path
import numpy as np
from simulate_four_uwb import simulate, export

class SimulationTest(unittest.TestCase):
    def test_recover_noiseless_custom_layout(self):
        cfg=dict(room=[8.,5.],anchors=[[.2,.3],[7.7,.4],[7.2,4.6],[.5,4.5]],
                 frames=24,noise_ns=0.,nlos_probability=0.,dropout=0.)
        r=simulate(cfg)
        self.assertEqual(r["metrics"]["valid_frames"],24)
        self.assertLess(r["metrics"]["rmse_m"],1e-6)
        self.assertEqual(r["observed"].shape,(24,6))
    def test_determinism(self):
        r=simulate(dict(frames=20,seed=13))
        q=simulate(dict(frames=20,seed=13))
        np.testing.assert_allclose(r["observed"],q["observed"],equal_nan=True)
        np.testing.assert_allclose(r["estimates"],q["estimates"],equal_nan=True)
    def test_dropout_and_export(self):
        r=simulate(dict(frames=12,dropout=1.))
        self.assertEqual(r["metrics"]["valid_frames"],0)
        self.assertIsNone(r["metrics"]["rmse_m"])
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"sim"
            self.assertTrue(Path(export(r,out)).is_file())
            self.assertTrue((out/"links.csv").is_file())
    def test_invalid_geometry(self):
        with self.assertRaises(ValueError):
            simulate(dict(anchors=[[0,0],[1,0],[2,0],[3,3]]))

if __name__=="__main__":
    unittest.main()
