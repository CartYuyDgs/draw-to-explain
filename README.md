# draw-to-explain

把知识点画成可编辑、可校验的中文二维图解动画。

[![多趣漫画 30 秒示例：DNS 为什么不用每次都问？](examples/cover.jpg)](https://raw.githubusercontent.com/CartYuyDgs/draw-to-explain/main/examples/dns.mp4)

**示例**：多趣漫画《DNS 为什么不用每次都问？》，约 30 秒，中文旁白与烧录字幕。[观看或下载 MP4](https://raw.githubusercontent.com/CartYuyDgs/draw-to-explain/main/examples/dns.mp4) · [编辑示例分镜](templates/N01.json)

这是一个 Codex skill，也提供独立 CLI。适合计算机原理、网络协议、设计模式、儿童数学和说文解字等知识讲解；不是剧情角色动画工具，渲染不需要 Blender。

## 安装

需要 Python 3.10+、`ffmpeg`/`ffprobe`（含 `libx264`）和支持中文的字体。

```bash
mkdir -p ~/.codex/skills
git clone https://github.com/CartYuyDgs/draw-to-explain.git ~/.codex/skills/draw-to-explain
cd ~/.codex/skills/draw-to-explain
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

macOS 可用 `brew install ffmpeg`，默认字体为冬青黑体。其他系统请自行安装 FFmpeg，并指定中文字体：

```bash
export EXPLAIN_FONT=/path/to/chinese-font.ttf
```

## 30 秒离线渲染

左上角默认署名为“多趣漫画”。可在渲染前运行 `export EXPLAIN_BRAND="我的栏目"` 更换署名。

下面从空目录创建 DNS 示例，校验、预览并导出无声画面。`PROJECT` 和两个 `--out` 目录都必须尚不存在。

```bash
PY="$HOME/.codex/skills/draw-to-explain/.venv/bin/python"
TOOL="$HOME/.codex/skills/draw-to-explain/scripts/explain.py"
PROJECT="$HOME/draw-demos/dns"

"$PY" "$TOOL" init N01 "$PROJECT"
"$PY" "$TOOL" check "$PROJECT/storyboard.json"
"$PY" "$TOOL" preview "$PROJECT/storyboard.json" --out "$PROJECT/preview"
"$PY" "$TOOL" render "$PROJECT/storyboard.json" --mode silent --out "$PROJECT/silent"
```

输出包括 `preview/preview.jpg`、`silent/picture.mp4` 和可继续编辑的 `storyboard.json`。修改分镜后请换新的输出目录，保留旧版本。制作 5～8 分钟正片时，给 `check` 加 `--full`；只检查一个镜头可加 `--scene lookup`。

## 配音模式

`silent` 只依赖本仓库。`post`、`auto`、`mix` 还需要安装 [story-to-animation](https://github.com/CartYuyDgs/story-to-animation)，或用 `STORY_TOOL` 指向它的 `scripts/story.py`。

| 模式 | 用途 |
| --- | --- |
| `silent` | 纯画面和基础制作文件，不需要额外 skill |
| `post` | 默认模式；生成待配音成片、音效、SRT 和台本 |
| `auto` | 本地配音和混音；默认 Qwen3-TTS，也可在分镜中设 `engine` 为 `say` |
| `mix` | 回填录音；必须加 `--recording /abs/path/voice.wav`，干声从零秒对齐 |

Qwen3-TTS 模型和运行环境需自行准备，不随仓库分发。常规导出的 `final.mp4` 使用可开关软字幕；首页示例为便于直接观看使用烧录字幕。

## 模板与单笔规则

| 模板 | 主题 | 时长 |
| --- | --- | --- |
| [N01](templates/N01.json) | DNS 为什么不用每次都问？ | 30 秒 |
| [C01](templates/C01.json) | 0101 是几？ | 20 秒 |
| [D01](templates/D01.json) | 只换算价，通知不变 | 20 秒 |
| [M01](templates/M01.json) | 哪排积木更多？ | 20 秒 |
| [H01](templates/H01.json) | 两木成林 | 20 秒 |

默认强制单笔书写：同一帧最多一支笔；先写最上面一行，行内从左到右，再换到下一行左端；换行抬笔，不画跨行连线。消息箭头按实际方向运动。分镜格式见 [references/format.md](references/format.md)。

渲染离线运行。请不要把模型、录音、凭据或私人素材提交到仓库。

## 测试与许可

```bash
.venv/bin/python -B -m unittest discover -s tests
```

[MIT License](LICENSE)
