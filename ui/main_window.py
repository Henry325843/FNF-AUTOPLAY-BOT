from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    ComboBox,
    FluentIcon as FIF,
    FluentWindow,
    InfoBar,
    InfoBarPosition,
    LineEdit,
    NavigationItemPosition,
    PrimaryPushButton,
    ProgressBar,
    PushButton,
    SimpleCardWidget,
    Slider,
    StrongBodyLabel,
    SubtitleLabel,
    Theme,
    TitleLabel,
    setTheme,
    setThemeColor,
)

from bot.engine import BotThread
from config.settings import ConfigManager
from timing.chart import load_chart, scan_charts

LANES = ["left", "down", "up", "right"]
LANE_NAMES = {"left": "左", "down": "下", "up": "上", "right": "右"}
THEME_ORDER = ["glass_light", "glass_dark", "mono_light", "mono_dark"]
THEME_LABELS = ["Win11 浅色 Mica", "Win11 深色 Mica", "黑白 · 白底", "黑白 · 黑底"]


class HomePage(QWidget):
    def __init__(self, window: "MainWindow", parent=None):
        super().__init__(parent)
        self.window = window
        self.setObjectName("homePage")

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(14)

        root.addWidget(TitleLabel("FNF AutoPlay"))
        root.addWidget(
            CaptionLabel("严格只按玩家音符；点开始后自动最小化 → 等 3 秒 → 按回车并从头触发")
        )

        chart_card = SimpleCardWidget()
        cl = QVBoxLayout(chart_card)
        cl.setContentsMargins(20, 16, 20, 16)
        cl.setSpacing(8)
        cl.addWidget(SubtitleLabel("曲目解析与验证"))

        row = QHBoxLayout()
        self.chart_combo = ComboBox()
        self.chart_combo.setMinimumWidth(340)
        self.chart_combo.currentIndexChanged.connect(self._on_chart_selected)
        row.addWidget(self.chart_combo, 1)

        self.scan_btn = PushButton()
        self.scan_btn.setText("扫描曲目")
        self.scan_btn.setIcon(FIF.SEARCH)
        self.scan_btn.clicked.connect(window.scan_charts)
        row.addWidget(self.scan_btn)

        self.pick_btn = PushButton()
        self.pick_btn.setText("手动选择 JSON")
        self.pick_btn.setIcon(FIF.FOLDER)
        self.pick_btn.clicked.connect(window.pick_chart)
        row.addWidget(self.pick_btn)
        cl.addLayout(row)

        side_row = QHBoxLayout()
        side_row.addWidget(BodyLabel("玩家侧向过滤"))
        self.side_combo = ComboBox()
        self.side_combo.addItems([
            "标准（mustHitSection 异或，推荐）",
            "反转（仅当该谱面玩家/人机写反时使用）",
        ])
        self.side_combo.setCurrentIndex(1 if window.config.get("invert_side", False) else 0)
        self.side_combo.currentIndexChanged.connect(self._on_side_changed)
        side_row.addWidget(self.side_combo)
        side_row.addStretch()
        cl.addLayout(side_row)

        self.chart_info = CaptionLabel("尚未选择谱面。先设置游戏目录并扫描，或手动选择谱面 JSON。")
        self.chart_info.setWordWrap(True)
        cl.addWidget(self.chart_info)
        root.addWidget(chart_card)

        play_card = SimpleCardWidget()
        pl = QVBoxLayout(play_card)
        pl.setContentsMargins(20, 16, 20, 16)
        pl.setSpacing(10)

        top = QHBoxLayout()
        self.state_label = StrongBodyLabel("已停止")
        top.addWidget(self.state_label)
        top.addStretch()
        self.fps_label = CaptionLabel("FPS: -")
        top.addWidget(self.fps_label)
        pl.addLayout(top)

        self.pos_label = CaptionLabel("歌曲位置：0 ms / 0 ms · 下一音符：-")
        pl.addWidget(self.pos_label)

        self.progress = ProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setValue(0)
        pl.addWidget(self.progress)

        btns = QHBoxLayout()
        self.start_btn = PrimaryPushButton()
        self.start_btn.setText("开始")
        self.start_btn.setIcon(FIF.PLAY)
        self.start_btn.clicked.connect(window.start_from_zero)

        self.pause_btn = PushButton()
        self.pause_btn.setText("暂停")
        self.pause_btn.setIcon(FIF.PAUSE)
        self.pause_btn.setEnabled(False)
        self.pause_btn.clicked.connect(window.pause_playback)

        self.resume_btn = PushButton()
        self.resume_btn.setText("继续")
        self.resume_btn.setIcon(FIF.PLAY)
        self.resume_btn.setEnabled(False)
        self.resume_btn.clicked.connect(window.resume_playback)

        self.restart_btn = PushButton()
        self.restart_btn.setText("重新开始")
        self.restart_btn.setIcon(FIF.SYNC)
        self.restart_btn.setEnabled(False)
        self.restart_btn.clicked.connect(window.restart_playback)

        self.stop_btn = PushButton()
        self.stop_btn.setText("停止")
        self.stop_btn.setIcon(FIF.CLOSE)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(window.stop_playback)

        btns.addWidget(self.start_btn)
        btns.addWidget(self.pause_btn)
        btns.addWidget(self.resume_btn)
        btns.addWidget(self.restart_btn)
        btns.addWidget(self.stop_btn)
        btns.addStretch()
        pl.addLayout(btns)
        root.addWidget(play_card)

        detect_card = SimpleCardWidget()
        dl = QVBoxLayout(detect_card)
        dl.setContentsMargins(20, 16, 20, 16)
        dl.setSpacing(10)
        dl.addWidget(SubtitleLabel("轨道当前玩家音符状态"))

        lane_row = QHBoxLayout()
        lane_row.setSpacing(10)
        self.lane_labels = {}
        for lane in LANES:
            lbl = QLabel()
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setMinimumHeight(42)
            lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self.lane_labels[lane] = lbl
            lane_row.addWidget(lbl)
        dl.addLayout(lane_row)
        root.addWidget(detect_card)

        lat_card = SimpleCardWidget()
        latl = QVBoxLayout(lat_card)
        latl.setContentsMargins(20, 16, 20, 16)
        latl.setSpacing(8)
        h = QHBoxLayout()
        h.addWidget(SubtitleLabel("延迟补偿（正值提前按，负值延后按）"))
        h.addStretch()
        self.latency_label = CaptionLabel("0 ms")
        h.addWidget(self.latency_label)
        latl.addLayout(h)

        self.latency_slider = Slider(Qt.Orientation.Horizontal)
        self.latency_slider.setRange(-100, 100)
        self.latency_slider.setValue(int(window.config.get("latency_ms", 0)))
        self.latency_slider.valueChanged.connect(self._on_latency)
        latl.addWidget(self.latency_slider)
        self.latency_label.setText(f"{self.latency_slider.value()} ms")
        root.addWidget(lat_card)
        root.addStretch()

        self.refresh_indicators({l: False for l in LANES}, window.current_theme)

    def _on_latency(self, v):
        self.latency_label.setText(f"{v} ms")
        self.window.config.set("latency_ms", int(v))
        if self.window.bot:
            self.window.bot.update_settings(self.window.config.config)

    def _on_side_changed(self, idx):
        invert = idx == 1
        self.window.config.set("invert_side", invert)
        self.window.config.save()
        if self.window.bot:
            self.window.bot.update_settings(self.window.config.config)
        self.window.reload_current_chart()
        InfoBar.success(
            title="已切换玩家侧向",
            content="已使用反转过滤并重新解析。" if invert else "已使用标准过滤并重新解析。",
            duration=1800,
            position=InfoBarPosition.TOP_RIGHT,
            parent=self.window,
        )

    def _on_chart_selected(self, idx):
        data = self.chart_combo.itemData(idx)
        if data:
            self.window.config.set("chart_path", data["path"])
            self.window.config.set("song_name", data["song_name"])
            self.window.apply_chart_info(data)

    def refresh_indicators(self, detected, theme_key):
        keymap = self.window.config.get("keymap", {})
        for lane in LANES:
            lbl = self.lane_labels.get(lane)
            if not lbl:
                continue
            active = bool(detected.get(lane, False))
            k = keymap.get(lane, "")
            lbl.setText(f"{LANE_NAMES[lane]} [{k.upper() if k else '-'}]")
            if theme_key == "mono_light":
                bg, fg = ("#000000", "#FFFFFF") if active else ("rgba(0,0,0,0.06)", "#000000")
            elif theme_key == "mono_dark":
                bg, fg = ("#FFFFFF", "#000000") if active else ("rgba(255,255,255,0.10)", "#FFFFFF")
            elif theme_key == "glass_dark":
                bg, fg = ("#4CC2FF", "#000000") if active else ("rgba(255,255,255,0.08)", "#FFFFFF")
            else:
                bg, fg = ("#107C10", "#FFFFFF") if active else ("rgba(0,0,0,0.06)", "#000000")
            lbl.setStyleSheet(
                f"QLabel {{ background: {bg}; color: {fg}; border-radius: 8px; "
                f"padding: 6px 10px; font-weight: 600; }}"
            )


