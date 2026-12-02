"""Transport fixed particle identities through a known image's reverse heat flow."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import ArrayLike, NDArray
from PIL import Image
from scipy import fft, ndimage

GRID_COLS, GRID_ROWS = 512, 256
PATCH_COLS, PATCH_ROWS = range(167, 231), range(59, 91)


@dataclass
class Flow:
    """Store positions (frame, point, xy), heat times and target probability masses."""

    xy: NDArray[np.float32]
    times: NDArray[np.float64]
    density: NDArray[np.float64]
    metrics: dict[str, float]
    boundary: NDArray[np.float32] | None = None


def _bin_pixel_mass(length: int, bins: int) -> NDArray[np.float64]:
    """Return the fraction of each pixel covered by each coarse histogram bin."""
    edges = np.linspace(0, length, bins + 1)[:, None]
    pixels = np.arange(length)[None, :]
    return np.maximum(
        0, np.minimum(edges[1:], pixels + 1) - np.maximum(edges[:-1], pixels)
    )


def _target_distance(positions: NDArray, expected: NDArray, bins: int) -> float:
    counts = np.histogram2d(
        positions[:, 1], positions[:, 0], bins=bins, range=((0, 1), (0, 1))
    )[0]
    return float(0.5 * np.abs(counts / counts.sum() - expected).sum())


def heat_flow(
    target: ArrayLike,
    points: ArrayLike | None = None,
    *,
    count: int = 65536,
    seed: int = 110,
    frames: int = 80,
    floor: float = 0.012,
    times: ArrayLike | None = None,
    boundary: ArrayLike | None = None,
) -> Flow:
    """Move uniform xy pairs back through periodic 2D heat diffusion.

    Rows run down the image. Grayscale brightness gives relative target mass.
    A one-pixel blur resolves the target on the spectral grid, and a positive
    background (in units of mean brightness) makes the score finite in shadows.
    Explicit, strictly decreasing heat times override the default frame schedule.
    Time zero denotes the prepared target. Particle identities never change.
    Optional boundary vertices follow the same field without contributing mass.
    """
    target = np.asarray(target, dtype=np.float64)
    if target.ndim != 2 or min(target.shape) < 4:
        raise ValueError("Provide a 2D brightness array at least 4 × 4 pixels.")
    if not np.isfinite(target).all() or target.min() < 0 or target.max() == 0:
        raise ValueError("Brightness must be finite, nonnegative and nonempty.")
    if not np.isfinite(floor) or floor <= 0:
        raise ValueError("A positive floor keeps the target density nonsingular.")

    density = ndimage.gaussian_filter(target / target.mean(), sigma=1, mode="wrap")
    density += floor
    density /= density.mean()
    height, width = density.shape
    kx = 2 * np.pi * fft.rfftfreq(width, d=1 / width)
    ky = 2 * np.pi * fft.fftfreq(height, d=1 / height)
    decay = -0.5 * (kx[None, :] ** 2 + ky[:, None] ** 2)
    # A real Fourier derivative vanishes at the Nyquist grid frequency.
    if width % 2 == 0:
        kx[-1] = 0
    if height % 2 == 0:
        ky[height // 2] = 0
    spectrum = fft.rfft2(density)

    def score(t: float) -> tuple[NDArray, NDArray, NDArray]:
        # p_t solves ∂_t p = Δp/2. The forward transport velocity is −∇log p/2.
        smoothed = spectrum * np.exp(decay * t)
        p = fft.irfft2(smoothed, s=density.shape)
        gx = fft.irfft2(smoothed * (1j * kx[None, :]), s=density.shape) / p
        gy = fft.irfft2(smoothed * (1j * ky[:, None]), s=density.shape) / p
        return gx.astype(np.float32), gy.astype(np.float32), p

    def sample(field: tuple[NDArray, NDArray, NDArray], xy: NDArray) -> NDArray:
        # The spectral samples sit at pixel centers. grid-wrap joins both seams.
        coords = np.array([xy[:, 1] * height - 0.5, xy[:, 0] * width - 0.5])
        return np.column_stack(
            [
                ndimage.map_coordinates(v, coords, order=1, mode="grid-wrap")
                for v in field[:2]
            ]
        )

    # A geometric heat-time schedule resolves fine details near the endpoint.
    offset = (1.5 / max(height, width)) ** 2
    if times is None:
        if frames < 2:
            raise ValueError("At least two snapshots are required.")
        times = np.geomspace(0.75 + offset, offset, frames) - offset
    times = np.asarray(times, dtype=np.float64)
    if (
        times.ndim != 1
        or len(times) < 2
        or not np.isfinite(times).all()
        or not (np.diff(times) < 0).all()
        or times[-1] < 0
    ):
        raise ValueError("Heat times must be finite, nonnegative and decreasing.")

    if points is None:
        points = np.random.default_rng(seed).random((count, 2))
    xy = np.asarray(points)
    if xy.ndim != 2 or xy.shape[1] != 2 or len(xy) == 0:
        raise ValueError("Provide uniform source points of shape (count, 2).")
    population = len(xy)
    if boundary is not None:
        contour = np.asarray(boundary)
        if contour.ndim != 2 or contour.shape[1] != 2 or len(contour) < 3:
            raise ValueError("A boundary requires at least three xy vertices.")
        xy = np.concatenate([xy, contour])
    if not np.isfinite(xy).all() or np.any((xy < 0) | (xy >= 1)):
        raise ValueError("Coordinates must lie in the half-open unit square.")
    xy = xy.astype(np.float32) % 1
    snapshots = np.empty((len(times), *xy.shape), dtype=np.float32)
    snapshots[0] = xy
    start = times[0]
    field = score(start)
    source_deviation = float(np.max(np.abs(field[2] - 1)))

    for i, stop in enumerate(times[1:], 1):
        log_span = np.log((start + offset) / (stop + offset))
        steps = max(1, int(np.ceil(log_span / 0.08)))
        for next_t in np.geomspace(start + offset, stop + offset, steps + 1)[1:]:
            next_t -= offset
            # Heun's predictor/corrector integrates toward the score in reverse time.
            step = np.float32((start - next_t) / 2)
            g0 = sample(field, xy)
            field = score(next_t)
            g1 = sample(field, xy + step * g0)
            xy = (xy + (step / 2) * (g0 + g1)) % 1
            start = next_t
        snapshots[i] = xy

    target_mass = density / density.sum()
    particles = snapshots[:, :population]
    tracked_boundary = snapshots[:, population:] if boundary is not None else None
    bins = max(2, min(24, height // 2, width // 2, int(np.sqrt(population / 24))))
    expected = (
        _bin_pixel_mass(height, bins) @ target_mass @ _bin_pixel_mass(width, bins).T
    )
    metrics = {
        "source_max_deviation_from_unit_density": source_deviation,
        "coarse_bins_per_axis": float(bins),
        "initial_target_tv": _target_distance(particles[0], expected, bins),
        "final_target_tv": _target_distance(particles[-1], expected, bins),
    }
    return Flow(particles, times, target_mass, metrics, tracked_boundary)


def film_patch_ids() -> NDArray[np.int64]:
    """Return the row-major particle IDs inside the colored source patch."""
    return (
        np.arange(PATCH_ROWS.start, PATCH_ROWS.stop)[:, None] * GRID_COLS
        + np.arange(PATCH_COLS.start, PATCH_COLS.stop)
    ).ravel()


def _film_patch_boundary() -> NDArray[np.float64]:
    """Trace the source rectangle with 128 ordered vertices along each side."""
    x0, x1 = PATCH_COLS.start / GRID_COLS, PATCH_COLS.stop / GRID_COLS
    y0, y1 = PATCH_ROWS.start / GRID_ROWS, PATCH_ROWS.stop / GRID_ROWS
    corners = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
    steps = np.roll(corners, -1, axis=0) - corners
    fraction = np.arange(128) / 128
    return (corners[:, None] + fraction[None, :, None] * steps[:, None]).reshape(-1, 2)


def patch_area_ratio(boundary: ArrayLike) -> NDArray[np.float64] | np.float64:
    """Measure the film patch's current area as a fraction of its initial area.

    Accept one ordered xy contour or a frame sequence. This patch stays within
    the image bounds throughout the film, so its coordinates are seam-free.
    """
    xy = np.asarray(boundary, dtype=np.float64)
    centered = xy - xy.mean(axis=-2, keepdims=True)
    x, y = centered[..., 0], centered[..., 1]
    area = 0.5 * np.abs(
        np.sum(x * np.roll(y, -1, axis=-1) - y * np.roll(x, -1, axis=-1), axis=-1)
    )
    source_area = (len(PATCH_COLS) / GRID_COLS) * (len(PATCH_ROWS) / GRID_ROWS)
    return area / source_area


def film_flow() -> Flow:
    """Recreate the film's 112 frames with the same 131,072 stratified particles."""
    yy, xx = np.indices((GRID_ROWS, GRID_COLS))
    cells = np.column_stack([xx.ravel(), yy.ravel()])
    jitter = np.random.default_rng(110).random(cells.shape)
    xy = (cells + jitter) / [GRID_COLS, GRID_ROWS]
    with Image.open(Path(__file__).with_name("eye.png")) as image:
        target = image.convert("L").resize(
            (880, round(880 * image.height / image.width)), Image.Resampling.LANCZOS
        )
    return heat_flow(
        target, xy, frames=112, floor=0.01, boundary=_film_patch_boundary()
    )
