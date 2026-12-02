"""Synthesize the 32-second Eye in the Noise score using no recorded samples."""

import argparse
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

SAMPLE_RATE = 48_000
DURATION = 32


def time_axis(duration: float) -> np.ndarray:
    return np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE


def hz(midi_note: float) -> float:
    return 440 * 2 ** ((midi_note - 69) / 12)


def ramp(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def filtered_noise(
    rng: np.random.Generator, length: int, low: float, high: float
) -> np.ndarray:
    sos = signal.butter(2, [low, high], btype="band", fs=SAMPLE_RATE, output="sos")
    samples = signal.sosfilt(sos, rng.standard_normal(length))
    return samples / np.sqrt(np.mean(samples**2))


def write_score(output: Path) -> None:
    """Render felt, glass, bowed strings and fine dust onto a stereo soundstage."""
    rng = np.random.default_rng(110_1322)
    mix = np.zeros((DURATION * SAMPLE_RATE, 2))

    def place(at: float, voice: np.ndarray, level: float, pan: float = 0) -> None:
        start = round(at * SAMPLE_RATE)
        n = min(len(voice), len(mix) - start)
        angle = (pan + 1) * np.pi / 4
        mix[start : start + n] += (
            level * voice[:n, None] * np.array([np.cos(angle), np.sin(angle)])
        )

    def struck(at: float, note: int, level: float, pan: float, glass: float) -> None:
        # A felted body with inharmonic upper modes and a short mechanical attack.
        t = time_axis(1.85 + glass)
        wave = np.zeros(len(t))
        modes = [1, 2.009, 3.014, 4.143 + 0.11 * glass, 5.37, 7.16]
        for i, ratio in enumerate(modes):
            decay = (0.68 + 0.19 * glass) / (1 + 0.54 * i)
            wave += (
                (0.52 + 0.07 * glass) ** i
                * np.exp(-t / decay)
                * np.sin(2 * np.pi * ratio * hz(note) * t)
            )
        wave += 0.13 * filtered_noise(rng, len(t), 500, 3500) * np.exp(-t / 0.009)
        wave *= (1 - np.exp(-t / 0.004)) * ramp((t[-1] - t) / 0.1)
        place(at, wave, level, pan)

    def bow(at: float, duration: float, note: int, level: float, pan: float) -> None:
        # Slow, correlated pitch drift gives the bowed partials a common motion.
        t = time_axis(duration)
        phase = 2 * np.pi * hz(note) * t
        drift = 0.22 * np.sin(2 * np.pi * 0.29 * t + 0.4 * note)
        wave = np.zeros(len(t))
        for i, strength in enumerate([1, 0.50, 0.28, 0.15, 0.093, 0.048], start=1):
            wave += strength * np.sin(i * (phase + drift) + 0.15 * i * i)
        bow_friction = filtered_noise(rng, len(t), 230, 1600)
        wave += 0.075 * bow_friction * (0.5 + 0.5 * np.sin(phase))
        env = ramp(t / min(1.9, duration * 0.36)) * ramp((duration - t) / 1.8)
        place(at, wave * env, level, pan)

    def impact(at: float, level: float) -> None:
        t = time_axis(1.7)
        phase = 2 * np.pi * (47 * t + 8.2 * (1 - np.exp(-t / 0.069)))
        wave = np.sin(phase) + 0.35 * np.sin(2 * phase) + 0.14 * np.sin(3 * phase)
        wave *= (1 - np.exp(-t / 0.004)) * np.exp(-t / 0.27)
        wave += 0.16 * filtered_noise(rng, len(t), 240, 1800) * np.exp(-t / 0.051)
        place(at, wave, level)

    def dust(start: float, end: float, ranks: np.ndarray, focus: float) -> None:
        # Transform uniform event ranks just as the picture transforms its dots.
        for u in ranks:
            n = int(rng.choice([62, 69, 74, 76, 77, 81, 86]))
            t = time_axis(rng.uniform(0.025, 0.095) * (1 + focus))
            pitch = hz(n) * (1 + rng.normal(0, 0.15 * (1 - focus)))
            tick = np.exp(-t / (0.006 + 0.014 * focus))
            grain = np.sin(2 * np.pi * pitch * t) + 0.35 * np.sin(
                2 * np.pi * 2.38 * pitch * t
            )
            grit = filtered_noise(rng, len(t), 1200, 5900)
            wave = (0.5 * grain + (0.95 - 0.64 * focus) * grit) * tick
            wave *= ramp(t / 0.002) * ramp((t[-1] - t) / 0.007)
            place(
                start + (end - start) * u,
                wave,
                rng.uniform(0.035, 0.082),
                rng.uniform(-0.83, 0.83),
            )

    # The opening gesture goes outward. Its rhythmic image returns in reverse
    # beneath the iris reveal. A low D makes the two halves feel related.
    impact(0.035, 0.94)
    struck(0.075, 74, 0.33, -0.17, 0.8)
    struck(0.18, 81, 0.22, 0.38, 0.95)
    dust(0.13, 2.47, rng.uniform(size=120) ** 2, 0.42)
    bow(0, 5.5, 38, 0.22, 0)

    # Measured and bent versions of a D–A–E–F figure accompany the 1-D map.
    for start, offsets, pitches in [
        (2.67, [0, 0.67, 1.34, 2.01], [62, 69, 76, 65]),
        (7.88, [0, 1.32, 2.00, 2.33], [62, 69, 76, 65]),
    ]:
        for i, (offset, note) in enumerate(zip(offsets, pitches, strict=True)):
            struck(
                start + offset, note, [0.32, 0.24, 0.22, 0.26][i], (i - 1.5) / 4, 0.3
            )
    bow(5.25, 6.15, 46, 0.15, -0.23)
    bow(8.62, 4.38, 53, 0.10, 0.27)
    dust(10.65, 13.48, np.sqrt(rng.uniform(size=94)), 0.58)

    # Spectral air carries the jump from one dimension into the full field.
    impact(13.64, 0.65)
    t = time_axis(11.7)
    for lo, hi, pan in [(460, 1250, -0.62), (1600, 4200, 0.64)]:
        air = filtered_noise(rng, len(t), lo, hi)
        breathing = 0.65 + 0.35 * np.cos(1.13 * t + pan)
        env = ramp(t / 3.4) * ramp((t[-1] - t) / 0.64) * breathing
        place(13.65, air * env, 0.029, pan)
    bow(13.62, 7.7, 38, 0.25, 0)
    bow(16.15, 8.8, 45, 0.145, -0.25)
    bow(18.22, 7.8, 52, 0.13, 0.33)
    bow(20.1, 7.6, 53, 0.13, -0.43)
    bow(22.25, 7.62, 69, 0.086, 0.42)
    dust(17.05, 24.93, 1 - rng.uniform(size=280) ** 2.25, 0.87)
    for i, (at, note) in enumerate(
        [(18.38, 62), (20.76, 69), (22.42, 76), (23.54, 77)]
    ):
        struck(at, note, 0.19 + 0.018 * i, (i - 1) / 5, 0.78)

    # Release the clustered grains into one resonant downbeat and a quiet echo.
    impact(25.17, 1.06)
    bow(24.35, 7.5, 38, 0.26, 0)
    for at, note, pan, level in [
        (25.22, 50, 0, 0.42),
        (25.28, 74, -0.25, 0.29),
        (25.36, 81, 0.29, 0.22),
        (27.72, 76, 0.10, 0.21),
        (29.08, 65, -0.22, 0.21),
        (30.23, 62, 0, 0.21),
    ]:
        struck(at, note, level, pan, 0.85)

    # A small shared acoustic space keeps dry grains intelligible in mono.
    dry = mix.copy()
    for delay, gain, cross in [
        (0.046, 0.15, True),
        (0.079, 0.105, False),
        (0.134, 0.071, True),
        (0.244, 0.041, False),
    ]:
        samples = round(delay * SAMPLE_RATE)
        reflection = dry[:-samples, ::-1] if cross else dry[:-samples]
        mix[samples:] += gain * reflection
    mix = np.tanh(mix * 1.36)
    mix *= 0.82 / np.max(np.abs(mix))
    mix[-960:] *= np.linspace(1, 0, 960)[:, None]
    wavfile.write(output, SAMPLE_RATE, (mix * 32767).round().astype(np.int16))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    write_score(parser.parse_args().output)
