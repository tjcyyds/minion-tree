# MochiTree · Minion Edition

一棵挂着 64 只小黄人的 3D 互动圣诞树。单文件 HTML，打开就是极光穹顶、黑曜镜面湖与满树玻璃彩球。

> 本项目是 [xjsbx8/mochi-tree](https://github.com/xjsbx8/mochi-tree)（MIT）的二次改造版本：
> 把原作的「麻薯青蛙」换成 9 款小黄人形象，并改成"九宫格 = 九款皮肤"的取脸方式。

![预览](docs/cover.jpg)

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

## 改造说明

九宫格里原来放的是同一只青蛙的 9 个转角（0° 背面 → 180° 正面），本项目改为**9 款不同角色**，每只玩偶按序号固定取一张脸：

```js
u.uAngleIdx.value = (i % 9);   // 原来：angleDeg / 22.5
u.uFlipX.value = 0.0;          // 不再镜像
```

配套脚本（`tools/`，Python 3 + Pillow + numpy）：

| 脚本 | 作用 |
|---|---|
| `build_skins.py` | 把 `assets/mochi/skins/*.png` 处理成 450×460 的九宫格帧 + 眼表 |
| `patch_minion.py` | 把帧、眼表、配色、叶片参数写回 `index.html`（可重复执行） |
| `build_frames.py` | 按角度命名的多角度素材 → 9 帧转台（想做「会转身」的版本用这个） |
| `eyes.py` | 镜片检测实验代码，暂未启用 |

角色身高差配在 `assets/mochi/skins/scales.json`（0.88–1.12），改完重跑两个脚本即可。

## 技术

three.js r128 · Canvas 2D 转台图集 · 自定义 GLSL · Web Audio · MediaPipe Hands

软件体形变、悬垂摆动、粒子系统均来自原作者；本版只改了贴图、取脸方式与树体配色。

## 致谢与许可

- 原始项目：[xjsbx8/mochi-tree](https://github.com/xjsbx8/mochi-tree)，MIT License，版权归原作者
- 本改造版同样以 **MIT** 发布，保留原 `LICENSE` 与版权声明

**关于美术素材**：树上的小黄人形象版权归 Universal Pictures / Illumination 所有，素材取自公开网络，仅用于个人非商业的节日娱乐。仓库里的代码是 MIT，但**这些角色图片不在 MIT 授权范围内**，请勿商用。若版权方要求，会立即移除相关素材。

## License

MIT（代码部分）
