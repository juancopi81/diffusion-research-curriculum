"""Render a square, 32-second probability film from persistent particle positions."""

import argparse
import subprocess
import tempfile
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
from sound import write_score
from transport import film_flow, film_patch_ids, patch_area_ratio

SIDE = 1080
FPS = 30
DURATION = 32
DIR = Path(__file__).resolve().parent
NIGHT = (10, 15, 23)
PAPER = (244, 237, 221)
INK = (28, 38, 46)
MUTED = (79, 85, 83)
BONE = (248, 239, 216)
GOLD = (255, 184, 99)
SILVER = (182, 194, 199)
RUST = (162, 61, 31)
EDGE = 63


def ease(t: float) -> float:
    t = float(np.clip(t, 0, 1))
    return t * t * (3 - 2 * t)


@cache
def font(face: str, size: int) -> ImageFont.FreeTypeFont:
    apple = Path("/System/Library/Fonts")
    faces = {
        "roman": ("Supplemental/Baskerville.ttc", 0, "DejaVu Serif"),
        "italic": ("Supplemental/Baskerville.ttc", 2, "DejaVu Serif"),
        "sans": ("HelveticaNeue.ttc", 0, "DejaVu Sans"),
        "medium": ("HelveticaNeue.ttc", 10, "DejaVu Sans"),
        "mono": ("Supplemental/PTMono.ttc", 1, "DejaVu Sans Mono"),
    }
    filename, index, family = faces[face]
    path = apple / filename
    if path.exists():
        return ImageFont.truetype(str(path), size, index=index)
    from matplotlib import font_manager

    prop = font_manager.FontProperties(
        family=family, style="italic" if face == "italic" else "normal"
    )
    return ImageFont.truetype(font_manager.findfont(prop), size)


def label(
    d: ImageDraw.ImageDraw,
    xy: tuple,
    value: str,
    face: str,
    size: int,
    color: tuple,
    anchor: str = "ls",
) -> None:
    d.text(xy, value, fill=color, font=font(face, size), anchor=anchor)


def masthead(d: ImageDraw.ImageDraw, dark: bool, topic: str) -> None:
    ink, accent = (SILVER, GOLD) if dark else (MUTED, RUST)
    # A point carried through three nested probability contours.
    for radius in (6, 12, 18):
        d.arc(
            (
                EDGE + 18 - radius,
                67 - radius * 0.65,
                EDGE + 18 + radius,
                67 + radius * 0.65,
            ),
            0,
            360,
            fill=accent,
            width=2,
        )
    d.ellipse((EDGE + 16, 65, EDGE + 20, 69), fill=accent)
    label(d, (EDGE + 53, 76), topic, "mono", 24, ink)
    label(d, (SIDE - EDGE, 76), "131,072 DOTS", "mono", 24, ink, "rs")
    d.line(
        (EDGE, 101, SIDE - EDGE, 101),
        fill=(63, 67, 69) if dark else (170, 165, 148),
        width=2,
    )


def ramp(colors: list, knots: list, size: int = 2048) -> np.ndarray:
    return (
        np.stack(
            [
                np.interp(np.linspace(0, 1, size), knots, np.array(colors)[:, i])
                for i in range(3)
            ],
            axis=-1,
        )
        .round()
        .astype(np.uint8)
    )


# A single exposure curve applies to all coordinates at every time.
# Hot regions pass from navy through copper and ivory to a warm white.
LIGHT = ramp(
    [
        NIGHT,
        (23, 36, 52),
        (55, 76, 93),
        (107, 133, 145),
        (166, 184, 185),
        (213, 219, 207),
        (251, 244, 218),
    ],
    [0, 0.045, 0.135, 0.265, 0.46, 0.70, 1],
)


def between(xy: np.ndarray, index: float) -> np.ndarray:
    i = min(int(index), len(xy) - 1)
    if i == len(xy) - 1 or index == i:
        return xy[i]
    a, b = xy[i], xy[i + 1]
    step = b - a
    step -= np.rint(step)
    return (a + (index - i) * step) % 1


