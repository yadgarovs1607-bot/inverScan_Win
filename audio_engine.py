import io
import math
import queue
import struct
import threading
import wave
from typing import Dict

try:
    import winsound  # type: ignore
    HAS_WINSOUND = True
except ImportError:
    HAS_WINSOUND = False


SAMPLE_RATE = 22050


def _clamp16(val: float) -> int:
    iv = int(round(val * 32767.0))
    if iv > 32767:
        return 32767
    if iv < -32767:
        return -32767
    return iv


def _encode_wav(samples: list[int]) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return buf.getvalue()


def _build_ok_wav() -> bytes:
    """Короткий мягкий сигнал успешного сканирования."""
    dur = 0.065
    n = int(SAMPLE_RATE * dur)
    fade = max(1, int(SAMPLE_RATE * 0.008))
    samples = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = 1.0
        if i < fade:
            env = i / fade
        elif i > n - fade:
            env = (n - i) / fade
        s = math.sin(2.0 * math.pi * 1380.0 * t) * 0.28 * env
        samples.append(_clamp16(s))
    return _encode_wav(samples)


def _build_error_wav() -> bytes:
    """Громкий (200% overdrive) непрерываемый тревожный сигнал для неизвестного товара."""
    dur = 0.38
    n = int(SAMPLE_RATE * dur)
    half = n // 2
    fade = max(1, int(SAMPLE_RATE * 0.006))
    samples = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = 1.0
        if i < fade:
            env = i / fade
        elif i > n - fade:
            env = (n - i) / fade
        if i < half:
            # Резкий двухтональный гудок (высокий)
            raw = (
                math.sin(2.0 * math.pi * 540.0 * t) * 0.70
                + math.sin(2.0 * math.pi * 270.0 * t) * 0.45
                + math.sin(2.0 * math.pi * 1080.0 * t) * 0.30
            )
        else:
            # Снижение тона (невозможно пропустить в шумном складе)
            raw = (
                math.sin(2.0 * math.pi * 390.0 * t) * 0.75
                + math.sin(2.0 * math.pi * 195.0 * t) * 0.45
                + math.sin(2.0 * math.pi * 780.0 * t) * 0.30
            )
        # 200% overdrive clipping для максимальной субъективной громкости
        boosted = raw * 2.1 * env
        samples.append(_clamp16(boosted))
    return _encode_wav(samples)


def _build_locked_wav() -> bytes:
    """Чёткий двойной сигнал блокировки сканера при выделении нескольких ячеек."""
    samples: list[int] = []
    segments = [
        (920.0, 0.085, 1.8),
        (0.0, 0.045, 0.0),
        (640.0, 0.130, 1.9),
    ]
    fade = max(1, int(SAMPLE_RATE * 0.005))
    for freq, dur, gain in segments:
        n = int(SAMPLE_RATE * dur)
        for i in range(n):
            if freq <= 0.0:
                samples.append(0)
                continue
            t = i / SAMPLE_RATE
            env = 1.0
            if i < fade:
                env = i / fade
            elif i > n - fade:
                env = (n - i) / fade
            raw = math.sin(2.0 * math.pi * freq * t) + 0.35 * math.sin(2.0 * math.pi * freq * 2.0 * t)
            samples.append(_clamp16(raw * gain * env))
    return _encode_wav(samples)


class AudioEngine:
    """
    Потоковый звуковой движок (0% CPU в простое).
    Воспроизводит сигналы последовательно через winsound.SND_MEMORY в отдельном потоке,
    поэтому быстрые последующие сканы НИКОГДА не прерывают тревожный сигнал ошибки.
    """

    def __init__(self) -> None:
        self._sounds: Dict[str, bytes] = {
            "ok": _build_ok_wav(),
            "error": _build_error_wav(),
            "locked": _build_locked_wav(),
        }
        self._queue: "queue.Queue[str]" = queue.Queue(maxsize=8)
        self._playing_priority = False
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._worker, daemon=True, name="InverScanAudio")
        self._thread.start()

    def _worker(self) -> None:
        while True:
            kind = self._queue.get()
            wav_data = self._sounds.get(kind)
            is_prio = kind in ("error", "locked")
            if is_prio:
                with self._lock:
                    self._playing_priority = True
            try:
                if HAS_WINSOUND and wav_data:
                    winsound.PlaySound(wav_data, winsound.SND_MEMORY)
            except Exception:
                pass
            finally:
                if is_prio:
                    with self._lock:
                        self._playing_priority = False
                self._queue.task_done()

    def play(self, kind: str) -> None:
        if kind not in self._sounds:
            return
        # Если сейчас звучит тревога, мелкий 'ok' сигнал не засоряет очередь
        if kind == "ok":
            with self._lock:
                if self._playing_priority or not self._queue.empty():
                    return
        try:
            self._queue.put_nowait(kind)
        except queue.Full:
            pass

    def play_ok(self) -> None:
        # Отключён по запросу: сканер штрихкодов сам издаёт сигнал при успешном скане
        return

    def play_error(self) -> None:
        self.play("error")

    def play_locked(self) -> None:
        self.play("locked")


_ENGINE: AudioEngine | None = None


def get_audio() -> AudioEngine:
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = AudioEngine()
    return _ENGINE
