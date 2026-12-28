import unittest
from pandora.trinity.cadence import RateGate


class CadenceTests(unittest.TestCase):
    def test_30_hz_source_can_deliver_24_not_15(self):
        gate = RateGate(24)
        count = sum(gate.due(i / 30) for i in range(300))
        self.assertLessEqual(abs(count - 240), 1)

    def test_stall_does_not_create_catch_up_burst(self):
        gate = RateGate(24)
        self.assertTrue(gate.due(0))
        self.assertTrue(gate.due(10))
        self.assertFalse(gate.due(10.001))

    def test_slower_source_preserves_every_frame(self):
        gate = RateGate(30)
        self.assertEqual(sum(gate.due(i / 25) for i in range(100)), 100)