# One patch from the regular source strata. These indices are fixed for the film.
GOLD_IDS = film_patch_ids()
MARKED = ramp(
    [
        NIGHT,
        (63, 42, 34),
        (145, 90, 46),
        (211, 139, 67),
        (234, 163, 83),
        (249, 195, 113),
        (255, 247, 210),
    ],
    [0, 0.04, 0.12, 0.24, 0.46, 0.68, 1],
)


def exposure(points: np.ndarray) -> Image.Image:
    width, height = 848, 477
    x = points[:, 0] * width - 0.5
    y = points[:, 1] * height - 0.5
    ix = np.floor(x).astype(int)
    iy = np.floor(y).astype(int)
    fx, fy = x - ix, y - iy
    data = np.zeros(width * height)
    marked = np.zeros_like(data)
    for dx, dy, weight in [
        (0, 0, (1 - fx) * (1 - fy)),
        (1, 0, fx * (1 - fy)),
        (0, 1, (1 - fx) * fy),
        (1, 1, fx * fy),
    ]:
        k = (iy + dy) % height * width + (ix + dx) % width
        data += np.bincount(k, weights=weight, minlength=data.size)
        np.add.at(marked, k[GOLD_IDS], weight[GOLD_IDS])
    data = data.reshape(height, width).astype(np.float32)
    # Mix each grain's sharp center with the light within a small optical footprint.
    soft = ndimage.gaussian_filter(data, 1.25, mode="wrap")
    intensity = np.clip((0.63 * soft + 0.37 * data) * 0.55, 0, 1)
    marked = marked.reshape(height, width).astype(np.float32)
    colored = 0.63 * ndimage.gaussian_filter(marked, 1.25, mode="wrap") + 0.37 * marked
    fraction = np.clip(colored / np.maximum(0.63 * soft + 0.37 * data, 1e-8), 0, 1)
    levels = (intensity * (len(LIGHT) - 1)).astype(int)
    marked_levels = (
        np.clip((0.63 * soft + 0.37 * data) * 0.42, 0, 1) * (len(MARKED) - 1)
    ).astype(int)
    rgb = (
        LIGHT[levels] * (1 - fraction[:, :, None])
        + MARKED[marked_levels] * fraction[:, :, None]
    )
    return Image.fromarray(rgb.astype(np.uint8))


def camera(frame: Image.Image, surface: Image.Image, box: tuple, zoom: float) -> None:
    x, y, w, h = box
    iw, ih = surface.size
    dw, dh = iw / zoom, ih / zoom
    cx, cy = iw * 0.50, ih * 0.49
    left = float(np.clip(cx - dw / 2, 0, iw - dw))
    top = float(np.clip(cy - dh / 2, 0, ih - dh))
    crop = (left, top, left + dw, top + dh)
    crop = (max(0.0, crop[0]), max(0.0, crop[1]), min(iw, crop[2]), min(ih, crop[3]))
    screen = surface.resize((w, h), Image.Resampling.BICUBIC, box=crop)
    frame.paste(screen, (x, y))


def footer(d: ImageDraw.ImageDraw, dark: bool, text: str, second: str = "") -> None:
    color, accent = (BONE, GOLD) if dark else (INK, RUST)
    d.line(
        (EDGE, 904, SIDE - EDGE, 904),
        fill=(63, 67, 69) if dark else (170, 165, 148),
        width=2,
    )
    d.ellipse((EDGE, 939, EDGE + 12, 951), fill=accent)
    label(d, (EDGE + 33, 963), text, "medium", 36, color)
    if second:
        label(d, (EDGE + 33, 1009), second, "sans", 35, color)


def hook(image: Image.Image, t: float, eye: Image.Image) -> None:
    d = ImageDraw.Draw(image)
    masthead(d, True, "DIFFUSION NOTES")
    label(d, (EDGE - 4, 222), "When does noise", "roman", 119, BONE)
    label(d, (EDGE - 2, 324), "look back?", "italic", 131, GOLD)
    # The closing camera move arrives at the exact opening crop for the X loop.
    zoom = 1.06 + 0.25 * (1 - ease((t - 0.40) / 2.2)) if t < 2.6 else 1.31
    camera(image, eye, (0, 341, SIDE, 548), zoom)
    footer(d, True, "Keep your eye on the gold.")


