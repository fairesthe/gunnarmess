import os
import json
import pygame

# --------------------
# canvas and window resolution
# --------------------
canvas_width = 1920
canvas_height = 1080
default_win_width = 1280
default_win_height = 720
win_width = default_win_width
win_height = default_win_height

# --------------------
# oled black theme
# --------------------
bg_dark = (0, 0, 0)
card_bg = (12, 12, 12)
card_border = (32, 32, 32)
btn_normal = (18, 18, 18)
btn_hover = (36, 36, 36)
btn_active = (255, 255, 255)
text_main = (255, 255, 255)
text_muted = (136, 136, 136)
danger_red = (235, 65, 65)
ready_green = (65, 215, 95)

# --------------------
# fonts and art assets
# --------------------
pygame.font.init()
res_dir = "resources"

pixel_font_path = os.path.join(res_dir, "dogicapixel.ttf")
if os.path.exists(pixel_font_path):
    font_title = pygame.font.Font(pixel_font_path, 56)
    font_large = pygame.font.Font(pixel_font_path, 40)
    font_btn = pygame.font.Font(pixel_font_path, 32)
    font_medium = pygame.font.Font(pixel_font_path, 28)
    font_small = pygame.font.Font(pixel_font_path, 22)
    font_tiny = pygame.font.Font(pixel_font_path, 14)
else:
    font_title = pygame.font.SysFont("arial", 92, bold=True)
    font_large = pygame.font.SysFont("arial", 64, bold=True)
    font_btn = pygame.font.SysFont("arial", 52)
    font_medium = pygame.font.SysFont("arial", 46)
    font_small = pygame.font.SysFont("arial", 40)
    font_tiny = pygame.font.SysFont("arial", 24)

icon_app = None
icon_controller = None
icon_keyboard = None
icon_cpu = None

def load_scaled_icon(path, size=(144, 144)):
    if not os.path.exists(path):
        return None
    raw = pygame.image.load(path)
    surf = pygame.Surface(raw.get_size(), pygame.SRCALPHA)
    surf.blit(raw, (0, 0))
    return pygame.transform.scale(surf, size)

icons_dir = os.path.join(res_dir, "icons")

def find_icon(name):
    # check new icons directory first then fallback to resources
    icon_sub = os.path.join(icons_dir, name)
    if os.path.exists(icon_sub):
        return icon_sub
    return os.path.join(res_dir, name)

app_icon_path = os.path.join(res_dir, "icon.png")
if os.path.exists(app_icon_path):
    icon_app = pygame.image.load(app_icon_path)

title_img_path = os.path.join(res_dir, "title.png")
title_img = None
if os.path.exists(title_img_path):
    raw_title = pygame.image.load(title_img_path)
    title_surf = pygame.Surface(raw_title.get_size(), pygame.SRCALPHA)
    title_surf.blit(raw_title, (0, 0))
    title_img = pygame.transform.scale(title_surf, (raw_title.get_width() * 2, raw_title.get_height() * 2))

icon_controller = load_scaled_icon(find_icon("controller.png"))
icon_keyboard = load_scaled_icon(find_icon("keyboard.png"))
icon_cpu = load_scaled_icon(find_icon("cpu.png"))

control_chart_path = os.path.join(res_dir, "control_chart.png")
control_chart_img = None
if os.path.exists(control_chart_path):
    raw_chart = pygame.image.load(control_chart_path)
    chart_surf = pygame.Surface(raw_chart.get_size(), pygame.SRCALPHA)
    chart_surf.blit(raw_chart, (0, 0))
    control_chart_img = pygame.transform.scale(chart_surf, (canvas_width, canvas_height))

splash_path = os.path.join(res_dir, "splash.png")
splash_img = None
if os.path.exists(splash_path):
    raw_splash = pygame.image.load(splash_path)
    s_surf = pygame.Surface(raw_splash.get_size(), pygame.SRCALPHA)
    s_surf.blit(raw_splash, (0, 0))
    splash_img = pygame.transform.scale(s_surf, (canvas_width, canvas_height))

