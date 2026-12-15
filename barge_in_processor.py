"""Dual-gate PCM16 RMS/dBFS + VAD debounced barge-in detector for Voice AI pipelines."""
import math
import struct
import time
from collections import deque
from typing import Any, Deque, Optional


def frame_rms_pcm16(pcm16: bytes, channels: int = 1) -> float:
    """Compute normalized RMS amplitude in [0.0, 1.0] for little-endian 16-bit PCM audio."""
    cnt = len(pcm16) // 2
    if cnt == 0:
        return 0.0
    samples = struct.unpack("<" + "h" * cnt, pcm16)
    if channels == 2:
        samples = [(samples[i] + samples[i + 1]) / 2.0 for i in range(0, len(samples) - 1, 2)]
    mean_sq = sum((s / 32768.0) ** 2 for s in samples) / max(1, len(samples))
    return math.sqrt(mean_sq)


def rms_to_dbfs(rms: float, eps: float = 1e-9) -> float:
    """Convert normalized RMS amplitude [0..1] to decibels relative to full scale (dBFS)."""
    return 20.0 * math.log10(max(rms, eps))


class BargeInGate:
    """Stateful debounced interruption gate (framework-agnostic, testable standalone)."""

    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        rms_window_ms: int = 30,
        required_speech_ms: int = 180,
        min_gap_ms: int = 400,
        rms_threshold: float = 0.015,
        dbfs_threshold: Optional[float] = None,
        vad: Optional[Any] = None,
    ) -> None:
        self.sample_rate = sample_rate
        self.channels = channels
        self.required_windows = max(1, int(required_speech_ms / rms_window_ms))
        self.min_gap_sec = max(0.0, min_gap_ms / 1000.0)
        self.rms_threshold = rms_threshold
        self.dbfs_threshold = dbfs_threshold
        self.vad = vad
        self.bot_speaking = False
        self.last_interrupt_time = 0.0
        self._buffer: Deque[int] = deque(maxlen=self.required_windows)

    def set_bot_speaking(self, speaking: bool) -> None:
        self.bot_speaking = speaking
        self._buffer.clear()

    def should_interrupt(self, pcm16: bytes, now: Optional[float] = None) -> bool:
        """Evaluate an upstream PCM16 audio chunk and return True if sustained barge-in is detected."""
        if not self.bot_speaking or not pcm16:
            return False

        ts = time.time() if now is None else now
        if ts - self.last_interrupt_time < self.min_gap_sec:
            return False

        rms = frame_rms_pcm16(pcm16, channels=self.channels)
        if self.dbfs_threshold is not None:
            level_ok = rms_to_dbfs(rms) >= self.dbfs_threshold
        else:
            level_ok = rms >= self.rms_threshold

        vad_ok = True
        if self.vad is not None:
            confidence = self.vad.voice_confidence(pcm16)
            vad_ok = confidence >= self.vad.params.confidence and rms >= self.vad.params.min_volume

        self._buffer.append(1 if (level_ok and vad_ok) else 0)
        if len(self._buffer) == self.required_windows and sum(self._buffer) == self.required_windows:
            self.last_interrupt_time = ts
            self._buffer.clear()
            return True
        return False


# Optional Pipecat FrameProcessor wrapper when running inside a Pipecat pipeline
try:
    from pipecat.frames.frames import AudioRawFrame, BotInterruptionFrame, EndFrame, Frame, TTSSpeakFrame
    from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

    class BargeInProcessor(FrameProcessor):
        """Pipecat FrameProcessor wrapping BargeInGate."""

        def __init__(self, **kwargs: Any) -> None:
            super().__init__()
            self.gate = BargeInGate(**kwargs)

        async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
            await super().process_frame(frame, direction)
            if isinstance(frame, TTSSpeakFrame):
                self.gate.set_bot_speaking(True)
            elif isinstance(frame, EndFrame):
                self.gate.set_bot_speaking(False)
            elif (
                direction == FrameDirection.UPSTREAM
                and isinstance(frame, AudioRawFrame)
                and self.gate.should_interrupt(frame.audio)
            ):
                await self.push_frame(BotInterruptionFrame(), FrameDirection.UPSTREAM)
            await self.push_frame(frame, direction)
except ImportError:
    pass
