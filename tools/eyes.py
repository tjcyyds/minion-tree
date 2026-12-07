"""靠“深色瞳孔 + 外侧亮环”定位官方渲染图里的护目镜镜片，并把镜片内部刷白。

官网/素材站的渲染图带光影，纯白阈值不可靠；但瞳孔一定是最暗的圆点，
且外侧一圈镜片是亮的，用这两个条件组合即可稳定命中。
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage


def _ring_mean(gray, mask, cx, cy, r, n=48):
    ys = (cy + r * np.sin(np.linspace(0, 2 * np.pi, n, endpoint=False))).astype(int)
    xs = (cx + r * np.cos(np.linspace(0, 2 * np.pi, n, endpoint=False))).astype(int)
    ok = (ys >= 0) & (ys < gray.shape[0]) & (xs >= 0) & (xs < gray.shape[1])
    if ok.sum() < n * 0.5:
        return 0.0
    vals = gray[ys[ok], xs[ok]][mask[ys[ok], xs[ok]]]
    return float(vals.mean()) if vals.size else 0.0


def find_lenses(cell: Image.Image, limit_v=0.58):
    """白色巩膜是一圈亮环（中间是褐虹膜+黑瞳孔），所以用亮环的外接框反推眼球。

    返回 [{cx, cy, lr(眼球半径), pr(瞳孔半径)}]
    """
    a = np.array(cell)
    rgb, al = a[..., :3].astype(np.int16), a[..., 3]
    gray = rgb.max(axis=2)
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    h, w = gray.shape
    bright = (gray >= 225) & (sat <= 26) & (al > 200)
    bright[int(h * limit_v):, :] = False

    lab, n = ndimage.label(bright)
    if n == 0:
        return []
    boxes = []
    for sl in ndimage.find_objects(lab):
        if sl is None:
            continue
        y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
        bw, bh = x1 - x0, y1 - y0
        if not (18 <= bw <= 80 and 18 <= bh <= 80):
            continue
        if not (0.7 <= bw / bh <= 1.45):
            continue
        boxes.append([x0, y0, x1, y1])
    if not boxes:
        return []
    # 合并同一只眼睛被高光打断的碎块
    merged = []
    for b in sorted(boxes, key=lambda b: -((b[2] - b[0]) * (b[3] - b[1]))):
        for m in merged:
            if not (b[2] < m[0] - 4 or b[0] > m[2] + 4 or b[3] < m[1] - 4 or b[1] > m[3] + 4):
                m[0], m[1] = min(m[0], b[0]), min(m[1], b[1])
                m[2], m[3] = max(m[2], b[2]), max(m[3], b[3])
                break
        else:
            merged.append(list(b))

    out = []
    for x0, y0, x1, y1 in merged:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        lr = max(x1 - x0, y1 - y0) / 2
        cy0, cy1 = int(cy - lr * 0.45), int(cy + lr * 0.45)
        cx0, cx1 = int(cx - lr * 0.45), int(cx + lr * 0.45)
        centre = gray[cy0:cy1, cx0:cx1]
        if centre.size == 0 or centre.mean() > 135:      # 中心必须是暗的（虹膜/瞳孔）
            continue
        out.append({"cx": float(cx), "cy": float(cy), "lr": float(lr), "pr": float(lr * 0.45)})
    out.sort(key=lambda d: d["cx"])
    return out[:2]


def whiten(cell: Image.Image, lenses):
    """把镜片内部刷成纯白（保留镜框），返回新图。"""
    img = cell.copy()
    d = ImageDraw.Draw(img)
    for L in lenses:
        r = L["lr"] * 0.88
        d.ellipse([L["cx"] - r, L["cy"] - r, L["cx"] + r, L["cy"] + r],
                  fill=(255, 255, 255, 255))
    return img.filter(ImageFilter.SMOOTH)


def eye_entry(L, ratio=0.5):
    return [round(L["cx"] * 2, 2), round(L["cy"] * 2, 2),
            round(L["lr"] * ratio * 2, 2), round(L["lr"] * ratio * 2, 2), 1.0]