def dot_band(u: np.ndarray, v: np.ndarray, mapped: np.ndarray) -> Image.Image:
    w, h = 950, 89
    px = np.minimum((mapped * w).astype(int), w - 1)
    py = np.minimum((v * h).astype(int), h - 1)
    idx = py * w + px
    # Uniform thinning only for the visible speckles. The map and half-mass
    # boundary below use the full set of points.
    colors = []
    for pick in (u < 0.5, u >= 0.5):
        hits = np.bincount(idx[pick], minlength=w * h).reshape(h, w).astype(np.float32)
        colors.append(ndimage.gaussian_filter(hits, 0.80, mode="nearest"))
    a, b = colors
    total = a + b
    alpha = 1 - np.exp(-3.9 * total)
    ratio = a / np.maximum(total, 1e-8)
    tint = ratio[:, :, None] * np.array(RUST) + (1 - ratio[:, :, None]) * np.array(
        [45, 76, 88]
    )
    rgb = (1 - alpha[:, :, None]) * np.array([227, 223, 208]) + alpha[:, :, None] * tint
    return Image.fromarray(rgb.astype(np.uint8))


def bezier(a: float, b: float, f: float) -> float:
    return a + (b - a) * (f * f * (3 - 2 * f))


class Film:
    def __init__(self, xy: np.ndarray, boundary: np.ndarray):
        self.xy = xy
        self.boundary = boundary
        rng = np.random.default_rng(3)
        # Thin each half equally for legible, equally weighted stippling.
        ids = np.concatenate(
            [
                rng.choice(np.flatnonzero(group), 16000, replace=False)
                for group in (xy[0, :, 0] < 0.5, xy[0, :, 0] >= 0.5)
            ]
        )
        self.u, self.v = xy[0, ids].T
        self.source = dot_band(self.u, self.v, self.u)
        self.square = dot_band(self.u, self.v, self.u**2)
        self.field_start = exposure(xy[0])
        self.field_end = exposure(xy[-1])

    def ruler(self, image: Image.Image, t: float) -> None:
        d = ImageDraw.Draw(image)
        how = ease((t - 4.25) / 3.55)
        result = t >= 7.8
        masthead(
            d, False, "CHANGE OF VARIABLES" if result else "UNIVERSALITY OF THE UNIFORM"
        )
        label(
            d,
            (EDGE - 3, 226),
            "Half the dots fit here." if result else "Pick a percentile.",
            "roman",
            102 if result else 114,
            INK,
        )
        label(
            d,
            (EDGE, 294),
            "Squaring sends the left half into the first quarter."
            if result
            else "Every percentile is equally likely under uniform sampling.",
            "sans",
            36,
            INK,
        )

        left, width = 65, 950
        s_top, s_base = 397, 486
        b_top, b_base = 652, 741
        label(d, (left, 374), "UNIFORM INPUT", "mono", 26, MUTED)
        label(d, (left + width * 0.5, 374), "½", "roman", 43, RUST, "ms")
        label(d, (left + width, 374), "1", "roman", 36, MUTED, "rs")
        image.paste(self.source, (left, s_top))
        u = np.linspace(0, 1, 33)
        mapped = u * (1 - how) + u**2 * how
        # Draw a ruled sheet. Its left and right edges stay fixed; intermediate
        # lines connect identical percentiles at input and output.
        ys = np.linspace(s_base, b_top, 38)
        fs = np.linspace(0, 1, 38)
        curves = [
            [(left + width * bezier(a, b, f), yp) for f, yp in zip(fs, ys)]
            for a, b in zip(u, mapped)
        ]
        for i in range(32):
            base = (227, 197, 169) if i < 16 else (201, 210, 203)
            if i % 2:
                base = tuple(v + 5 for v in base)
            d.polygon(curves[i] + list(reversed(curves[i + 1])), fill=base)
        for i, (a, b, c) in enumerate(zip(u, mapped, curves)):
            tone = RUST if i == 16 else ((169, 123, 96) if i < 16 else (128, 151, 151))
            d.line(c, fill=tone, width=4 if i == 16 else 1)
            # Travelling dashes keep the same percentile as they pass down the sheet.
            f = ((t - 2.6) * 0.49 + i * 0.053) % 1
            seg = np.linspace(max(0, f - 0.085), f, 7)
            trail = [
                (left + width * bezier(a, b, g), s_base + (b_top - s_base) * g)
                for g in seg
            ]
            d.line(trail, fill=RUST if i < 16 else (73, 100, 109), width=2)
        # Trace the median itself down the map rather than an arbitrary dot.
        phase = ((t - 2.6) / 2.3) % 1
        fraction = ease(np.clip((phase - 0.08) / 0.85, 0, 1))
        marker_x = left + width * bezier(0.5, 0.5 - 0.25 * how, fraction)
        marker_y = s_base + (b_top - s_base) * fraction
        d.ellipse(
            (marker_x - 11, marker_y - 11, marker_x + 11, marker_y + 11),
            fill=RUST,
            outline=PAPER,
            width=3,
        )
        if how == 0:
            band = self.source
        elif how == 1:
            band = self.square
        else:
            band = dot_band(self.u, self.v, self.u * (1 - how) + self.u**2 * how)
        image.paste(band, (left, b_top))
        for y in (s_top, s_base, b_top, b_base):
            d.line((left, y, left + width - 1, y), fill=(147, 138, 119), width=1)
        # The red bracket measures the output interval holding half the mass.
        end = left + width * (0.5 - 0.25 * how)
        by = b_base + 11
        d.line(
            [(left, by), (left, by + 12), (end, by + 12), (end, by)], fill=RUST, width=4
        )
        label(d, (left, 812), "0", "roman", 36, MUTED)
        label(
            d,
            (end, 812),
            "¼" if how >= 0.997 else f"{0.5 - 0.25 * how:.2f}",
            "roman",
            45,
            RUST,
            "ms",
        )
        label(d, (left + width, 812), "1", "roman", 36, MUTED, "rs")
        label(d, (left, 858), "OUTPUT POSITION", "mono", 24, MUTED)
        if result:
            footer(
                d, False, "Same probability in less space", "means a higher density."
            )
        else:
            footer(
                d,
                False,
                "Each 1D target has its own map from ranks to values.",
                "It’s called the inverse CDF. Try x = u².",
            )

    def frame(self, t: float) -> Image.Image:
        if 2.6 <= t < 13.6:
            image = Image.new("RGB", (SIDE, SIDE), PAPER)
            self.ruler(image, t)
            return image
        image = Image.new("RGB", (SIDE, SIDE), NIGHT)
        d = ImageDraw.Draw(image)
        if t < 2.6 or t >= 30.6:
            progress = 1 - ease((t - 0.52) / 1.99) if t < 2.6 else 1.0
            eye = (
                self.field_end
                if progress == 1
                else exposure(between(self.xy, 111 * progress))
            )
            hook(image, t, eye)
            return image
        p = 0.0
        if t < 17.0:
            masthead(d, True, "TWO DIMENSIONS")
            label(d, (EDGE - 3, 226), "Now bend a sheet.", "roman", 110, BONE)
            label(
                d,
                (EDGE, 295),
                "Give each dot two uniform coordinates.",
                "sans",
                41,
                SILVER,
            )
            eye = self.field_start
            footer(
                d,
                True,
                "Follow the 2,048 gold dots.",
                "Watch how much of their starting area they keep.",
            )
        elif t < 25.17:
            masthead(d, True, "REVERSE DIFFUSION")
            label(d, (EDGE - 3, 226), "Run the flow backward.", "roman", 98, BONE)
            label(
                d,
                (EDGE, 295),
                "Heat spreads an eye’s brightness into a haze.",
                "sans",
                41,
                SILVER,
            )
            p = np.interp(
                t,
                [17.0, 18.1, 19.8, 21.4, 22.4, 23.9, 25.17],
                [0.0, 19.0, 36.0, 52.0, 65.0, 85.0, 111.0],
            )
            eye = exposure(between(self.xy, p))
            if t < 20.8:
                footer(d, True, "Read those blurs backward, from coarse to fine.")
            else:
                footer(
                    d,
                    True,
                    "The score points toward denser regions.",
                    "The gold patch tightens as detail returns.",
                )

        else:
            masthead(d, True, "REVERSE DIFFUSION")
            label(d, (EDGE - 3, 226), "There’s the glint.", "italic", 118, GOLD)
            label(
                d,
                (EDGE, 295),
                "The same 2,048 dots in 16% of their original area.",
                "sans",
                40,
                BONE,
            )
            eye = self.field_end
            footer(
                d,
                True,
                "Here we calculated the score from one eye.",
                "Diffusion models learn it from data.",
            )
        zoom = 1 + 0.14 * ease((t - 24.8) / 5.8)
        field_height = round(130 + 429 * ease((t - 13.6) / 1.05)) if t < 14.65 else 559
        field_top = 326 + (559 - field_height) // 2
        camera(image, eye, (0, field_top, SIDE, field_height), zoom)
        if t < 21.8:
            # Trace real source rows/columns, then dissolve the guides as the
            # viewer recognizes the eye. Prevent a line across a periodic seam.
            traced = between(self.xy, p).reshape(256, 512, 2)
            opacity = ease((t - 13.6) / 0.50) * (1 - ease((t - 18.2) / 3.6))
            mesh = Image.new("RGBA", image.size)
            lines = ImageDraw.Draw(mesh)

            def strand(nodes: np.ndarray) -> None:
                breaks = np.flatnonzero(
                    np.abs(np.diff(nodes, axis=0)).max(axis=1) > 0.15
                )
                for part in np.split(nodes, breaks + 1):
                    if len(part) >= 2:
                        coords = [
                            (int(x * SIDE), int(field_top + y * field_height))
                            for x, y in part
                        ]
                        lines.line(
                            coords, fill=(200, 225, 223, round(104 * opacity)), width=1
                        )

            for row in range(16, 256, 24):
                strand(traced[row, ::8])
            for col in range(16, 512, 32):
                strand(traced[::6, col])
            image.paste(mesh, (0, 0), mesh)
        if 14.65 <= t < 24.6:
            contour = between(self.boundary, p)
            fraction = float(patch_area_ratio(contour))
            # The camera is at 1× for this overlay. These are actual tracers on
            # the boundary of the gold patch, transported with the same velocity.
            points = [(x * SIDE, field_top + y * field_height) for x, y in contour]
            tag = ImageDraw.Draw(image)
            tag.line(points + points[:1], fill=GOLD, width=2)
            px, py = min(points, key=lambda pt: pt[0] + pt[1])
            end_x, end_y = max(35, px - 29), py - 25
            caption = f"AREA {fraction:.0%}"
            tw = font("mono", 28).getlength(caption)
            tag.line([(px, py), (end_x, end_y)], fill=GOLD, width=2)
            tag.rectangle(
                (end_x - tw - 14, end_y - 34, end_x + 6, end_y + 4), fill=NIGHT
            )
            label(tag, (end_x - 4, end_y - 3), caption, "mono", 28, GOLD, "rs")
        return image


def render(film: Film, wav: Path, output: Path) -> None:
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{SIDE}x{SIDE}",
        "-r",
        str(FPS),
        "-i",
        "pipe:0",
        "-i",
        str(wav),
        "-c:v",
        "libx264",
        "-profile:v",
        "high",
        "-level:v",
        "4.0",
        "-preset",
        "slow",
        "-crf",
        "23",
        "-maxrate",
        "8M",
        "-bufsize",
        "10M",
        "-pix_fmt",
        "yuv420p",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-vf",
        "scale=out_color_matrix=bt709",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-ar",
        "48000",
        "-movflags",
        "+faststart",
        "-metadata",
        "title=When does noise look back?",
        str(output),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        for i in range(DURATION * FPS):
            encoder.stdin.write(film.frame(i / FPS).tobytes())
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError("FFmpeg could not encode the film.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=DIR / "when_does_noise_look_back.mp4"
    )
    args = parser.parse_args()
    flow = film_flow()
    with tempfile.TemporaryDirectory() as temp:
        music = Path(temp) / "score.wav"
        write_score(music)
        render(Film(flow.xy, flow.boundary), music, args.output)
