import bisect
import ctypes
import heapq
import queue
import threading
import time

import pydirectinput

from timing.chart import load_chart

pydirectinput.PAUSE = 0
LANES = ["left", "down", "up", "right"]

try:
    winmm = ctypes.windll.winmm
    winmm.timeBeginPeriod(1)
except Exception:
    winmm = None


class InputInjector:
    def __init__(self):
        self.q = queue.Queue()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self):
        while not self._stop.is_set():
            try:
                kind, key = self.q.get(timeout=0.02)
            except queue.Empty:
                continue
            try:
                if kind == "down":
                    pydirectinput.keyDown(key)
                elif kind == "up":
                    pydirectinput.keyUp(key)
            except Exception:
                pass

    def press(self, key):
        self.q.put(("down", key))

    def release(self, key):
        self.q.put(("up", key))

    def release_all(self, keys):
        for k in keys:
            if k:
                self.release(k)

    def stop(self):
        self._stop.set()


class PrecisionPresser:
    def __init__(self, injector: InputInjector):
        self.injector = injector
        self.heap = []
        self.seq = 0
        self.cond = threading.Condition()
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def schedule(self, target_t: float, kind: str, key: str):
        if target_t < time.perf_counter():
            target_t = time.perf_counter()
        with self.cond:
            self.seq += 1
            heapq.heappush(self.heap, (target_t, self.seq, kind, key))
            self.cond.notify()

    def clear(self):
        with self.cond:
            self.heap.clear()
            self.cond.notify_all()

    def _run(self):
        while not self._stop.is_set():
            with self.cond:
                while not self._stop.is_set() and not self.heap:
                    self.cond.wait(timeout=0.05)
                if self._stop.is_set():
                    break
                next_t = self.heap[0][0]

            now = time.perf_counter()
            if next_t > now:
                remain = next_t - now
                if remain > 0.004:
                    time.sleep(min(remain - 0.0025, 0.003))
                    continue
                while not self._stop.is_set():
                    with self.cond:
                        if not self.heap:
                            break
                        nt = self.heap[0][0]
                    now = time.perf_counter()
                    if now >= nt:
                        break
                    if nt - now > 0.003:
                        time.sleep(0.001)

            with self.cond:
                if not self.heap:
                    continue
                t, _, kind, key = self.heap[0]
                if time.perf_counter() >= t:
                    heapq.heappop(self.heap)
                    due = (kind, key)
                else:
                    due = None

            if due:
                kind, key = due
                if kind == "down":
                    self.injector.press(key)
                else:
                    self.injector.release(key)

    def stop(self):
        self._stop.set()
        with self.cond:
            self.cond.notify_all()


