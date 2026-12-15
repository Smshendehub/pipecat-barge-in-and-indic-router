"""Unit tests for BargeInGate and IndicLanguageRouter."""
import struct
import unittest

from barge_in_processor import BargeInGate, frame_rms_pcm16, rms_to_dbfs
from language_router import IndicLanguageRouter


def make_pcm16(amplitude: int, num_samples: int = 480) -> bytes:
    return struct.pack("<" + "h" * num_samples, *([amplitude] * num_samples))


class TestBargeInGate(unittest.TestCase):
    def test_rms_and_dbfs(self):
        silent = make_pcm16(0)
        loud = make_pcm16(16384)
        self.assertEqual(frame_rms_pcm16(silent), 0.0)
        self.assertAlmostEqual(frame_rms_pcm16(loud), 0.5, places=3)
        self.assertLess(rms_to_dbfs(0.0), -100.0)
        self.assertAlmostEqual(rms_to_dbfs(0.5), -6.02, places=1)

    def test_debounced_interrupt_and_cooldown(self):
        gate = BargeInGate(rms_window_ms=30, required_speech_ms=90, min_gap_ms=400, rms_threshold=0.05)
        loud = make_pcm16(4000)  # ~0.122 RMS
        silent = make_pcm16(10)

        # Ignored when bot is silent
        self.assertFalse(gate.should_interrupt(loud, now=1.0))

        gate.set_bot_speaking(True)
        # Requires 3 consecutive loud frames (90ms / 30ms)
        self.assertFalse(gate.should_interrupt(loud, now=2.0))
        self.assertFalse(gate.should_interrupt(loud, now=2.03))
        self.assertTrue(gate.should_interrupt(loud, now=2.06))

        # Cooldown blocks immediate re-trigger
        self.assertFalse(gate.should_interrupt(loud, now=2.2))

        # Single noise spike resets streak
        self.assertFalse(gate.should_interrupt(loud, now=3.0))
        self.assertFalse(gate.should_interrupt(silent, now=3.03))
        self.assertFalse(gate.should_interrupt(loud, now=3.06))


class TestIndicLanguageRouter(unittest.TestCase):
    def test_script_and_switch_routing(self):
        router = IndicLanguageRouter("hi")
        self.assertEqual(router.route("Please check my booking status"), "english")
        self.assertEqual(router.route("ok"), "english")
        self.assertEqual(router.route("मेरा बैलेंस कितना है"), "hindi")
        self.assertEqual(router.route("speak english please"), "english")
        self.assertEqual(router.route("mera balance kitna baaki hai"), "hindi")


if __name__ == "__main__":
    unittest.main()
