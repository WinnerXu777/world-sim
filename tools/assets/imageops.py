"""Image operations used by cleanup2d and check (Pillow + numpy only)."""
from __future__ import annotations

import json
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image


def load_rgba(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        return np.array(im.convert("RGBA"))


def save_rgba(arr: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr.astype(np.uint8), "RGBA").save(path)


def has_real_alpha(arr: np.ndarray) -> bool:
    a = arr[..., 3]
    border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    return bool((border < 250).mean() > 0.5)


def remove_background(arr: np.ndarray, tolerance: float = 32.0, key: tuple | None = None) -> np.ndarray:
    """Make the background transparent by flood-filling from the border over pixels close to the key colour.

    The key defaults to the median of the border pixels. Only regions connected to the border are removed, so object pixels
    of the same colour inside the silhouette survive. An image that already has a transparent border is returned unchanged.
    """
    if has_real_alpha(arr):
        return arr.copy()
    rgb = arr[..., :3].astype(np.int32)
    h, w = rgb.shape[:2]
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    k = np.array(key if key is not None else np.median(border, axis=0), dtype=np.int32)
    similar = np.sqrt(((rgb - k) ** 2).sum(axis=2)) <= tolerance
    bg = np.zeros((h, w), dtype=bool)
    q: deque = deque()
    for y in range(h):
        for x in (0, w - 1):
            if similar[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    for x in range(w):
        for y in (0, h - 1):
            if similar[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    while q:
        y, x = q.popleft()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < h and 0 <= nx < w and similar[ny, nx] and not bg[ny, nx]:
                bg[ny, nx] = True
                q.append((ny, nx))
    out = arr.copy()
    out[bg, 3] = 0
    return out


def binarize_alpha(arr: np.ndarray, threshold: int = 128) -> np.ndarray:
    out = arr.copy()
    out[..., 3] = np.where(out[..., 3] >= threshold, 255, 0)
    return out


def opaque_bbox(arr: np.ndarray):
    ys, xs = np.nonzero(arr[..., 3] > 0)
    if len(ys) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def resize(arr: np.ndarray, size: tuple[int, int], smooth: bool = True) -> np.ndarray:
    im = Image.fromarray(arr.astype(np.uint8), "RGBA")
    if smooth:
        # premultiply so transparent pixels do not bleed their colour into the edges
        a = arr[..., 3:4].astype(np.float32) / 255.0
        pre = np.concatenate([(arr[..., :3] * a).astype(np.uint8), arr[..., 3:4]], axis=2)
        r = np.array(Image.fromarray(pre, "RGBA").resize(size, Image.LANCZOS)).astype(np.float32)
        alpha = r[..., 3:4] / 255.0
        rgb = np.where(alpha > 0, r[..., :3] / np.maximum(alpha, 1e-6), 0)
        return np.concatenate([np.clip(rgb, 0, 255), r[..., 3:4]], axis=2).astype(np.uint8)
    return np.array(im.resize(size, Image.NEAREST))


def fit_sprite(arr: np.ndarray, size: tuple[int, int], pivot: tuple[int, int], margin: int = 1) -> np.ndarray:
    """Trim to the opaque bounding box, scale to fit, and place the object's base centre on the pivot."""
    bb = opaque_bbox(arr)
    if bb is None:
        raise ValueError("image is fully transparent after background removal")
    x0, y0, x1, y1 = bb
    obj = arr[y0:y1, x0:x1]
    W, H = size
    px, py = pivot
    max_w = 2 * min(px, W - px) - 2 * margin
    max_h = py - margin
    scale = min(max_w / obj.shape[1], max_h / obj.shape[0])
    nw, nh = max(1, int(round(obj.shape[1] * scale))), max(1, int(round(obj.shape[0] * scale)))
    small = binarize_alpha(resize(obj, (nw, nh)))
    canvas = np.zeros((H, W, 4), dtype=np.uint8)
    left = int(round(px - nw / 2))
    top = py - nh
    canvas[top:top + nh, left:left + nw] = small
    return canvas


def make_seamless(arr: np.ndarray) -> np.ndarray:
    """Cross-fade the image with a half-offset copy so it repeats without seams (works at any size)."""
    h, w = arr.shape[:2]
    rolled = np.roll(np.roll(arr, h // 2, axis=0), w // 2, axis=1).astype(np.float32)
    yy = np.minimum(np.arange(h), h - 1 - np.arange(h)) / (h / 2)
    xx = np.minimum(np.arange(w), w - 1 - np.arange(w)) / (w / 2)
    weight = np.clip(np.minimum.outer(yy, xx) * 2.0, 0, 1)[..., None]     # 0 at the edges (rolled), 1 in the middle (original)
    return (arr.astype(np.float32) * weight + rolled * (1 - weight)).round().astype(np.uint8)


def centre_square(arr: np.ndarray) -> np.ndarray:
    h, w = arr.shape[:2]
    s = min(h, w)
    return arr[(h - s) // 2:(h - s) // 2 + s, (w - s) // 2:(w - s) // 2 + s]


def split_grid(arr: np.ndarray, cols: int, rows: int) -> list[np.ndarray]:
    h, w = arr.shape[:2]
    ch, cw = h // rows, w // cols
    return [arr[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw] for r in range(rows) for c in range(cols)]


def pack_grid(cells: list[np.ndarray], cols: int) -> np.ndarray:
    ch, cw = cells[0].shape[:2]
    rows = (len(cells) + cols - 1) // cols
    sheet = np.zeros((rows * ch, cols * cw, 4), dtype=np.uint8)
    for i, cell in enumerate(cells):
        r, c = divmod(i, cols)
        sheet[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw] = cell
    return sheet


# ---------------------------------------------------------------------------------------------------------------- palette

def hex_to_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def load_palette(path: Path) -> np.ndarray:
    with open(path, encoding="utf-8") as f:
        colors = json.load(f)["colors"]
    return np.array([hex_to_rgb(c) for c in colors], dtype=np.int32)


def palette_from_image(path: Path, n: int = 32) -> np.ndarray:
    with Image.open(path) as im:
        q = im.convert("RGB").quantize(colors=n, method=Image.Quantize.MEDIANCUT)
        pal = q.getpalette()[: 3 * n]
    cols = np.array(pal, dtype=np.int32).reshape(-1, 3)
    return np.unique(cols, axis=0)


def save_palette(colors: np.ndarray, path: Path, source: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"source": source, "colors": ["#%02x%02x%02x" % tuple(int(v) for v in c) for c in colors]}
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def quantize(arr: np.ndarray, palette: np.ndarray) -> np.ndarray:
    out = arr.copy()
    mask = out[..., 3] > 0
    px = out[..., :3][mask].astype(np.int32)
    if len(px):
        d = ((px[:, None, :] - palette[None, :, :]) ** 2).sum(axis=2)
        out[..., :3][mask] = palette[d.argmin(axis=1)].astype(np.uint8)
    return out


def palette_coverage(arr: np.ndarray, palette: np.ndarray) -> float:
    mask = arr[..., 3] > 0
    px = arr[..., :3][mask].astype(np.int32)
    if not len(px):
        return 1.0
    pal = {tuple(c) for c in palette.tolist()}
    return float(np.mean([tuple(p) in pal for p in px.tolist()]))


# ---------------------------------------------------------------------------------------------------------------- checks

def seam_ratio(arr: np.ndarray) -> float:
    """Wrap-around edge difference divided by the typical neighbouring-pixel difference (about 1 for a seamless tile)."""
    rgb = arr[..., :3].astype(np.float32)
    inner_x = np.abs(np.diff(rgb, axis=1)).mean()
    inner_y = np.abs(np.diff(rgb, axis=0)).mean()
    edge_x = np.abs(rgb[:, 0] - rgb[:, -1]).mean()
    edge_y = np.abs(rgb[0] - rgb[-1]).mean()
    return float(max(edge_x / max(inner_x, 1.0), edge_y / max(inner_y, 1.0)))


def small_components(arr: np.ndarray, min_size: int = 4) -> int:
    """Number of opaque 4-connected islands smaller than ``min_size`` pixels (stray pixels)."""
    mask = arr[..., 3] > 0
    seen = np.zeros_like(mask)
    h, w = mask.shape
    count = 0
    for y, x in zip(*np.nonzero(mask)):
        if seen[y, x]:
            continue
        size, q = 0, deque([(y, x)])
        seen[y, x] = True
        while q:
            cy, cx = q.popleft()
            size += 1
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    q.append((ny, nx))
        if size < min_size:
            count += 1
    return count
