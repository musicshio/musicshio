"""The homepage's fog (hp: src/app/(main)/_components/fog.tsx) as a looping SVG layer.

READMEs cannot run WebGL, so the same noise is rendered to small frames that
cross-fade with CSS inside the SVG. Fog is soft enough to upscale from low resolution.
"""
import base64
import io

import numpy as np
from PIL import Image

SECONDS, FRAMES = 24, 16  # loop length and key frames
ZOOM, FLOW, DRIFT = 3.2, 1.4, 1.2  # slow enough that slices starting late still line up


def _hash(x, y):
    v = np.sin(x * 127.1 + y * 311.7) * 43758.5453123
    return v - np.floor(v)


def _vnoise(x, y):
    ix, iy = np.floor(x), np.floor(y)
    fx, fy = x - ix, y - iy
    ux, uy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a = _hash(ix, iy) * (1 - ux) + _hash(ix + 1, iy) * ux
    b = _hash(ix, iy + 1) * (1 - ux) + _hash(ix + 1, iy + 1) * ux
    return a * (1 - uy) + b * uy


def _fbm(x, y):
    v, a = 0.0, 0.5
    for _ in range(4):
        v = v + a * _vnoise(x, y)
        x, y, a = x * 2.03 + 17, y * 2.03 + 9, a * 0.5
    return v


def _smooth(lo, hi, v):
    t = np.clip((v - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def _field(sx, sy, w, h, t):
    k = 0.0011 * min(max(900 / w, 1), 2.2) * ZOOM
    x = (sx - w / 2 + t * 7 * DRIFT) * k + 31.7
    y = (sy - h / 2 + t * 3 * DRIFT) * k + 12.4
    tt = t * 0.03 * FLOW
    qx = _fbm(x, y + tt * 0.7)
    qy = _fbm(x + 5.2 - tt * 0.5, y + 1.3)
    return _fbm(x + 1.6 * qx + tt * 0.2, y + 1.6 * qy - tt * 0.15)


class Fog:
    """Fog for a whole page of columns x rows samples, handed out slice by slice."""

    def __init__(self, columns, rows, cell):
        self.cell = cell
        w, h = columns * cell, rows * cell
        # One extra sample on every side lets neighbouring slices interpolate alike.
        sx, sy = np.meshgrid((np.arange(-1, columns + 1) + 0.5) * cell, (np.arange(-1, rows + 1) + 0.5) * cell)
        near = np.minimum(np.minimum(sx, w - sx), np.minimum(sy, h - sy)) / w
        # Thin the fog near the border so it ends in its own shape, not in a straight line.
        thin = 0.2 * (1 - _smooth(0, 0.07, near))
        border = _smooth(0, 0.03, near)
        self.frames = []
        for i in range(FRAMES):
            t, m = i * SECONDS / FRAMES, i / FRAMES  # blend into the previous lap: no seam in the loop
            a, b = _field(sx, sy, w, h, t), _field(sx, sy, w, h, t - SECONDS)
            f = 0.47 + ((1 - m) * (a - 0.47) + m * (b - 0.47)) / np.hypot(1 - m, m)
            alpha = (1 - _smooth(0.2, 0.62, f + thin)) * border
            # 32 steps are enough: at this opacity one step is one shade on screen.
            self.frames.append((np.round(alpha * 31) * 255 / 31).astype(np.uint8))

    def slice(self, x, y, w, h, color, opacity):
        c = self.cell
        x0, y0, nx, ny = x // c, y // c, w // c + 2, h // c + 2
        out = []
        for i, frame in enumerate(self.frames):
            rgba = np.zeros((ny, nx, 4), np.uint8)
            rgba[..., :3] = 255 if color == "#FFFFFF" else 0
            rgba[..., 3] = frame[y0:y0 + ny, x0:x0 + nx]
            buf = io.BytesIO()
            Image.fromarray(rgba).save(buf, "WEBP", quality=1, alpha_quality=100, method=6)
            out.append(
                f'<image class="f" x="{-c}" y="{-c}" width="{nx * c}" height="{ny * c}" preserveAspectRatio="none" '
                f'style="animation-delay:{i * SECONDS / FRAMES - SECONDS:g}s" '
                f'href="data:image/webp;base64,{base64.b64encode(buf.getvalue()).decode()}"/>')
        step = 100 / FRAMES
        css = (
            f".f{{opacity:0;animation:f {SECONDS}s linear infinite}}"
            f"@keyframes f{{0%{{opacity:0}}{step:.3f}%{{opacity:{opacity}}}{2 * step:.3f}%,100%{{opacity:0}}}}"
            f"@media (prefers-reduced-motion:reduce){{.f{{animation:none}}.f:first-of-type{{opacity:{opacity}}}}}"
        )
        return f"<style>{css}</style>" + "".join(out)
