"""把当前 frame-*.webp 贴图与眼睛坐标表写回 index.html。

可重复运行：换了一套角色（先跑 build_skins.py）后重跑本脚本即可。
可选参数：页面标题。原始文件备份为 index.html.bak（仅在第一次运行时创建）。
"""
import base64
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(".")
HTML = ROOT / "index.html"
BAK = ROOT / "index.html.bak"
OUT = ROOT / "assets" / "mochi"
DEFAULT_TITLE = "MochiTree — Lulu Edition"

EYE_COMMENT = """      // [SPRITE PATCH] 眼睛坐标：全零表示使用原画自带的眼睛，运行时不再叠加瞳孔
"""


def b64(name: str) -> str:
    raw = (OUT / f"{name}.webp").read_bytes()
    return "data:image/webp;base64," + base64.b64encode(raw).decode()


def main():
    src = HTML.read_text(encoding="utf-8")
    if not BAK.exists():
        BAK.write_text(src, encoding="utf-8")

    # 1) 九个转台帧换成小黄人（按 data-turn-idx 对应 frame-N.webp）
    def repl_img(m):
        idx = re.search(r'data-turn-idx="(\d)"', m.group(0))
        if not idx:
            return m.group(0)          # sp-hood 等非转台图，保持原样
        return m.group(1) + b64(f"frame-{idx.group(1)}") + m.group(3)

    src, n = re.subn(r'(<img id="(sp-[a-z0-9-]+)"[^>]*?src=")[^"]*(")', repl_img, src)
    print(f"贴图替换：{n} 处")

    # 2) 眼睛坐标表
    table = json.loads((OUT / "eye_table.json").read_text(encoding="utf-8"))
    lines = [EYE_COMMENT + "      const TURN_EYE_TABLE = ["]
    for i, row in enumerate(table):
        comma = "," if i < len(table) - 1 else ""
        lines.append(f"        {{ angle: {row['angle']}, re: {row['re']}, le: {row['le']} }}{comma}")
    lines.append("      ];")
    new_table = "\n".join(lines)
    src, n = re.subn(r"( *)const TURN_EYE_TABLE = \[.*?\n *\];", new_table, src, flags=re.S)
    print(f"眼睛坐标表：{n} 处")

    # 3) 关掉奶蛙专属的“眯眼笑嘴”（坐标是按麻薯的脸标的）
    if "ENABLE_MOOD_SMILE" not in src:
        src = src.replace(
            "      const CELL_W = 450;",
            "      const ENABLE_MOOD_SMILE = false; // [MINION PATCH] 小黄人没有这套笑嘴坐标\n      const CELL_W = 450;",
            1,
        )
        src = src.replace("if (mood === 'happy' && f >= 6) {", "if (ENABLE_MOOD_SMILE && mood === 'happy' && f >= 6) {", 1)
        print("笑嘴：已关闭")

    # 4) 就近取帧，避免 90 度相邻帧淡入产生重影
    old = """              float idx0 = clamp(floor(uAngleIdx), 0.0, 8.0);
              float idx1 = clamp(idx0 + 1.0, 0.0, 8.0);
              float frac = smoothstep(0.0, 1.0, uAngleIdx - idx0);"""
    new = """              // [MINION PATCH] 三视图只有 3 张，跨角度淡入会重影，改为就近硬切
              float snap = clamp(floor(uAngleIdx + 0.5), 0.0, 8.0);
              float idx0 = snap;
              float idx1 = snap;
              float frac = 0.0;"""
    if old in src:
        src = src.replace(old, new, 1)
        print("取帧方式：改为就近硬切")

    # 5) 釉色：小黄人本身就是黄的，把后三款的重着色压下去，眼皮改成皮肤色
    old_glaze = re.search(r"      const GLAZE_TINTS = \{.*?\n      \};", src, re.S)
    new_glaze = """      const GLAZE_TINTS = {
        // [MINION PATCH] 贴图已是黄色，压低叠加色避免变成抹茶/可可色小黄人
        classic: { color: '#f5e4c3', alpha: 0.06, lid: '#f3d64b' },
        matcha:  { color: '#9ec9a4', alpha: 0.08, lid: '#f3d64b' },
        cocoa:   { color: '#d9ab6c', alpha: 0.07, lid: '#f3d64b' },
        berry:   { color: '#ebaab7', alpha: 0.08, lid: '#f3d64b' }
      };"""
    if old_glaze:
        src = src[: old_glaze.start()] + new_glaze + src[old_glaze.end():]
        print("釉色：已压低")

    # 6) 铭牌标题
    title = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_TITLE
    src, n = re.subn(r"<title>[^<]*</title>", f"<title>{title}</title>", src, count=1)
    print(f"标题：{title}")

    # 7) 九宫格从“角度”改成“款式”：每只玩偶固定抽一张脸，不再按方位换算
    old_ang = """          u.uAngleIdx.value = clamp(angleDeg / 22.5, 0.0, 8.0);
          u.uFlipX.value = dotFRight < 0 ? 1.0 : 0.0;"""
    new_ang = """          // [SKINS PATCH] 九宫格不再是角度，而是九款角色；按序号取脸，不做镜像
          u.uAngleIdx.value = (i % 9);
          u.uFlipX.value = 0.0;"""
    if old_ang in src:
        src = src.replace(old_ang, new_ang, 1)
        print("取脸方式：九宫格 -> 九款皮肤")

    # 8) 树叶：加密 + 保绿压亮（白点太抢戏会让树看不出绿）
    dim_line = "const FOL_DIM = [1.0, 1.0, 1.0, 0.90, 0.90, 0.70];"
    if "FOLIAGE PATCH" not in src:
        src = src.replace("const FOLIAGE_COUNT = 26500;",
                          "const FOLIAGE_COUNT = 40000; // [FOLIAGE PATCH] 加密一档", 1)
        src = src.replace("      const foliageUniforms = {",
                          "      // [FOLIAGE PATCH] 前三个是绿色结构色（不压），后三个是暖色/白色亮点（压下去让绿显出来）\n"
                          f"      {dim_line}\n"
                          "      const foliageUniforms = {", 1)
        for i in range(6):
            src = src.replace(
                f"uPal{i}: {{ value: new THREE.Color(initPal.foliage[{i}]) }},",
                f"uPal{i}: {{ value: new THREE.Color(initPal.foliage[{i}]).multiplyScalar(FOL_DIM[{i}]) }},")
        src = src.replace(
            "pal.foliage.forEach((hex, i) => paletteTargets.foliage[i].set(hex));",
            "pal.foliage.forEach((hex, i) => paletteTargets.foliage[i].set(hex).multiplyScalar(FOL_DIM[i]));", 1)
        print("树叶：40000 粒 + 保绿压亮")
    elif dim_line not in src:
        src = re.sub(r"const FOL_DIM = \[[^\]]*\];", dim_line, src)
        print("树叶：亮度系数已更新")

    # uPal5 是最后一个 uniform（无尾逗号），上面的 for 循环匹配不到，单独补
    if "uPal5: { value: new THREE.Color(initPal.foliage[5]) }" in src:
        src = src.replace(
            "uPal5: { value: new THREE.Color(initPal.foliage[5]) }",
            "uPal5: { value: new THREE.Color(initPal.foliage[5]).multiplyScalar(FOL_DIM[5]) }", 1)
        print("树叶：uPal5（雪白档）已接入压暗")
    if "const FOLIAGE_COUNT = 40000;" in src:
        src = src.replace("const FOLIAGE_COUNT = 40000;", "const FOLIAGE_COUNT = 34000;")
        print("树叶：数量回调至 34000（40k 叠加过曝）")

    # 9) 调色板：把「淡青瓷」那档换成更深的松绿，否则远看是一团珍珠白
    old_pal = "foliage: ['#102e26', '#245245', '#6e9c8d', '#ebd4a7', '#d1886f', '#f7f2e8'],"
    new_pal = "foliage: ['#0a1f19', '#16382b', '#2f6b52', '#e0c894', '#c07a52', '#f2ead6'], // [PALETTE PATCH] 加深松绿"
    if old_pal in src:
        src = src.replace(old_pal, new_pal, 1)
        print("调色板：松烟香槟的绿色已加深")

    HTML.write_text(src, encoding="utf-8")
    print(f"完成，index.html 现在 {HTML.stat().st_size/1024:.0f} KB")


if __name__ == "__main__":
    main()