spinner_path = os.path.join(res_dir, "spinner.png")
spinner_img = None
if os.path.exists(spinner_path):
    raw_spinner = pygame.image.load(spinner_path)
    spin_surf = pygame.Surface(raw_spinner.get_size(), pygame.SRCALPHA)
    spin_surf.blit(raw_spinner, (0, 0))
    spinner_img = pygame.transform.scale(spin_surf, (56, 56))

mini_icon_controller = load_scaled_icon(find_icon("controller.png"), (44, 44))
mini_icon_keyboard = load_scaled_icon(find_icon("keyboard.png"), (44, 44))
mini_icon_cpu = load_scaled_icon(find_icon("cpu.png"), (44, 44))
bot_btn_icon = load_scaled_icon(find_icon("cpu.png"), (32, 32))

# --------------------
# character roster
# --------------------
char_dir = os.path.join(res_dir, "characters")

def find_char_file(name):
    for ext in (".png", ".jpg", ".jpeg"):
        fn = f"{name}{ext}"
        if os.path.exists(os.path.join(char_dir, fn)):
            return fn
    return f"{name}.png"

char_manifest = [
    ("random", find_char_file("random")),
    ("apple", find_char_file("apple")),
    ("banana", find_char_file("banana")),
    ("strawberry", find_char_file("strawberry")),
    ("ice_cream", find_char_file("ice_cream")),
    ("popcorn", find_char_file("popcorn"))
]

roster = []

