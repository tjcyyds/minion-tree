"""把 N 张（最多 9 张）角色立绘做成"九宫格皮肤"。

贴图里的眼睛是官方原画自带的，运行时的瞳孔叠加关闭（TURN_EYE_TABLE 全零），
只保留软体挤压、摇摆、眨眼材质以外的动效。

输入：assets/mochi/skins/*.png（按文件名排序，最多 9 张，不足循环填充）
输出：assets/mochi/frame-0..8.webp、assets/mochi/eye_table.json
"""
import json
import pathlib
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from build_frames import CELL_W, REF, compose, figure_bbox, flood_alpha  # noqa: E402

# 皮肤目录可通过命令行指定，默认沿用资产目录
SKINS = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path("assets/mochi/skins")
OUT = pathlib.Path("assets/mochi")
ZERO = [0.0, 0.0, 0.0, 0.0, 0.0]
MAX_W = CELL_W - 16          # 定高缩放后若横向超出，改用宽度约束，避免被画布裁掉


def compose_fit(fig: Image.Image, target_h: int, cx: float, base_y: float) -> Image.Image:
    """先按高度缩放；若横向超出画布，改成按宽度约束（宽构图如礼盒、躺姿）。"""
    h = target_h
    if fig.width * h / fig.height > MAX_W:
        h = round(MAX_W * fig.height / fig.width)
    return compose(fig, h, cx, base_y)


def load(p: pathlib.Path) -> Image.Image:
    im = Image.open(p).convert("RGBA")
    a = np.array(im)[..., 3]
    if a.min() > 250:
        a = flood_alpha(im)
        im.putalpha(Image.fromarray(a))
    x0, y0, x1, y1 = figure_bbox(a)
    return im.crop((x0, y0, x1, y1))


def main():
    ref = Image.open(REF)
    fx0, fy0, fx1, fy1 = figure_bbox(np.array(ref)[..., 3])
    fig_h, cx, base_y = fy1 - fy0, (fx0 + fx1) / 2, fy1

    files = sorted([p for p in SKINS.iterdir() if p.suffix.lower() in {".png", ".webp"}])
    if not files:
        raise SystemExit(f"{SKINS} 里没有素材")
    scale_file = SKINS / "scales.json"
    scales = json.loads(scale_file.read_text(encoding="utf-8")) if scale_file.exists() else {}
    # 基准高度反算：让最大缩放也能完整装进 450px 画布（脚底留 8px）
    max_scale = max([float(v) for k, v in scales.items() if k.endswith((".png", ".webp"))] + [1.0])
    base_h = round((base_y - 8) / max_scale)
    print(f"皮肤目录 {SKINS}")
    print(f"读到 {len(files)} 个角色，基准高 {base_h}px（最大缩放 {max_scale:.2f}）\n")

    table = []
    for i in range(9):
        p = files[i % len(files)]
        s = float(scales.get(p.name, 1.0))
        cell = compose_fit(load(p), round(base_h * s), cx, base_y)
        cell.save(OUT / f"frame-{i}.webp", quality=90, method=6)
        bb = cell.getbbox()
        table.append({"angle": i, "skin": p.name, "scale": s, "re": ZERO, "le": ZERO})
        print(f"格 {i} <- {p.name:<10} 缩放 {s:.2f}  主体 {bb[2]-bb[0]}x{bb[3]-bb[1]}px  "
              f"{(OUT / f'frame-{i}.webp').stat().st_size/1024:5.1f} KB")

    (OUT / "eye_table.json").write_text(json.dumps(table, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n已输出 9 格皮肤 + eye_table.json（瞳孔叠加已关闭，使用原画自带眼睛）")


if __name__ == "__main__":
    main()
