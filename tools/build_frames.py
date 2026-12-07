"""素材 -> 9 帧转台 + 眼睛坐标表（支持 1/3/5/9 张任意角度）

输入：assets/mochi/src/*.png|webp|jpg
      文件名需含角度：_000 / _090 / _180（0=背面, 90=侧面, 180=正面）
      或含关键字：back/背面 -> 0，side/侧面 -> 90，front/正面 -> 180
输出：assets/mochi/frame-0.webp ... frame-8.webp
      assets/mochi/eye_table.json
"""
import json
import pathlib
import re
from collections import deque

import numpy as np
from PIL import Image, ImageFilter

SRC = pathlib.Path("assets/mochi/src")
OUT = pathlib.Path("assets/mochi")
CELL_W, CELL_H = 450, 460
REF = OUT / "sp-front-base.webp"      # 原始奶蛙正面帧：只用来对齐人物高度与脚底线
TARGET_ANGLES = [i * 22.5 for i in range(9)]   # 0 .. 180
PUPIL_RATIO = 0.55                     # 瞳孔半径 / 镜片半径


# ---------------------------------------------------------------- 素材读取
def angle_of(p: pathlib.Path):
    m = re.search(r"[_\-](\d{3})(?=\.[A-Za-z]+$)", p.name)
    if m:
        a = int(m.group(1))
        if 0 <= a <= 180:
            return a
    n = p.name.lower()
    if "back" in n or "背面" in n:
        return 0
    if "front" in n or "正面" in n:
        return 180
    if "side" in n or "侧面" in n:
        return 90
    return None


def flood_alpha(im: Image.Image) -> np.ndarray:
    """浅色且低饱和的像素、且与画布边缘连通 -> 透明（白底/灰白棋盘格都能吃）。"""
    rgb = np.array(im.convert("RGB")).astype(np.int16)
    bg = (rgb.min(axis=2) >= 178) & ((rgb.max(axis=2) - rgb.min(axis=2)) <= 14)
    h, w = bg.shape
    seen = np.zeros((h, w), bool)
    dq = deque()
    for x in range(w):
        for y in (0, h - 1):
            if bg[y, x] and not seen[y, x]:
                seen[y, x] = True
                dq.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if bg[y, x] and not seen[y, x]:
                seen[y, x] = True
                dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and bg[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True
                dq.append((ny, nx))
    a = np.where(seen, 0, 255).astype(np.uint8)
    a = Image.fromarray(a).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.6))
    return np.array(a)


def figure_bbox(alpha: np.ndarray, thresh=0.004):
    h, w = alpha.shape
    cols = (alpha > 16).sum(axis=0) > h * thresh
    rows = (alpha > 16).sum(axis=1) > w * thresh
    xs, ys = np.where(cols)[0], np.where(rows)[0]
    return int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1


def load_figure(p: pathlib.Path):
    im = Image.open(p).convert("RGBA")
    alpha = np.array(im)[..., 3]
    had_alpha = alpha.min() < 250
    if not had_alpha:
        alpha = flood_alpha(im)
    im.putalpha(Image.fromarray(alpha))
    box = figure_bbox(alpha)
    fig = im.crop(box)
    opaque = (alpha > 128).mean()
    return fig, {"file": p.name, "size": im.size, "alpha": had_alpha,
                 "opaque_ratio": round(float(opaque), 3)}


def compose(fig: Image.Image, target_h: int, cx: float, base_y: float) -> Image.Image:
    s = target_h / fig.height
    f = fig.resize((max(1, round(fig.width * s)), max(1, round(fig.height * s))), Image.LANCZOS)
    cell = Image.new("RGBA", (CELL_W, CELL_H), (0, 0, 0, 0))
    cell.alpha_composite(f, (round(cx - f.width / 2), round(base_y - f.height)))
    return cell