class BotThread(threading.Thread):
    def __init__(self, config, on_status=None):
        super().__init__(daemon=True)
        self.config = config
        self.on_status = on_status
        self._stop_event = threading.Event()

        self.lock = threading.Lock()
        self.state = "IDLE"

        self.keymap = {k: str(v).strip() for k, v in config["keymap"].items()}
        self.latency_ms = float(config.get("latency_ms", 0))
        self.invert_side = bool(config.get("invert_side", False))

        self.chart = None
        self.notes = []
        self.strum_times = []
        self.total_ms = 0.0
        self.first_note_ms = 0.0

        self.t0_perf = 0.0
        self.paused_pos_ms = 0.0
        self.next_idx = 0

        self.injector = InputInjector()
        self.presser = PrecisionPresser(self.injector)

        self.last_emit_t = 0.0
        self._last_emit_state = None
        self.fps = 60.0
        self.loop_count = 0
        self.fps_t = time.perf_counter()

    def load_chart_file(self, path: str):
        invert = bool(self.config.get("invert_side", False))
        self.invert_side = invert

        info = load_chart(path, invert_side=invert)
        if not info or info["note_count"] <= 0:
            raise ValueError("谱面未解析出玩家音符")

        self.chart = info
        self.notes = info["notes"]
        self.strum_times = [n["strumTime"] for n in self.notes]
        self.total_ms = float(info["duration_ms"])
        self.first_note_ms = float(info["first_note_ms"])
        with self.lock:
            self.state = "IDLE"
            self.next_idx = 0
            self.paused_pos_ms = 0.0
        self._last_emit_state = None
        self.presser.clear()
        self.injector.release_all(self.keymap.values())
        return info

    def start_from_zero(self):
        with self.lock:
            if not self.notes:
                return
            self.presser.clear()
            self.injector.release_all(self.keymap.values())
            self.t0_perf = time.perf_counter()
            self.next_idx = 0
            self.paused_pos_ms = 0.0
            self.state = "RUNNING"
        self._last_emit_state = None

    def start_with_enter(self):
        with self.lock:
            if not self.notes:
                return
            self.presser.clear()
            self.injector.release_all(self.keymap.values())

            self.injector.press("enter")
            self.t0_perf = time.perf_counter()
            self.presser.schedule(self.t0_perf + 0.05, "up", "enter")

            self.next_idx = 0
            self.paused_pos_ms = 0.0
            self.state = "RUNNING"
        self._last_emit_state = None

    def pause(self):
        with self.lock:
            if self.state != "RUNNING":
                return
            self.paused_pos_ms = max(0.0, (time.perf_counter() - self.t0_perf) * 1000.0)
            self.state = "PAUSED"
        self._last_emit_state = None
        self.presser.clear()
        self.injector.release_all(self.keymap.values())

    def resume(self):
        with self.lock:
            if self.state != "PAUSED":
                return
            self.t0_perf = time.perf_counter() - self.paused_pos_ms / 1000.0
            idx = bisect.bisect_left(self.strum_times, max(0.0, self.paused_pos_ms - 5.0))
            self.next_idx = idx
            self.state = "RUNNING"
        self._last_emit_state = None

    def restart(self):
        with self.lock:
            if not self.notes:
                return
            self.presser.clear()
            self.injector.release_all(self.keymap.values())
            self.t0_perf = time.perf_counter()
            self.next_idx = 0
            self.paused_pos_ms = 0.0
            self.state = "RUNNING"
        self._last_emit_state = None

    def stop_playback(self):
        with self.lock:
            self.state = "IDLE"
            self.paused_pos_ms = 0.0
            self.next_idx = 0
        self._last_emit_state = None
        self.presser.clear()
        self.injector.release_all(self.keymap.values())

    def update_settings(self, config):
        with self.lock:
            self.keymap = {k: str(v).strip() for k, v in config["keymap"].items()}
            self.latency_ms = float(config.get("latency_ms", 0))
            self.invert_side = bool(config.get("invert_side", False))

    def _compute_hold_ms(self, idx: int, note: dict) -> float:
        sustain = float(note.get("sustain", 0.0))
        if sustain <= 0:
            return 28.0

        # 长条：多按 30ms，确保尾部完全过线不提前松手
        hold_ms = sustain + 30.0

        # 如果同轨很快有下一个音符，避免按住盖过下一个音符
        lane = note["lane"]
        base_t = float(note["strumTime"])
        for j in range(idx + 1, min(len(self.notes), idx + 60)):
            nxt = self.notes[j]
            if nxt["lane"] == lane:
                gap = float(nxt["strumTime"]) - (base_t + sustain)
                max_hold = (float(nxt["strumTime"]) - base_t) - 20.0
                if max_hold > 50.0:
                    hold_ms = min(hold_ms, max_hold)
                break

        return max(60.0, hold_ms)

    def run(self):
        while not self._stop_event.is_set():
            with self.lock:
                state = self.state
                t0 = self.t0_perf
                paused_ms = self.paused_pos_ms
                keymap = dict(self.keymap)
                latency = self.latency_ms
                idx = self.next_idx

            now = time.perf_counter()

            if state == "RUNNING" and self.notes:
                pos_ms = max(0.0, (now - t0) * 1000.0)
                lookahead = 1200.0

                while idx < len(self.notes):
                    n = self.notes[idx]
                    if n["strumTime"] > pos_ms + lookahead:
                        break

                    key = keymap.get(n["lane"], "").strip()
                    if key:
                        down_t = t0 + (n["strumTime"] - latency) / 1000.0
                        if down_t >= now - 0.05:
                            hold_ms = self._compute_hold_ms(idx, n)
                            up_t = down_t + hold_ms / 1000.0
                            self.presser.schedule(down_t, "down", key)
                            self.presser.schedule(up_t, "up", key)
                    idx += 1

                with self.lock:
                    if self.state == "RUNNING":
                        self.next_idx = idx

                active = self._active_lanes(pos_ms)
                self._emit("RUNNING", pos_ms, active, now)
            elif state == "PAUSED":
                self._emit("PAUSED", paused_ms, {l: False for l in LANES}, now)
            else:
                self._emit("IDLE", 0.0, {l: False for l in LANES}, now)

            self.loop_count += 1
            if now - self.fps_t >= 0.5:
                self.fps = self.loop_count / (now - self.fps_t)
                self.loop_count = 0
                self.fps_t = now

            time.sleep(0.001)

    def _active_lanes(self, pos_ms: float):
        active = {l: False for l in LANES}
        lo = bisect.bisect_left(self.strum_times, pos_ms - 600.0)
        hi = bisect.bisect_right(self.strum_times, pos_ms + 200.0)
        for i in range(lo, hi):
            n = self.notes[i]
            end = n["strumTime"] + max(80.0, n["sustain"])
            if n["strumTime"] - 120.0 <= pos_ms <= end:
                active[n["lane"]] = True
        return active

    def _emit(self, state, pos_ms, active, now):
        if not self.on_status:
            return
        state_changed = state != self._last_emit_state
        if not state_changed and now - self.last_emit_t < 0.04:
            return
        self._last_emit_state = state
        self.last_emit_t = now

        next_ms = (
            self.notes[self.next_idx]["strumTime"]
            if self.next_idx < len(self.notes)
            else None
        )
        self.on_status({
            "state": state,
            "pos_ms": pos_ms,
            "total_ms": self.total_ms,
            "next_note_ms": next_ms,
            "detected": active,
            "fps": self.fps,
            "note_count": len(self.notes),
            "first_note_ms": self.first_note_ms,
            "invert_side": self.invert_side,
        })

    def stop(self):
        self._stop_event.set()
        self.presser.stop()
        self.injector.release_all(self.keymap.values())
        self.injector.stop()
        if winmm:
            try:
                winmm.timeEndPeriod(1)
            except Exception:
                pass