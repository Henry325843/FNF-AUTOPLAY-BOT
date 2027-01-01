# FNF AutoPlay

![Python](https://img.shields.io/badge/Python-3.10%20--%203.13-blue)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-lightgrey)
![UI](https://img.shields.io/badge/UI-PyQt6%20%2B%20Fluent%20Widgets-0067C0)
![Mode](https://img.shields.io/badge/Mode-Single--Player%20Only-green)

面向 **Friday Night Funkin'（FNF）及模组** 的 Windows 单机自动按键工具。  
通过解析本地谱面 JSON 与高精度时间轴调度，自动只按玩家音符、过滤人机音符，支持普通音符、长条（Hold）、双轨模组（如 Sabotage）、自定义键位以及 Windows 11 Fluent / Mica / 黑白主题界面。

> **声明**：本项目仅用于单机模式，只读取本地谱面文件并模拟本地键盘输入；不联网、不读写修改游戏内存、不提供联机作弊能力。请勿用于联机或竞技场景。

---

## 目录

- [功能特性](#功能特性)
- [界面与主题](#界面与主题)
- [工作原理](#工作原理)
- [使用前准备](#使用前准备)
- [使用方法](#使用方法)
  - [方式一：使用打包版 exe](#方式一使用打包版-exe)
  - [方式二：从源码运行](#方式二从源码运行)
- [播放流程说明](#播放流程说明)
- [谱面兼容规则](#谱面兼容规则)
- [配置文件](#配置文件)
- [项目结构](#项目结构)
- [打包发布](#打包发布)
- [常见问题](#常见问题)
- [免责声明](#免责声明)

---

## 功能特性

- **本地谱面扫描与解析**
  - 自动扫描 FNF 根目录下的 `mods/`、`assets/data/`、`data/`。
  - 支持手动选择任意谱面 JSON。
  - 解析成功后明确显示歌名、BPM、玩家音符数、已过滤人机数、总音符数、时长和首个音符时间。
- **玩家 / 人机音符过滤**
  - 标准单轨谱面：按 `mustHitSection ^ (noteData >= 4)` 过滤玩家音符。
  - 双轨模组（如 Sabotage）：自动识别 `lanes >= 2`、`format: nmv2`、`arrowSkins`，固定 `0–3` 为玩家、`4–7` 为人机，不受 `mustHitSection` 翻转影响。
  - 界面提供「玩家侧向过滤」切换：标准 / 反转，兼容特殊写法谱面。
- **长条（Hold）音符支持**
  - 读取 `sustain` 时长。
  - 按住时间 = `sustain + 30ms`，并自动限制不超过同轨下一个音符。
- **高精度时间轴调度**
  - 使用 `time.perf_counter()` 计时。
  - 独立调度线程 + 优先队列。
  - Windows `timeBeginPeriod(1)` 提升定时精度。
  - `pydirectinput` 注入 `keyDown / keyUp`。
- **自动化开始流程**
  - 点击「开始」后：准备谱面 → 自动最小化窗口 → 等待 3 秒 → 自动按一次 Enter → 从谱面 `0ms` 开始触发玩家音符。
- **完整播放控制**
  - 开始 / 暂停 / 继续 / 重新开始 / 停止。
- **键位可改，箭头位置固定**
  - 默认键位：左 `A` / 下 `S` / 上 `W` / 右 `D`。
  - 键位可修改并保存；箭头位置自动锁定只读，不允许手动修改。
- **Win11 Fluent UI**
  - 基于 `PyQt6-Fluent-Widgets`。
  - 支持 Win11 浅色 Mica、Win11 深色 Mica、黑白·白底、黑白·黑底。
- **延迟补偿**
  - `-100ms ~ +100ms` 滑块，正值提前按，负值延后按。
- **异常字段兼容**
  - `speed` 为 `"Cam Boom Speed"` 等字符串事件时自动回退默认值。
  - `bpm`、`strumTime`、`sustain` 均使用安全转换。
- **可打包为独立 exe**
  - 支持 PyInstaller 文件夹版 / 单文件版。
  - 支持自定义应用图标。

---

## 界面与主题

- 左侧 Fluent 导航：
  - **运行**：曲目解析与验证、播放控制、进度条、轨道高亮、延迟补偿。
  - **键位与位置**：键位编辑、固定布局只读说明。
  - **外观与目录**：主题切换、游戏目录、歌曲关键词。
- 主题：
  - Win11 浅色 Mica
  - Win11 深色 Mica
  - 黑白 · 白底
  - 黑白 · 黑底

---

## 工作原理

1. **谱面解析**：读取本地 JSON，按标准规则或双轨模组规则筛出玩家音符，并解析 `strumTime` 与 `sustain`。
2. **时间轴调度**：以发送 Enter 的时刻为 `0ms` 起点，使用高精度线程按每个音符的 `strumTime` 触发 `keyDown / keyUp`。
3. **长条处理**：对 `sustain > 0` 的音符保持按键，直到 `sustain + 30ms` 且不超过同轨下一个音符。
4. **输入注入**：通过 `pydirectinput` 向当前焦点游戏窗口发送键盘事件。
5. **界面反馈**：实时显示运行状态、歌曲位置、下一音符时间、FPS 和四轨当前状态。

---

## 使用前准备

### 游戏侧

1. 使用 **窗口化** 或 **无边框窗口** 模式运行 FNF，避免独占全屏拦截模拟输入。
2. 单机歌曲界面保持在当前焦点窗口。
3. 如果 FNF 以管理员身份运行，本工具也需要以管理员身份运行。
4. 确认游戏内键位与工具键位一致，或提前在工具中修改键位。

### 系统侧

- Windows 10 / 11
- 源码运行需要 Python 3.10 – 3.13（安装时勾选 `Add Python to PATH`）
- 打包版不需要单独安装 Python

---

## 使用方法

### 方式一：使用打包版 exe

1. 下载发布包并解压，保留整个文件夹：

   ```text
   FNF-AutoPlay\
   ├── FNF-AutoPlay.exe
   └── _internal\
   ```

   不要只单独复制 exe。

2. 双击 `FNF-AutoPlay.exe`，同意管理员权限请求（UAC）。

3. 打开 FNF，进入单机歌曲准备界面。

4. 在工具中打开 **「外观与目录」**：
   - 填写 **游戏目录**，例如 `D:\Games\FNF_Psych`。
   - 可选填写 **歌曲名关键词**，例如 `sabotage`。
   - 选择主题。

5. 回到 **「运行」** 页：
   - 点击 **「扫描曲目」**，在下拉框选择谱面；
   - 或点击 **「手动选择 JSON」** 直接选择谱面文件。

6. 看到类似信息表示解析成功：

   ```text
   ✅ 解析成功：Sabotage（标准过滤）
   玩家音符 xxx · 已过滤人机 xxx · 原始总数 xxx
   BPM 170 · 时长 xx.xs · 首个音符 xxxxms
   ```

7. 打开 **「键位与位置」**：
   - 确认键位与游戏一致；
   - 可修改并点击「保存键位」；
   - 箭头位置为自动锁定只读。

8. 切回游戏，停在歌曲准备开始的界面，再切回工具点击 **「开始」**：
   - 工具自动最小化；
   - 等待 3 秒；
   - 自动按一次 Enter；
   - 从谱面 `0ms` 开始按玩家音符触发。

9. 播放过程中可使用：
   - **暂停**：冻结时间轴并松键；
   - **继续**：从暂停位置继续；
   - **重新开始**：从 `0ms` 重新开始；
   - **停止**：结束并回到空闲。

10. 如果判定整体偏早或偏晚，调节 **延迟补偿** 滑块后重新开始。

---

### 方式二：从源码运行

#### 1. 克隆仓库并打开

```powershell
git clone <your-repo-url>
cd fnf_visual_bot
```

用 VSCode 打开项目目录。

#### 2. 创建虚拟环境

```powershell
python -m venv venv
```

如果 PowerShell 禁止运行激活脚本，先执行：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

然后激活：

```powershell
.\venv\Scripts\Activate.ps1
```

激活成功后终端提示符前会出现 `(venv)`。

#### 3. 安装依赖

```powershell
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

或者手动安装：

```powershell
pip install numpy pydirectinput PyQt6 PyQt6-Fluent-Widgets -i https://pypi.tuna.tsinghua.edu.cn/simple
```

`requirements.txt` 示例：

```txt
numpy
pydirectinput
PyQt6
PyQt6-Fluent-Widgets
```

#### 4. 启动

```powershell
python main.py
```

后续操作流程与「方式一」相同。

---

## 播放流程说明

1. 解析谱面并验证玩家音符数量。
2. 点击「开始」后，工具自动最小化。
3. 等待 3 秒，给游戏窗口留出切回时间。
4. 自动发送一次 `Enter`，触发游戏开始歌曲。
5. 以发送 Enter 的时刻作为谱面 `0ms` 起点。
6. 按每个玩家音符的 `strumTime` 调度 `keyDown / keyUp`。
7. 长条音符按 `sustain + 30ms` 保持，并自动避开同轨下一个音符。
8. 暂停、继续、重新开始、停止均通过高精度调度器同步清空或重建事件队列。

---

## 谱面兼容规则

### 标准单轨 FNF 谱面

```text
is_player = mustHitSection ^ (noteData >= 4)
```

- `mustHitSection: true` 且 `noteData 0–3`：玩家
- `mustHitSection: false` 且 `noteData 4–7`：玩家
- 若特殊谱面写反，可在首页切换「玩家侧向过滤」为反转。

### 双轨模组谱面（如 Sabotage）

触发条件：

- `song.lanes >= 2`
- `song.format == "nmv2"`
- `song.arrowSkins` 长度 >= 2

过滤规则：

```text
noteData 0–3 → 玩家音符
noteData 4–7 → 人机音符
```

`mustHitSection` 仅影响镜头与演出，不翻转玩家 / 人机轨道。

### 长条音符

- 读取 `sectionNotes` 第三项 `sustain`。
- 按住时长 = `sustain + 30ms`。
- 若同轨下一个音符间隔过近，自动截断。

### 异常字段

- `speed` 为字符串（如 `"Cam Boom Speed"`）时自动回退 `2.0`。
- `bpm`、`strumTime`、`sustain` 均使用安全转换。
- 读取 JSON 兼容 `utf-8-sig`、`utf-8`、`gbk`、`latin-1`。

---

## 配置文件

运行后自动生成：

```text
%USERPROFILE%\.fnf_visual_bot\settings.json
```

示例：

```json
{
  "keymap": {
    "left": "a",
    "down": "s",
    "up": "w",
    "right": "d"
  },
  "latency_ms": 0,
  "invert_side": false,
  "game_dir": "",
  "song_name": "",
  "chart_path": "",
  "theme": "glass_light"
}
```

字段说明：

| 字段 | 说明 |
|---|---|
| `keymap` | 四轨键位 |
| `latency_ms` | 延迟补偿，正值提前按，负值延后按 |
| `invert_side` | 是否反转玩家 / 人机过滤 |
| `game_dir` | FNF 游戏根目录 |
| `song_name` | 歌曲关键词 |
| `chart_path` | 当前谱面 JSON 路径 |
| `theme` | `glass_light` / `glass_dark` / `mono_light` / `mono_dark` |

---

## 项目结构

```text
fnf_visual_bot/
├── main.py                  # 程序入口
├── config/
│   ├── __init__.py
│   └── settings.py          # 配置读写
├── timing/
│   ├── __init__.py
│   └── chart.py             # 谱面扫描、解析与玩家/人机过滤
├── bot/
│   ├── __init__.py
│   └── engine.py            # 输入注入、高精度调度、播放控制
├── ui/
│   ├── __init__.py
│   └── main_window.py       # Win11 Fluent UI
├── assets/
│   └── app.ico              # 应用图标
├── requirements.txt
└── README.md
```

---

## 打包发布

### 1. 安装 PyInstaller

```powershell
pip install pyinstaller -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### 2. 准备应用图标

将图标放到：

```text
assets\app.ico
```

如果只有 PNG，可转换为多尺寸 ico：

```powershell
pip install pillow -i https://pypi.tuna.tsinghua.edu.cn/simple
python -c "from PIL import Image; img=Image.open('assets/logo.png').convert('RGBA'); img.save('assets/app.ico', format='ICO', sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])"
```

### 3. 打包文件夹版（推荐）

```powershell
pyinstaller --noconfirm --clean --onedir --windowed --uac-admin --name FNF-AutoPlay --icon assets\app.ico --add-data "assets;assets" --collect-all qfluentwidgets --collect-all pydirectinput --hidden-import PyQt6.QtSvg --hidden-import PyQt6.QtSvgWidgets main.py
```

输出：

```text
dist\FNF-AutoPlay\FNF-AutoPlay.exe
dist\FNF-AutoPlay\_internal\
```

发布压缩包时打包整个 `dist\FNF-AutoPlay\` 文件夹。

### 4. 打包单文件版（可选）

```powershell
pyinstaller --noconfirm --clean --onefile --windowed --uac-admin --name FNF-AutoPlay --icon assets\app.ico --add-data "assets;assets" --collect-all qfluentwidgets --collect-all pydirectinput --hidden-import PyQt6.QtSvg --hidden-import PyQt6.QtSvgWidgets main.py
```

输出：

```text
dist\FNF-AutoPlay.exe
```

### 5. 设置窗口与任务栏图标

`main.py` 示例：

```python
import sys
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from ui.main_window import MainWindow


def resource_path(rel: str) -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return str(Path(base) / rel)
    return str(Path(__file__).resolve().parent / rel)


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("FNF AutoPlay")

    icon_path = resource_path("assets/app.ico")
    if Path(icon_path).exists():
        app.setWindowIcon(QIcon(icon_path))

    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
```

---

## 常见问题

### 1. 解析报错 `could not convert string to float: 'Cam Boom Speed'`

已修复。`speed` 等字段使用安全转换，非数字会回退默认值。

### 2. 玩家和人机一起按

检查：

- 是否使用最新版 `timing/chart.py`；
- 首页「玩家侧向过滤」是否误设为反转；
- 解析信息里的「玩家音符 / 已过滤人机」数量是否合理。

### 3. 长条按不住或提前松

当前版本按 `sustain + 30ms` 保持，并限制不超过同轨下一个音符。  
如果模组判定特别严格，可微调延迟补偿，并确认游戏窗口保持焦点。

### 4. 谱面显示 0 个玩家音符

- 确认选择的是对应歌曲、对应难度的谱面 JSON；
- 尝试切换「玩家侧向过滤」；
- 双轨模组需包含 `lanes`、`format: nmv2` 或 `arrowSkins` 等字段。

### 5. 点开始后游戏没反应

依次检查：

1. 游戏窗口是否为当前焦点；
2. 游戏是否为窗口化 / 无边框窗口；
3. 游戏是否以管理员运行，工具是否同样有管理员权限；
4. 游戏内键位是否与工具一致；
5. 歌曲准备界面是否可以由 Enter 开始。

### 6. 最小化 3 秒后 Enter 没开始歌曲

不同模组的开始按键可能不是 Enter，或需要额外确认。  
可先确认游戏停在 Enter 能正常开始的界面；如模组需要其他键，可修改游戏键位或扩展脚本中的 Enter 键。

### 7. 打包版双击闪退

- 确认没有只复制 exe，`_internal` 必须与 exe 同目录；
- 用带控制台的调试命令查看报错：

```powershell
pyinstaller --noconfirm --clean --onedir --uac-admin --name FNF-AutoPlay-Debug --collect-all qfluentwidgets --collect-all pydirectinput --hidden-import PyQt6.QtSvg --hidden-import PyQt6.QtSvgWidgets main.py
```

### 8. 打包报错 `Unable to find assets when adding binary and data files`

项目根目录缺少 `assets` 文件夹或 `assets\app.ico`。  
先创建并放入 ico，或者临时去掉 `--icon` 与 `--add-data` 参数打包。

### 9. 杀毒软件误报

PyInstaller 打包程序可能被部分杀毒软件误报，添加信任或白名单即可。

---

## 免责声明

- 本项目仅用于单机模式下的本地自动化测试与学习。
- 不联网、不修改游戏内存或文件、不提供联机作弊功能。
- 请勿将本工具用于任何联机模式、竞技场景或违反游戏条款的用途。
- 使用本工具产生的任何后果由使用者自行承担。