# ---------------------------------------------------------------- 镜片标定
def lenses(cell: Image.Image):
    a = np.array(cell)
    rgb, al = a[..., :3].astype(np.int16), a[..., 3]
    h, w = al.shape
    m = (rgb.min(axis=2) >= 225) & ((rgb.max(axis=2) - rgb.min(axis=2)) < 18) & (al > 200)
    m[int(h * 0.55):, :] = False
    colsum = m.sum(axis=0)
    runs, cur = [], None
    for x in range(w):
        if colsum[x] >= 6:
            cur = x if cur is None else cur
        elif cur is not None:
            runs.append((cur, x))
            cur = None
    if cur is not None:
        runs.append((cur, w))
    out = []
    for x0, x1 in runs:
        if x1 - x0 < 12:
            continue
        sub = m[:, x0:x1]
        rows = sub.sum(axis=1)
        keep = np.where(rows >= max(6, rows.max() * 0.5))[0]
        y0, y1 = keep[0], keep[-1] + 1
        body = sub[y0:y1]
        fill = body.sum() / max(body.size, 1)
        out.append({"cx": (x0 + x1) / 2, "cy": (y0 + y1) / 2,
                    "rx": (x1 - x0) / 2, "ry": (y1 - y0) / 2,
                    "fill": round(float(fill), 3),
                    "aspect": round((x1 - x0) / max(y1 - y0, 1), 3)})
    out.sort(key=lambda b: b["cx"])
    return out


def eye_entry(b):
    return [round(b["cx"] * 2, 2), round(b["cy"] * 2, 2),
            round(b["rx"] * 2 * PUPIL_RATIO, 2), round(b["ry"] * 2 * PUPIL_RATIO, 2), 1.0]


ZERO = [0.0, 0.0, 0.0, 0.0, 0.0]


def main():
    frog = Image.open(REF)
    fx0, fy0, fx1, fy1 = figure_bbox(np.array(frog)[..., 3])
    fig_h, cx, base_y = fy1 - fy0, (fx0 + fx1) / 2, fy1
    print(f"对齐基准：高 {fig_h}px，中线 x={cx}，脚底 y={base_y}\n")

    views = {}
    print(f"{'文件':<44}{'角度':>6}{'尺寸':>12}{'透明':>6}{'主体占比':>9}")
    print("-" * 80)
    for p in sorted(SRC.iterdir()):
        if p.suffix.lower() not in {".png", ".webp", ".jpg", ".jpeg"}:
            continue
        a = angle_of(p)
        fig, info = load_figure(p)
        mark = "" if a is not None else "  <-- 角度无法识别，已跳过"
        print(f"{info['file'][:42]:<44}{str(a):>6}{str(info['size']):>12}"
              f"{'是' if info['alpha'] else '白底':>6}{info['opaque_ratio']:>9}{mark}")
        if a is not None:
            views[a] = compose(fig, fig_h, cx, base_y)

    if not views:
        raise SystemExit("\n没有可用素材：文件名需含 _000/_090/_180 或 背面/侧面/正面")

    table = []
    for i, t in enumerate(TARGET_ANGLES):
        src_a = min(views, key=lambda a: abs(a - t))
        cell = views[src_a]
        cell.save(OUT / f"frame-{i}.webp", quality=88, method=6)
        ls = lenses(cell)
        # 只认可“够圆、填得实”的白块：侧视镜片会被压扁（aspect 小），背面则是高光/绑带反光
        flat = [b for b in ls if b["fill"] >= 0.55 and 0.6 <= b["aspect"] <= 1.7]
        if len(flat) >= 2:
            re_, le_ = eye_entry(flat[-1]), eye_entry(flat[0])
        elif len(flat) == 1 and flat[0]["cx"] < CELL_W / 2:
            re_, le_ = ZERO, eye_entry(flat[0])
        elif len(flat) == 1:
            re_, le_ = eye_entry(flat[0]), ZERO
        else:
            re_ = le_ = ZERO
        table.append({"angle": t, "srcAngle": src_a, "re": re_, "le": le_})
        print(f"帧 {i} (目标 {t:5.1f}°) <- 素材 {src_a:5.1f}°  镜片 {len(ls)} 个"
              f"{'  [不画瞳孔]' if not flat else ''}")

    (OUT / "eye_table.json").write_text(json.dumps(table, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n已输出 9 帧 + eye_table.json（素材 {len(views)} 个角度）")
    if len(views) < 5:
        print("提示：只有 %d 个角度，转台是跳变的；补到 5 张（0/45/90/135/180）会顺很多。" % len(views))


if __name__ == "__main__":
    main()
