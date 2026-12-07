# MochiTree · 圣诞树改造版

一棵挂着 64 只角色的 3D 互动圣诞树。单文件 HTML，打开就是极光穹顶、黑曜镜面湖与满树玻璃彩球。

> 本项目是 [xjsbx8/mochi-tree](https://github.com/xjsbx8/mochi-tree)（MIT）的二次改造版本：
> 把原作的「麻薯青蛙」换成自定义角色，并改成"九宫格 = 九款皮肤"的取脸方式。

现有两套角色，同一套玩法：

| 版本 | 角色 | 入口 |
|---|---|---|
| **噜噜版**（当前主页） | 水豚噜噜 9 款冬日造型 | `/` → `index.html` |
| **小黄人版** | 9 款小黄人 | `/minion/` → `minion/index.html` |

## 玩法

- **拖动**画面转视角，**滚轮**缩放；点挂件会陷下去，按住可以拎起来
- 左侧六枚色板实时换装，左下角铭牌显示当前配色与摆幅
- 底部工具条：挤一只 / 十连、心形、镜湖、星云、星环、多米诺人浪、派对模式
- 右上角相机图标可**上传自己的照片**挂到树上，也可以导出海报
- 手势：接 MediaPipe，摄像头挥手控制树的形态与视角（需 HTTPS 或 localhost）

## 运行

**方式一（推荐）**：双击 `start.bat`，会自动起本地服务并用 Edge 打开
**方式二**：

```bash
python -m http.server 8080
# 打开 http://127.0.0.1:8080
```

不要直接双击 `index.html`：`file://` 下摄像头手势会被浏览器拦截。

首次加载需联网取 three.js r128、MediaPipe Hands、canvas-confetti 三个 CDN 资源。

## 换角色：三步

整套流程是参数化的，换任意一套角色只需放图 + 跑两个脚本。

**1. 准备素材**

九宫格角色表（3×3，纯白底、无文字无网格线最佳），或 9 张独立透明 PNG。

九宫格直接拆分：

```bash
python tools/split_sheet.py 九宫格.png assets/mochi/skins-lulu
```

**2. 配身高差**

编辑 `assets/mochi/skins-lulu/scales.json`，键是文件名、值是缩放（建议 0.88–1.12）：

```json
{ "s1.png": 1.06, "s2.png": 0.90, "s7.png": 0.88 }
```

脚本会按最大缩放反算基准高度，保证最高的那只也装得进 450×460 画布。

**3. 生成并写回**

```bash
python tools/build_skins.py assets/mochi/skins-lulu
python tools/patch_minion.py "MochiTree — Lulu Edition"
```

两个脚本都可重复执行，改图后重跑即可。浏览器刷新就能看到。

### 脚本清单

| 脚本 | 作用 |
|---|---|
| `split_sheet.py` | 3×3 九宫格 → 9 张独立透明立绘 |
| `build_skins.py` | `skins*/` 里的立绘 → 450×460 九宫格帧 + 眼表 |
| `patch_minion.py` | 帧、眼表、配色、叶片参数写回 `index.html`（幂等） |
| `build_frames.py` | 按角度命名的多角度素材 → 9 帧转台（想做「会转身」的版本用这个） |
| `eyes.py` | 镜片检测实验代码，暂未启用 |

## 改造说明

### 九宫格语义：从「角度」改成「款式」

原作的九宫格是同一只青蛙的 9 个转角（0° 背面 → 180° 正面），按相机方位插值取帧。本版改为**9 款不同角色**，每只玩偶按序号固定取一张脸：

```js
u.uAngleIdx.value = (i % 9);   // 原来：angleDeg / 22.5
u.uFlipX.value = 0.0;          // 不再镜像
```

配套把着色器里的跨帧淡入改成硬切，否则相邻款式会互相重影：

```glsl
float snap = clamp(floor(uAngleIdx + 0.5), 0.0, 8.0);
float idx0 = snap, idx1 = snap, frac = 0.0;
```

### 眼睛

原作的瞳孔是运行时用 Canvas 叠在镜片上的，坐标写死在 `TURN_EYE_TABLE`（按原作麻薯的脸标定）。换成有自己眼睛的角色后对不上，所以整表置零，直接用原画自带的眼睛，同时关掉奶蛙专属的「眯眼笑嘴」：

```js
const ENABLE_MOOD_SMILE = false;
```

### 树体粒子

`FOLIAGE_COUNT` 从原作的 26500 提到 34000（再高就因加色混合过曝）。着色器里 `aRole` 分 6 档：

| role | 用途 | 调色板下标 |
|---|---|---|
| 0 | 内层枝影 | `foliage[0]` |
| 1 | 中层祖母绿 | `foliage[1]` |
| 2 | 外缘针尖 | `foliage[2]` |
| 3 | 香槟灯点 | `foliage[3]` |
| 4 | 暖色点缀 | `foliage[4]` |
| 5 | 雪霜珠光 | `foliage[5]` |

`FOL_DIM` 用来单独压暗后三档暖色/白色，让绿显出来。注意 `uPal5` 是最后一个 uniform、没有尾逗号，批量替换时容易漏掉。

## 技术

three.js r128 · Canvas 2D 转台图集 · 自定义 GLSL · Web Audio · MediaPipe Hands

软件体形变、悬垂摆动、粒子系统均来自原作者；本版只改了贴图、取脸方式与树体配色。

## 致谢与许可

- 原始项目：[xjsbx8/mochi-tree](https://github.com/xjsbx8/mochi-tree)，MIT License，版权归原作者
- 本改造版同样以 **MIT** 发布，保留原 `LICENSE` 与版权声明

**关于美术素材**：

- 小黄人形象版权归 Universal Pictures / Illumination 所有
- 水豚噜噜形象版权归铁罐（北京）文化传媒有限公司所有

两套角色素材仅用于个人非商业的节日娱乐。仓库里的**代码**是 MIT，但**角色图片不在 MIT 授权范围内**，请勿商用。若版权方要求，会立即移除相关素材。

## License

MIT（代码部分）
