import os
import time
import datetime

# --------------------
# performance profiler & spike detector
# toggle enabled to false to completely bypass profiling
# --------------------
enabled = True

# threshold in milliseconds to flag a single frame as a lag spike (default 20ms or ~50fps)
spike_threshold_ms = 20.0

# log output path
log_file_path = os.path.join(os.path.dirname(__file__), "performance_profile.log")

# internal state
_section_starts = {}
_current_frame_sections = {}
_frame_start_time = 0.0
_frame_index = 0
_total_spikes = 0
_initialized = False

# minigame fps tracking state
_current_minigame_name = None
_minigame_frame_count = 0
_minigame_total_time = 0.0
_minigame_section_times = {}

# generic scene / menu fps tracking state
_current_scene_name = None
_scene_frame_count = 0
_scene_total_time = 0.0
_scene_section_times = {}

# --------------------
# profiler initialization
# --------------------
def init_profiler():
    global _initialized
    if not enabled:
        return
    if not _initialized:
        try:
            # clear log on each fresh game start
            with open(log_file_path, "w", encoding="utf-8") as f:
                ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                f.write(f"========================================\n")
                f.write(f"performance session started: {ts}\n")
                f.write(f"spike threshold: {spike_threshold_ms:.1f}ms\n")
                f.write(f"========================================\n")
        except Exception:
            pass
        _initialized = True

# --------------------
# generic scene / menu fps tracking hooks
# --------------------
def start_scene_profile(name):
    global _current_scene_name, _scene_frame_count, _scene_total_time, _scene_section_times
    if not enabled:
        return
    if not _initialized:
        init_profiler()

    if _current_scene_name and _current_scene_name != name:
        end_scene_profile()

    _current_scene_name = name
    _scene_frame_count = 0
    _scene_total_time = 0.0
    _scene_section_times = {}

def record_scene_frame(dt):
    global _scene_frame_count, _scene_total_time
    if not enabled or not _current_scene_name:
        return
    if dt > 0.0:
        _scene_frame_count += 1
        _scene_total_time += dt

