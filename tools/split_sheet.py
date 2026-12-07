"""把一张 3x3 九宫格角色表拆成 9 张独立立绘。

- 用 flood_alpha 抠掉纯白/浅灰底（与 build_frames 同一套逻辑，边缘带柔化）
- 连通域取面积最大的 9 块，按 (行, 列) 排序，输出 s1..s9.png
- 每块自带 alpha，后续 build_skins.py 直接读

用法：python tools/split_sheet.py <九宫格图> [输出目录]
"""
import pathlib
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from build_frames import flood_alpha  # noqa: E402

DEFAULT_OUT = pathlib.Path("assets/mochi/skins-lulu")


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    src = pathlib.Path(sys.argv[1])
    out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUT
    out.mkdir(parents=True, exist_ok=True)

    im = Image.open(src).convert("RGBA")
    if np.array(im)[..., 3].min() > 250:
        im.putalpha(Image.fromarray(flood_alpha(im)))
    alpha = np.array(im)[..., 3]
    H, W = alpha.shape
    print(f"源图 {W}x{H}")

    mask = alpha > 128
    lab, n = ndimage.label(mask, structure=np.ones((3, 3), bool))
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    objs = ndimage.find_objects(lab)
    print(f"连通域 {n} 个，最大 {sizes.max():.0f}px，最小过滤阈值 {mask.sum() * 0.01:.0f}px")

    min_area = mask.sum() * 0.01
    picked = []
    for idx in np.argsort(sizes)[::-1]:
        if sizes[idx] < min_area:
            continue
        sl = objs[idx]
        y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
        picked.append({"box": (x0, y0, x1, y1), "area": sizes[idx],
                       "cy": (y0 + y1) / 2, "cx": (x0 + x1) / 2})
        if len(picked) == 9:
            break
    if len(picked) < 9:
        raise SystemExit(f"只找到 {len(picked)} 块足够大的图形，检查背景是否干净 / 是否 3x3")

    picked.sort(key=lambda d: d["cy"])
    ordered = []
    for r in (picked[0:3], picked[3:6], picked[6:9]):
        r.sort(key=lambda d: d["cx"])
        ordered.extend(r)

    pad = 8
    for i, d in enumerate(ordered):
        x0, y0, x1, y1 = d["box"]
        box = (max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad))
        fig = im.crop(box)
        # 把块外的像素抹成全透明，防止带上邻格残留
        a = np.array(fig)
        local = np.zeros(a.shape[:2], bool)
        local[(y0 - box[1]):(y1 - box[1]), (x0 - box[0]):(x1 - box[0])] = True
        a[..., 3] = np.where(local, a[..., 3], 0)
        fig = Image.fromarray(a)
        p = out / f"s{i + 1}.png"
        fig.save(p)
        w, h = x1 - x0, y1 - y0
        print(f"s{i + 1}.png  第{i // 3 + 1}行第{i % 3 + 1}列  主体 {w}x{h}  "
              f"宽高比 {w / h:.2f}  {p.stat().st_size / 1024:5.1f} KB")
    print(f"\n输出目录 {out.resolve()}")


if __name__ == "__main__":
    main()
