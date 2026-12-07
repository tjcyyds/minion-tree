"""把生成的三视图处理成 450x460 的转台帧，并标定护目镜镜片坐标。

用法：
    python tools/prep_minion.py
输出：
    assets/mochi/minion-front.webp / minion-side.webp / minion-back.webp
    assets/mochi/eye_table.json  (900x920 空间坐标，供 index.html 使用)
"""
import json
import pathlib
from collections import deque

import numpy as np
from PIL import Image, ImageFilter

SRC = pathlib.Path("assets/mochi/src")
OUT = pathlib.Path("assets/mochi")
CELL_W, CELL_H = 450, 460
REF = OUT / "sp-front-base.webp"          # 原始奶蛙正面帧，只用来对齐比例
PAD_BOTTOM = 18                            # 脚底留白


def flood_alpha(im: Image.Image) -> np.ndarray:
    """纯色白底 -> alpha：只吃掉与画布边缘连通的白色，保留镜片内部的白。"""
    rgb = np.array(im.convert("RGB")).astype(np.int16)
    # 白底 / 灰白棋盘格底 都按“浅色且低饱和”处理
    white = (rgb.min(axis=2) >= 178) & ((rgb.max(axis=2) - rgb.min(axis=2)) <= 14)
    h, w = white.shape
    seen = np.zeros((h, w), bool)
    dq = deque()
    for x in range(w):
        for y in (0, h - 1):
            if white[y, x] and not seen[y, x]:
                seen[y, x] = True
                dq.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if white[y, x] and not seen[y, x]:
                seen[y, x] = True
                dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and white[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True
                dq.append((ny, nx))
    alpha = np.where(seen, 0, 255).astype(np.uint8)
    a = Image.fromarray(alpha).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.6))
    return np.array(a)


def figure_bbox(alpha: np.ndarray, thresh=0.004):
    h, w = alpha.shape
    cols = (alpha > 16).sum(axis=0) > h * thresh
    rows = (alpha > 16).sum(axis=1) > w * thresh
    xs, ys = np.where(cols)[0], np.where(rows)[0]
    return xs[0], ys[0], xs[-1] + 1, ys[-1] + 1


def compose(path: pathlib.Path, target_h: float, cx: float, base_y: float) -> Image.Image:
    im = Image.open(path).convert("RGBA")
    alpha = flood_alpha(im)
    if alpha.min() > 0:
        alpha = np.array(im)[..., 3]
    im.putalpha(Image.fromarray(alpha))
    x0, y0, x1, y1 = figure_bbox(alpha)
    fig = im.crop((x0, y0, x1, y1))
    s = target_h / fig.height
    fig = fig.resize((max(1, round(fig.width * s)), max(1, round(fig.height * s))), Image.LANCZOS)
    cell = Image.new("RGBA", (CELL_W, CELL_H), (0, 0, 0, 0))
    left = round(cx - fig.width / 2)
    top = round(base_y - fig.height)
    cell.alpha_composite(fig, (left, top))
    return cell


def lens_boxes(cell: Image.Image):
    """在正面帧里找纯白镜片：返回 [(cx, cy, rx, ry), ...]（450x460 空间）"""
    a = np.array(cell)
    rgb, al = a[..., :3].astype(np.int16), a[..., 3]
    h, w = al.shape
    mask = (rgb.min(axis=2) >= 225) & ((rgb.max(axis=2) - rgb.min(axis=2)) < 18) & (al > 200)
    mask[int(h * 0.55):, :] = False          # 镜片只在头部区域
    colsum = mask.sum(axis=0)
    runs, cur = [], None
    for x in range(w):
        if colsum[x] >= 6:
            cur = x if cur is None else cur
        elif cur is not None:
            runs.append((cur, x))
            cur = None
    if cur is not None:
        runs.append((cur, w))
    boxes = []
    for x0, x1 in runs:
        if x1 - x0 < 12:
            continue
        sub = mask[:, x0:x1]
        rows = sub.sum(axis=1)
        keep = np.where(rows >= max(6, rows.max() * 0.5))[0]
        y0, y1 = keep[0], keep[-1] + 1
        boxes.append(((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2))
    boxes.sort(key=lambda b: b[0])
    return boxes


def main():
    frog = Image.open(REF)
    fx0, fy0, fx1, fy1 = figure_bbox(np.array(frog)[..., 3])
    fig_h = fy1 - fy0
    cx = (fx0 + fx1) / 2
    base_y = fy1
    print(f"参照帧：fig_h={fig_h}  cx={cx}  base_y={base_y}")

    files = {p.stem.split("_")[0]: p for p in []}
    picks = {}
    for p in SRC.glob("*.png"):
        if "正面" in p.name:
            picks["front"] = p
        elif "侧面" in p.name:
            picks["side"] = p
        elif "背面" in p.name:
            picks["back"] = p
    print("识别到素材：", {k: v.name[:24] for k, v in picks.items()})

    cells = {}
    for k, p in picks.items():
        c = compose(p, fig_h, cx, base_y)
        c.save(OUT / f"minion-{k}.webp", quality=88, method=6)
        cells[k] = c
        print(f"{k:<6} -> minion-{k}.webp  {(OUT / f'minion-{k}.webp').stat().st_size/1024:.1f} KB")

    boxes = lens_boxes(cells["front"])
    print("\n正面镜片（450x460）：", [tuple(round(v, 1) for v in b) for b in boxes])

    side_boxes = lens_boxes(cells["side"])
    print("侧面镜片（450x460）：", [tuple(round(v, 1) for v in b) for b in side_boxes])

    def eye(b, evis, shrink=0.55, squash=1.0):
        x, y, rx, ry = b
        return [round(x * 2, 2), round(y * 2, 2), round(rx * 2 * shrink, 2),
                round(ry * 2 * shrink * squash, 2), evis]

    zero = [0.0, 0.0, 0.0, 0.0, 0.0]
    if len(boxes) >= 2:
        re_, le_ = eye(boxes[1], 1.0), eye(boxes[0], 1.0)
    else:
        re_ = le_ = zero
    # 帧 0-2 背面（无镜片）/ 3-5 侧面（侧脸看不到瞳孔）/ 6-8 正面（双眼）
    table = []
    for f in range(9):
        if f <= 2:
            table.append({"angle": f * 22.5, "re": zero, "le": zero})
        elif f <= 5:
            table.append({"angle": f * 22.5, "re": zero, "le": zero})
        else:
            table.append({"angle": f * 22.5, "re": re_, "le": le_})

    (OUT / "eye_table.json").write_text(json.dumps(table, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n已写 assets/mochi/eye_table.json")


if __name__ == "__main__":
    main()