def end_scene_profile():
    global _current_scene_name, _scene_frame_count, _scene_total_time, _scene_section_times
    if not enabled or not _current_scene_name:
        return

    name = _current_scene_name
    frames = _scene_frame_count
    total_sec = _scene_total_time
    sec_times = dict(_scene_section_times)

    _current_scene_name = None
    _scene_frame_count = 0
    _scene_total_time = 0.0
    _scene_section_times = {}

    if frames > 0 and total_sec > 0.0:
        avg_fps = frames / total_sec
        avg_frame_ms = (total_sec * 1000.0) / frames
        try:
            now_str = datetime.datetime.now().strftime("%H:%M:%S")
            lines = [
                f"[{now_str}] SCENE SUMMARY | '{name}' | avg fps: {avg_fps:.1f} ({avg_frame_ms:.2f}ms/frame) | frames: {frames} | duration: {total_sec:.2f}s"
            ]
            if sec_times:
                sorted_secs = sorted(sec_times.items(), key=lambda s: s[1], reverse=True)
                for s_name, dur_ms in sorted_secs:
                    avg_s_ms = dur_ms / frames
                    pct = (dur_ms / (total_sec * 1000.0) * 100.0) if total_sec > 0 else 0.0
                    lines.append(f"    - {s_name:<24}: avg {avg_s_ms:6.2f}ms/frame ({pct:4.1f}%)")

            lines.append("")
            with open(log_file_path, "a", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
        except Exception:
            pass

# --------------------
# minigame fps tracking hooks
# --------------------
def start_minigame_profile(name):
    global _current_minigame_name, _minigame_frame_count, _minigame_total_time, _minigame_section_times
    if not enabled:
        return
    if not _initialized:
        init_profiler()

    # if there was a previous unclosed minigame, log it first
    if _current_minigame_name and _minigame_frame_count > 0:
        end_minigame_profile()

    _current_minigame_name = name
    _minigame_frame_count = 0
    _minigame_total_time = 0.0
    _minigame_section_times = {}

def record_minigame_frame(dt):
    global _minigame_frame_count, _minigame_total_time
    if not enabled or not _current_minigame_name:
        return
    if dt > 0.0:
        _minigame_frame_count += 1
        _minigame_total_time += dt

def end_minigame_profile():
    global _current_minigame_name, _minigame_frame_count, _minigame_total_time, _minigame_section_times
    if not enabled or not _current_minigame_name:
        return

    name = _current_minigame_name
    frames = _minigame_frame_count
    total_sec = _minigame_total_time
    sec_times = dict(_minigame_section_times)

    _current_minigame_name = None
    _minigame_frame_count = 0
    _minigame_total_time = 0.0
    _minigame_section_times = {}

    if frames > 0 and total_sec > 0.0:
        avg_fps = frames / total_sec
        avg_frame_ms = (total_sec * 1000.0) / frames
        try:
            now_str = datetime.datetime.now().strftime("%H:%M:%S")
            lines = [
                f"[{now_str}] MINIGAME SUMMARY | '{name}' | avg fps: {avg_fps:.1f} ({avg_frame_ms:.2f}ms/frame) | frames: {frames} | duration: {total_sec:.2f}s"
            ]
            if sec_times:
                sorted_secs = sorted(sec_times.items(), key=lambda s: s[1], reverse=True)
                for s_name, dur_ms in sorted_secs:
                    avg_s_ms = dur_ms / frames
                    pct = (dur_ms / (total_sec * 1000.0) * 100.0) if total_sec > 0 else 0.0
                    lines.append(f"    - {s_name:<24}: avg {avg_s_ms:6.2f}ms/frame ({pct:4.1f}%)")

            lines.append("")
            with open(log_file_path, "a", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
        except Exception:
            pass

# --------------------
# frame timing hooks
# --------------------
def start_frame():
    global _frame_start_time, _current_frame_sections, _frame_index
    if not enabled:
        return
    if not _initialized:
        init_profiler()
    _frame_index += 1
    _current_frame_sections = {}
    _section_starts.clear()
    _frame_start_time = time.perf_counter()

def start_section(name):
    if not enabled:
        return
    _section_starts[name] = time.perf_counter()

def end_section(name):
    if not enabled:
        return
    t0 = _section_starts.pop(name, None)
    if t0 is not None:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        _current_frame_sections[name] = _current_frame_sections.get(name, 0.0) + elapsed_ms
        if _current_scene_name:
            _scene_section_times[name] = _scene_section_times.get(name, 0.0) + elapsed_ms
        if _current_minigame_name:
            _minigame_section_times[name] = _minigame_section_times.get(name, 0.0) + elapsed_ms

def end_frame(context_info=None):
    global _total_spikes
    if not enabled:
        return

    total_frame_ms = (time.perf_counter() - _frame_start_time) * 1000.0

    # detect if this frame had a freeze or spike
    if total_frame_ms >= spike_threshold_ms:
        _total_spikes += 1
        log_spike(total_frame_ms, _current_frame_sections, context_info)

# --------------------
# log lag spike to file
# --------------------
def log_spike(total_ms, sections, context=None):
    try:
        now_str = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
        ctx_str = f" | context: {context}" if context else ""
        lines = [
            f"[{now_str}] SPIKE #{_total_spikes} (frame {_frame_index}): {total_ms:.1f}ms{ctx_str}"
        ]

        # sort sections by highest time taken
        sorted_secs = sorted(sections.items(), key=lambda s: s[1], reverse=True)
        for name, dur_ms in sorted_secs:
            pct = (dur_ms / total_ms * 100.0) if total_ms > 0 else 0.0
            lines.append(f"    - {name:<24}: {dur_ms:6.2f}ms ({pct:4.1f}%)")

        accounted_ms = sum(s[1] for s in sorted_secs)
        unaccounted = max(0.0, total_ms - accounted_ms)
        if unaccounted > 1.0:
            lines.append(f"    - {'other/overhead':<24}: {unaccounted:6.2f}ms")

        log_text = "\n".join(lines) + "\n"
        with open(log_file_path, "a", encoding="utf-8") as f:
            f.write(log_text)
    except Exception:
        pass