class KeysPage(QWidget):
    def __init__(self, window: "MainWindow", parent=None):
        super().__init__(parent)
        self.window = window
        self.setObjectName("keysPage")

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(14)

        root.addWidget(TitleLabel("键位与固定位置"))
        root.addWidget(CaptionLabel("键位可以修改；箭头位置固定只读，不允许修改。"))

        key_card = SimpleCardWidget()
        kl = QVBoxLayout(key_card)
        kl.setContentsMargins(20, 16, 20, 16)
        kl.setSpacing(10)
        kl.addWidget(SubtitleLabel("键位配置（可修改）"))

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        self.key_edits = {}
        keymap = self.window.config.get("keymap", {})
        for i, lane in enumerate(LANES):
            grid.addWidget(BodyLabel(LANE_NAMES[lane] + "键"), i // 2, (i % 2) * 2)
            e = LineEdit()
            e.setText(keymap.get(lane, ""))
            e.setPlaceholderText("输入按键，如 a")
            e.textChanged.connect(self._on_key_changed)
            self.key_edits[lane] = e
            grid.addWidget(e, i // 2, (i % 2) * 2 + 1)
        kl.addLayout(grid)

        row = QHBoxLayout()
        row.addStretch()
        save_btn = PrimaryPushButton()
        save_btn.setText("保存键位")
        save_btn.setIcon(FIF.SAVE)
        save_btn.clicked.connect(self._on_save)
        row.addWidget(save_btn)
        kl.addLayout(row)
        root.addWidget(key_card)

        lock_card = SimpleCardWidget()
        ll = QVBoxLayout(lock_card)
        ll.setContentsMargins(20, 16, 20, 16)
        ll.setSpacing(8)
        ll.addWidget(SubtitleLabel("箭头位置（固定 · 只读）"))
        info = CaptionLabel(
            "固定布局：右侧玩家轨 · 顶部接收器 · 音符向上飞\n"
            "谱面只取玩家侧音符，人机音符不会触发按键。"
        )
        info.setWordWrap(True)
        ll.addWidget(info)
        root.addWidget(lock_card)
        root.addStretch()

    def _on_key_changed(self):
        self.window.config.set("keymap", {
            lane: e.text().strip() for lane, e in self.key_edits.items()
        })
        if self.window.bot:
            self.window.bot.update_settings(self.window.config.config)
        self.window.home_page.refresh_indicators(
            self.window.last_detected, self.window.current_theme
        )

    def _on_save(self):
        self.window.config.save()
        InfoBar.success(
            title="已保存", content="键位已保存",
            duration=1500, position=InfoBarPosition.TOP_RIGHT, parent=self.window
        )


class SettingsPage(QWidget):
    def __init__(self, window: "MainWindow", parent=None):
        super().__init__(parent)
        self.window = window
        self.setObjectName("settingsPage")

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(14)

        root.addWidget(TitleLabel("外观与曲目目录"))

        theme_card = SimpleCardWidget()
        tl = QVBoxLayout(theme_card)
        tl.setContentsMargins(20, 16, 20, 16)
        tl.setSpacing(10)
        tl.addWidget(SubtitleLabel("外观主题"))
        self.theme_combo = ComboBox()
        self.theme_combo.addItems(THEME_LABELS)
        self.theme_combo.setCurrentIndex(THEME_ORDER.index(window.current_theme))
        self.theme_combo.currentIndexChanged.connect(self._on_theme)
        tl.addWidget(self.theme_combo)
        root.addWidget(theme_card)

        src_card = SimpleCardWidget()
        sl = QVBoxLayout(src_card)
        sl.setContentsMargins(20, 16, 20, 16)
        sl.setSpacing(10)
        sl.addWidget(SubtitleLabel("曲目扫描设置"))

        sl.addWidget(BodyLabel("游戏目录"))
        self.game_dir_edit = LineEdit()
        self.game_dir_edit.setText(self.window.config.get("game_dir", ""))
        self.game_dir_edit.setPlaceholderText(r"例如 D:\Games\FNF_Psych")
        self.game_dir_edit.textChanged.connect(
            lambda t: self.window.config.set("game_dir", t.strip())
        )
        sl.addWidget(self.game_dir_edit)

        sl.addWidget(BodyLabel("歌曲名关键词（可选）"))
        self.song_edit = LineEdit()
        self.song_edit.setText(self.window.config.get("song_name", ""))
        self.song_edit.setPlaceholderText("例如 sabotage")
        self.song_edit.textChanged.connect(
            lambda t: self.window.config.set("song_name", t.strip())
        )
        sl.addWidget(self.song_edit)
        root.addWidget(src_card)
        root.addStretch()

    def _on_theme(self, idx):
        if 0 <= idx < len(THEME_ORDER):
            self.window.set_theme(THEME_ORDER[idx])


class MainWindow(FluentWindow):
    status_updated = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        self.config = ConfigManager()
        self.bot = None
        self.last_detected = {l: False for l in LANES}
        self._start_pending = False

        self.current_theme = self.config.get("theme", "glass_light")
        if self.current_theme not in THEME_ORDER:
            self.current_theme = "glass_light"

        self.setWindowTitle("FNF AutoPlay · Win11 Fluent")
        self.resize(980, 740)

        self.home_page = HomePage(self)
        self.keys_page = KeysPage(self)
        self.settings_page = SettingsPage(self)

        self.addSubInterface(self.home_page, FIF.HOME, "运行")
        self.addSubInterface(self.keys_page, FIF.EDIT, "键位与位置")
        self.addSubInterface(
            self.settings_page, FIF.SETTING, "外观与目录", NavigationItemPosition.BOTTOM
        )

        self.status_updated.connect(self._on_status)
        self._apply_theme()

        p = self.config.get("chart_path", "")
        if p:
            try:
                info = load_chart(p, invert_side=bool(self.config.get("invert_side", False)))
                if info and info["note_count"] > 0:
                    self.apply_chart_info(info)
            except Exception:
                pass

    def set_theme(self, key):
        if key not in THEME_ORDER:
            return
        self.current_theme = key
        self.config.set("theme", key)
        self.config.save()
        self._apply_theme()

    def _apply_theme(self):
        key = self.current_theme
        use_mica = key in ("glass_light", "glass_dark")
        if hasattr(self, "setMicaEffectEnabled"):
            try:
                self.setMicaEffectEnabled(use_mica)
            except Exception:
                pass
        if key == "glass_light":
            setTheme(Theme.LIGHT)
            setThemeColor(QColor("#0067C0"))
        elif key == "glass_dark":
            setTheme(Theme.DARK)
            setThemeColor(QColor("#4CC2FF"))
        elif key == "mono_light":
            setTheme(Theme.LIGHT)
            setThemeColor(QColor("#000000"))
        else:
            setTheme(Theme.DARK)
            setThemeColor(QColor("#FFFFFF"))
        self.home_page.refresh_indicators(self.last_detected, key)
        self.update()

    def scan_charts(self):
        game_dir = self.config.get("game_dir", "").strip()
        keyword = self.config.get("song_name", "").strip()
        invert = bool(self.config.get("invert_side", False))
        if not game_dir:
            InfoBar.warning(
                title="未设置游戏目录",
                content="请到「外观与目录」页填写 FNF 根目录。",
                duration=3000, position=InfoBarPosition.TOP_RIGHT, parent=self
            )
            return

        self.home_page.chart_info.setText("正在扫描谱面...")
        try:
            results = scan_charts(game_dir, keyword, invert_side=invert)
        except Exception as e:
            self.home_page.chart_info.setText(f"扫描出错：{e}")
            return

        self.home_page.chart_combo.clear()
        if not results:
            self.home_page.chart_info.setText("未找到可用玩家谱面，请调整目录/关键词，或手动选择 JSON。")
            return

        for r in results:
            label = f"{r['song_name']} · {r['difficulty']} · 玩家 {r['note_count']} · BPM {r['bpm']:.0f}"
            self.home_page.chart_combo.addItem(label, userData=r)

        last_path = self.config.get("chart_path", "")
        idx = 0
        for i, r in enumerate(results):
            if r["path"] == last_path:
                idx = i
                break
        self.home_page.chart_combo.setCurrentIndex(idx)
        self._on_combo_selected(idx)

        InfoBar.success(
            title="谱面解析成功",
            content=f"找到 {len(results)} 个谱面，已选第 {idx + 1} 个。",
            duration=2500, position=InfoBarPosition.TOP_RIGHT, parent=self
        )

    def pick_chart(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择 FNF 谱面 JSON", "", "JSON Files (*.json)"
        )
        if not path:
            return
        invert = bool(self.config.get("invert_side", False))
        try:
            info = load_chart(path, invert_side=invert)
        except Exception as e:
            InfoBar.error(
                title="解析失败", content=str(e),
                duration=3500, position=InfoBarPosition.TOP_RIGHT, parent=self
            )
            return

        if not info or info["note_count"] <= 0:
            InfoBar.warning(
                title="无玩家音符",
                content="该 JSON 未解析出玩家音符，请切换玩家侧向或换文件。",
                duration=3500, position=InfoBarPosition.TOP_RIGHT, parent=self
            )
            return

        self.config.set("chart_path", path)
        self.config.set("song_name", info["song_name"])
        self.apply_chart_info(info)
        self.config.save()

        InfoBar.success(
            title="谱面加载成功",
            content=f"{info['song_name']} · 玩家音符 {info['note_count']} · 已过滤人机 {info['opponent_filtered']}",
            duration=2500, position=InfoBarPosition.TOP_RIGHT, parent=self
        )

    def reload_current_chart(self):
        path = self.config.get("chart_path", "")
        if not path:
            return
        invert = bool(self.config.get("invert_side", False))
        try:
            info = load_chart(path, invert_side=invert)
        except Exception as e:
            InfoBar.error(
                title="重新解析失败", content=str(e),
                duration=3000, position=InfoBarPosition.TOP_RIGHT, parent=self
            )
            return
        if info and info["note_count"] > 0:
            self.apply_chart_info(info)
            if self.bot:
                self.bot.stop_playback()
                self.bot.update_settings(self.config.config)
                try:
                    self.bot.load_chart_file(path)
                except Exception:
                    pass
            self._start_pending = False
            self._set_buttons(running=False, paused=False, idle=True)

    def _on_combo_selected(self, idx):
        data = self.home_page.chart_combo.itemData(idx)
        if data:
            self.config.set("chart_path", data["path"])
            self.config.set("song_name", data["song_name"])
            self.apply_chart_info(data)

    def apply_chart_info(self, info):
        dur = info.get("duration_ms", 0) / 1000.0
        first = info.get("first_note_ms", 0)
        mode = "反转" if info.get("invert_side", False) else "标准"
        self.home_page.chart_info.setText(
            f"✅ 解析成功：{info['song_name']}（{mode}过滤）\n"
            f"玩家音符 {info['note_count']} · 已过滤人机 {info.get('opponent_filtered', 0)} · "
            f"原始总数 {info.get('total_notes', 0)}\n"
            f"BPM {info['bpm']:.0f} · 时长 {dur:.1f}s · 首个音符 {first:.0f}ms\n"
            f"路径：{info['path']}"
        )

    def _ensure_bot(self):
        if self.bot is None or not self.bot.is_alive():
            self.bot = BotThread(
                self.config.config,
                on_status=lambda s: self.status_updated.emit(s),
            )
            self.bot.start()

    def _prepare_bot_chart(self):
        path = self.config.get("chart_path", "")
        if not path:
            return False
        self._ensure_bot()
        if not self.bot.notes or not self.bot.chart or self.bot.chart.get("path") != path:
            try:
                self.bot.load_chart_file(path)
            except Exception as e:
                InfoBar.error(
                    title="加载到引擎失败", content=str(e),
                    duration=3000, position=InfoBarPosition.TOP_RIGHT, parent=self
                )
                return False
        self.bot.update_settings(self.config.config)
        return True

    def start_from_zero(self):
        if not self._prepare_bot_chart():
            InfoBar.warning(
                title="未选择谱面", content="请先扫描或手动选择谱面 JSON。",
                duration=3000, position=InfoBarPosition.TOP_RIGHT, parent=self
            )
            return

        if self._start_pending:
            return

        # 1. 最小化自己  2. 等 3 秒  3. 自动按回车并开始
        self._start_pending = True
        self.home_page.start_btn.setEnabled(False)
        self.home_page.restart_btn.setEnabled(False)
        self.home_page.pause_btn.setEnabled(False)
        self.home_page.stop_btn.setEnabled(True)
        self.home_page.state_label.setText("已最小化，3 秒后按回车并开始...")
        self.showMinimized()
        QTimer.singleShot(3000, self._execute_delayed_start)

    def _execute_delayed_start(self):
        if not self._start_pending:
            return
        self._start_pending = False
        if self.bot:
            self.bot.update_settings(self.config.config)
            self.bot.start_with_enter()
        self._set_buttons(running=True, paused=False)

    def pause_playback(self):
        if self._start_pending:
            self._start_pending = False
            self._set_buttons(running=False, paused=False, idle=True)
            return
        if self.bot:
            self.bot.pause()
        self._set_buttons(running=False, paused=True)

    def resume_playback(self):
        if self.bot:
            self.bot.resume()
        self._set_buttons(running=True, paused=False)

    def restart_playback(self):
        self._start_pending = False
        if not self._prepare_bot_chart():
            return
        self.bot.restart()
        self._set_buttons(running=True, paused=False)

    def stop_playback(self):
        self._start_pending = False
        if self.bot:
            self.bot.stop_playback()
        self._set_buttons(running=False, paused=False, idle=True)

    def _set_buttons(self, running=False, paused=False, idle=False):
        has_chart = bool(self.config.get("chart_path"))
        self.home_page.start_btn.setEnabled(not running)
        self.home_page.pause_btn.setEnabled(running)
        self.home_page.resume_btn.setEnabled(paused)
        self.home_page.restart_btn.setEnabled(running or paused or has_chart)
        self.home_page.stop_btn.setEnabled(running or paused)
        if running:
            self.home_page.state_label.setText("运行中（仅按玩家谱面触发）")
        elif paused:
            self.home_page.state_label.setText("已暂停")
        else:
            self.home_page.state_label.setText("已停止")
            self.home_page.progress.setValue(0)
            self.home_page.pos_label.setText("歌曲位置：0 ms / 0 ms · 下一音符：-")

    def _on_status(self, s):
        state = s.get("state", "IDLE")
        pos = s.get("pos_ms", 0.0)
        total = s.get("total_ms", 0.0)
        nxt = s.get("next_note_ms")

        self.last_detected = s.get("detected", self.last_detected)
        self.home_page.refresh_indicators(self.last_detected, self.current_theme)
        self.home_page.fps_label.setText(f"FPS: {s.get('fps', 0):.0f}")
        self.home_page.pos_label.setText(
            f"歌曲位置：{pos:.0f} ms / {total:.0f} ms · "
            f"下一音符：{f'{nxt:.0f} ms' if nxt is not None else '-'}"
        )
        if total > 0:
            self.home_page.progress.setValue(int(max(0, min(1000, pos / total * 1000))))
        else:
            self.home_page.progress.setValue(0)

        if state == "RUNNING":
            self._set_buttons(running=True, paused=False)
        elif state == "PAUSED":
            self._set_buttons(running=False, paused=True)

    def closeEvent(self, event):
        self._start_pending = False
        if self.bot:
            self.bot.stop()
            self.bot.join(timeout=1.5)
        event.accept()