# --------------------
# dominant sprite color extraction
# --------------------
def extract_major_color(surf):
    if not surf:
        return (220, 220, 220)
    w, h = surf.get_size()
    color_bins = {}
    step_x = max(1, w // 24)
    step_y = max(1, h // 24)
    for x in range(0, w, step_x):
        for y in range(0, h, step_y):
            c = surf.get_at((x, y))
            # skip alpha and near white or near black backgrounds
            if len(c) > 3 and c[3] < 80:
                continue
            if c[0] > 235 and c[1] > 235 and c[2] > 235:
                continue
            if c[0] < 15 and c[1] < 15 and c[2] < 15:
                continue
            bin_col = (c[0] // 20 * 20, c[1] // 20 * 20, c[2] // 20 * 20)
            color_bins[bin_col] = color_bins.get(bin_col, 0) + 1

    if not color_bins:
        return (220, 220, 220)

    best_bin = max(color_bins.items(), key=lambda kv: kv[1])[0]
    return (min(255, best_bin[0] + 10), min(255, best_bin[1] + 10), min(255, best_bin[2] + 10))

def load_scaled_char_frame(char_id, frame_num=None):
    # look for character specific file like apple.png
    target_path = None
    for ext in (".png", ".jpg", ".jpeg"):
        fn = f"{char_id}{ext}"
        fp = os.path.join(char_dir, fn)
        if os.path.exists(fp):
            target_path = fp
            break
    if not target_path and frame_num:
        for ext in (".png", ".jpg", ".jpeg"):
            fn = f"{char_id}_{frame_num}{ext}"
            fp = os.path.join(char_dir, fn)
            if os.path.exists(fp):
                target_path = fp
                break
    if not target_path or not os.path.exists(target_path):
        return None

    raw = pygame.image.load(target_path)
    orig_w, orig_h = raw.get_size()
    scale_factor = min(96 / orig_w, 96 / orig_h)
    fit_w = int(orig_w * scale_factor)
    fit_h = int(orig_h * scale_factor)

    canvas = pygame.Surface(raw.get_size(), pygame.SRCALPHA)
    canvas.blit(raw, (0, 0))
    fitted = pygame.transform.scale(canvas, (fit_w, fit_h))

    scaled_img = pygame.Surface((96, 96), pygame.SRCALPHA)
    pos_x = (96 - fit_w) // 2
    pos_y = (96 - fit_h) // 2
    scaled_img.blit(fitted, (pos_x, pos_y))
    return scaled_img

def load_roster():
    global roster
    if roster:
        return roster

    for char_id, file_name in char_manifest:
        img = load_scaled_char_frame(char_id, 1)
        if not img:
            img = load_scaled_char_frame(char_id, "")

        roster.append({
            "id": char_id,
            "name": char_id.replace("_", " "),
            "image": img,
            "image_1": img,
            "image_2": img,
            "major_color": extract_major_color(img)
        })
    return roster

def get_roster():
    if not roster:
        load_roster()
    return roster

def get_character(index):
    current_roster = get_roster()
    if not current_roster:
        return None
    return current_roster[index % len(current_roster)]

def get_character_color(index):
    c = get_character(index)
    if c and "major_color" in c:
        return c["major_color"]
    return (220, 220, 220)

# --------------------
# save file system
# --------------------
save_path = "save.json"

default_save = {
    "fullscreen": False,
    "show_fps": False,
    "volume": 100,
    "sfx_volume": 100,
    "music_volume": 70,
    "win_width": 1280,
    "win_height": 720
}

def ensure_save():
    if not os.path.exists(save_path):
        reset_save()
    else:
        try:
            with open(save_path, "r") as f:
                json.load(f)
        except Exception:
            reset_save()

def load_save():
    ensure_save()
    try:
        with open(save_path, "r") as f:
            return json.load(f)
    except Exception:
        return default_save.copy()

def write_save(data):
    try:
        with open(save_path, "w") as f:
            json.dump(data, f, indent=4)
    except Exception:
        pass

def delete_save():
    if os.path.exists(save_path):
        try:
            os.remove(save_path)
        except Exception:
            pass
    reset_save()

def reset_save():
    write_save(default_save.copy())

# --------------------
# player lobby and devices
# --------------------
players = []

def get_players():
    return players

def clear_players():
    players.clear()

def reorder_players():
    global players
    # keep human players in front so humans always own p1 over bots
    humans = [p for p in players if p["type"] != "bot"]
    bots = [p for p in players if p["type"] == "bot"]
    players = humans + bots

def get_random_index():
    current_roster = get_roster()
    for i, c in enumerate(current_roster):
        if c["id"] == "random":
            return i
    return 0

get_mystery_index = get_random_index

def add_player(dev_type, dev_id):
    if len(players) >= 4:
        return False

    for p in players:
        if p["type"] == dev_type and p["id"] == dev_id:
            return False

    human_count = len([p for p in players if p["type"] != "bot"])
    playable = [i for i, c in enumerate(get_roster()) if c["id"] not in ("random", "mystery")]
    initial_char = playable[human_count % len(playable)] if playable else 0

    players.append({
        "type": dev_type,
        "id": dev_id,
        "char_idx": initial_char
    })
    reorder_players()
    return True

def add_bot():
    if len(players) >= 4:
        return False
    bot_id = f"bot_{len(players) + 1}"
    players.append({
        "type": "bot",
        "id": bot_id,
        "char_idx": get_random_index()
    })
    reorder_players()
    show_toast(f"P{len(players)} joined (bot)", icon=icon_cpu)
    return True

def cycle_character(dev_type, dev_id, delta):
    total = len(get_roster())
    if total == 0:
        return
    for p in players:
        if p["type"] == dev_type and p["id"] == dev_id:
            p["char_idx"] = (p.get("char_idx", 0) + delta) % total
            return

def cycle_character_by_index(player_idx, delta):
    total = len(get_roster())
    if total == 0:
        return
    if 0 <= player_idx < len(players):
        p = players[player_idx]
        p["char_idx"] = (p.get("char_idx", 0) + delta) % total

def remove_player_at(index):
    if 0 <= index < len(players):
        players.pop(index)
        reorder_players()

def remove_player_by_device(dev_type, dev_id):
    global players
    players = [p for p in players if not (p["type"] == dev_type and p["id"] == dev_id)]
    reorder_players()

def is_player_one(dev_type, dev_id=None):
    if not players:
        return False
    # find first non-bot human player, or fall back to slot 0
    leader = next((p for p in players if p.get("type") != "bot"), players[0])
    if leader["type"] != dev_type:
        return False
    if dev_id is not None and leader["id"] != dev_id:
        return False
    return True

# --------------------
# toast notifications
# --------------------
active_toasts = []
toast_icon_cache = {}

def load_toast_icon(icon_ref, target_size=(56, 56)):
    if not icon_ref:
        return None
    cache_key = (icon_ref, target_size)
    if isinstance(icon_ref, pygame.Surface):
        iw, ih = icon_ref.get_size()
        scale = min(target_size[0] / max(1, iw), target_size[1] / max(1, ih))
        tw = max(4, int(iw * scale))
        th = max(4, int(ih * scale))
        return pygame.transform.scale(icon_ref, (tw, th))
    if isinstance(icon_ref, str):
        if cache_key in toast_icon_cache:
            return toast_icon_cache[cache_key]
        candidates = [
            icon_ref,
            os.path.join(res_dir, icon_ref),
            os.path.join(res_dir, os.path.basename(icon_ref)),
            os.path.join(res_dir, "icons", os.path.basename(icon_ref))
        ]
        for p in candidates:
            if os.path.exists(p):
                try:
                    raw = pygame.image.load(p)
                    surf = pygame.Surface(raw.get_size(), pygame.SRCALPHA)
                    surf.blit(raw, (0, 0))
                    iw, ih = raw.get_size()
                    scale = min(target_size[0] / max(1, iw), target_size[1] / max(1, ih))
                    tw = max(4, int(iw * scale))
                    th = max(4, int(ih * scale))
                    scaled = pygame.transform.scale(surf, (tw, th))
                    toast_icon_cache[cache_key] = scaled
                    return scaled
                except Exception:
                    pass
    return None

def show_toast(message, duration=3.0, accent_color=None, icon=None, preserve=False, category=None):
    # insert at front so newest toast enters top and pushes older toasts down
    active_toasts.insert(0, {
        "message": message,
        "elapsed": 0.0,
        "duration": duration,
        "slide_time": 0.25,
        "curr_y": 40.0,
        "accent_color": accent_color,
        "icon": icon,
        "preserve": preserve,
        "category": category
    })
    if len(active_toasts) > 6:
        active_toasts.pop()

def clear_toasts(preserve_sticky=False, category=None):
    global active_toasts
    if category is not None:
        active_toasts = [t for t in active_toasts if t.get("category") != category]
    elif preserve_sticky:
        active_toasts = [t for t in active_toasts if t.get("preserve")]
    else:
        active_toasts.clear()

def clear_death_toasts():
    global active_toasts
    active_toasts = [t for t in active_toasts if t.get("category") != "death"]

def update_toasts(dt):
    global active_toasts
    for t in active_toasts:
        # death messages stay visible until explicitly cleared on leaderboard transition
        if t.get("category") == "death":
            t["elapsed"] = min(t["slide_time"], t["elapsed"] + dt)
        else:
            t["elapsed"] += dt
    active_toasts = [t for t in active_toasts if t.get("category") == "death" or t["elapsed"] < t["duration"]]

def draw_toasts(surf, dt=0.016):
    update_toasts(dt)
    if not active_toasts:
        return

    win_w, win_h = surf.get_size()
    margin_top = 36
    margin_right = 36
    toast_h = 64

    for idx, t in enumerate(active_toasts):
        msg = t["message"]
        txt_surf = font_tiny.render(msg, True, text_main)

        # resolve larger album art / icon that protrudes past the left corner
        ic_surf = load_toast_icon(t.get("icon"), target_size=(76, 76))
        # protrusion amount over the left edge
        protrusion = 24 if ic_surf else 0
        icon_space = (ic_surf.get_width() - protrusion + 16) if ic_surf else 0
        toast_w = max(280, txt_surf.get_width() + icon_space + 40)

        target_x = win_w - toast_w - margin_right
        start_x = win_w + 20
        target_y = margin_top + idx * (toast_h + 16)

        # smooth vertical glide so previous toasts slide down to make room
        if "curr_y" not in t:
            t["curr_y"] = float(target_y)
        else:
            t["curr_y"] += (target_y - t["curr_y"]) * min(1.0, dt * 14.0)

        progress = t["elapsed"]
        total = t["duration"]
        slide = t["slide_time"]

        if progress < slide:
            ratio = progress / slide
            curr_x = start_x + (target_x - start_x) * (1 - (1 - ratio) * (1 - ratio))
        elif progress > total - slide:
            ratio = (total - progress) / slide
            curr_x = start_x + (target_x - start_x) * (ratio * ratio)
        else:
            curr_x = target_x

        rect = pygame.Rect(curr_x, int(t["curr_y"]), toast_w, toast_h)
        pygame.draw.rect(surf, card_bg, rect)
        pygame.draw.rect(surf, card_border, rect, width=3)

        accent_col = t.get("accent_color") or btn_active
        accent_rect = pygame.Rect(curr_x, int(t["curr_y"]), 6, toast_h)
        pygame.draw.rect(surf, accent_col, accent_rect)

        # render protruding icon with card border and drop shadow, and text
        if ic_surf:
            ic_w = ic_surf.get_width()
            ic_h = ic_surf.get_height()
            ic_x = curr_x - protrusion
            ic_y = int(t["curr_y"]) + (toast_h - ic_h) // 2

            # art outline and border so it pops out over the card edge
            art_rect = pygame.Rect(ic_x, ic_y, ic_w, ic_h)
            pygame.draw.rect(surf, (0, 0, 0), art_rect.inflate(4, 4))
            surf.blit(ic_surf, (ic_x, ic_y))
            pygame.draw.rect(surf, card_border, art_rect, width=2)

            txt_x = curr_x + (ic_w - protrusion) + 16
            txt_y = int(t["curr_y"]) + (toast_h - txt_surf.get_height()) // 2
            surf.blit(txt_surf, (txt_x, txt_y))
        else:
            txt_rect = txt_surf.get_rect(center=rect.center)
            surf.blit(txt_surf, txt_rect)

# --------------------
# round settings
# --------------------
round_options = [5, 10, 15, 25, 50]
total_rounds = 10

def cycle_rounds():
    global total_rounds
    try:
        idx = round_options.index(total_rounds)
    except ValueError:
        idx = 1
    total_rounds = round_options[(idx + 1) % len(round_options)]
    return total_rounds

# --------------------
# minigame and mess selection filters
# --------------------
disabled_minigames = set()
disabled_messes = set()

def is_minigame_enabled(name):
    return name not in disabled_minigames

def toggle_minigame_enabled(name):
    if name in disabled_minigames:
        disabled_minigames.remove(name)
    else:
        disabled_minigames.add(name)

def toggle_all_minigames(all_names):
    # if all enabled uncheck all, otherwise enable all
    if not any(name in disabled_minigames for name in all_names):
        disabled_minigames.update(all_names)
    else:
        for name in all_names:
            disabled_minigames.discard(name)

def is_mess_enabled(name):
    return name not in disabled_messes

def toggle_mess_enabled(name):
    if name in disabled_messes:
        disabled_messes.remove(name)
    else:
        disabled_messes.add(name)

def toggle_all_messes(all_names):
    # if all enabled uncheck all, otherwise enable all
    if not any(name in disabled_messes for name in all_names):
        disabled_messes.update(all_names)
    else:
        for name in all_names:
            disabled_messes.discard(name)
