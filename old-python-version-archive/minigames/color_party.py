import os
import glob
import math
import random
import pygame
import pymunk
import numpy as np
import core
from minigames.common import (
    screen_bounds,
    create_screen_stage,
    render_timer_bar,
    get_standard_spawn_positions,
    default_out_of_bounds,
    load_minigame_background,
    spawn_square_particles,
    draw_drop_shadow
)

# --------------------
# minigame metadata
# --------------------
name = "color party"
description = "stand on the target color before time runs out or fall into the abyss"

# --------------------
# color palette definitions
# --------------------
color_names = {
    (0, 0, 0): "black",
    (107, 114, 128): "grey",
    (255, 255, 255): "white",
    (254, 215, 170): "tan",
    (120, 53, 15): "brown",
    (239, 68, 68): "red",
    (249, 115, 22): "orange",
    (234, 179, 8): "yellow",
    (132, 204, 22): "lime",
    (22, 163, 74): "green",
    (6, 182, 212): "cyan",
    (37, 99, 235): "blue",
    (147, 51, 234): "purple",
    (236, 72, 153): "pink"
}

def get_closest_palette_info(rgb):
    # match rgb to named palette or return hex-like name
    best_dist = 999999
    best_name = "color"
    best_color = rgb
    for c, n in color_names.items():
        dr = rgb[0] - c[0]
        dg = rgb[1] - c[1]
        db = rgb[2] - c[2]
        dist = dr * dr + dg * dg + db * db
        if dist < best_dist:
            best_dist = dist
            best_name = n
            best_color = c
    if best_dist > 3200:
        return rgb, f"color"
    return best_color, best_name

# --------------------
# asset loading
# --------------------
res_dir = os.path.join(core.res_dir, "minigames", "color_party")
maps_dir = os.path.join(res_dir, "maps")

bg_raw = load_minigame_background("color_party", core.res_dir)
bg_img = None

hole_img = None
hole_path = os.path.join(res_dir, "hole.png")
if not os.path.exists(hole_path):
    hole_path = os.path.join(core.res_dir, "minigames", "bomb_blower", "hole.png")
if os.path.exists(hole_path):
    raw_hole = pygame.image.load(hole_path)
    hole_img = raw_hole

safe_icon = None
unsafe_icon = None
safe_path = os.path.join(res_dir, "safe.png")
unsafe_path = os.path.join(res_dir, "unsafe.png")
if os.path.exists(safe_path):
    safe_icon = pygame.transform.scale(pygame.image.load(safe_path), (32, 32))
if os.path.exists(unsafe_path):
    unsafe_icon = pygame.transform.scale(pygame.image.load(unsafe_path), (32, 32))

loaded_maps = []
if os.path.exists(maps_dir):
    map_files = glob.glob(os.path.join(maps_dir, "*.png"))
    for mf in sorted(map_files):
        try:
            raw_m = pygame.image.load(mf)
            loaded_maps.append(raw_m)
        except Exception:
            pass

# --------------------
# configuration and game rules
# --------------------
bounds = screen_bounds
round_duration = 60.0
uses_points = False
target_score = None
player_scale = 0.70
player_friction = 0.55
player_elasticity = 0.35
traction = 0.72
counter_boost = 1.65
force_mult = 1.15

# --------------------
# game state
# --------------------
game_data = {
    "round_time": 0.0,
    "state": "countdown", # countdown or dropped
    "timer": 0.0,
    "max_timer": 4.5,
    "cycle_count": 0,
    "current_map_idx": 0,
    "target_color": (255, 255, 255),
    "target_color_name": "white",
    "map_colors": [],
    "cached_map_surface": None,
    "cached_dropped_surface": None,
    "cached_mask_array": None,
    "walls": [],
    "falling_players": {}, # slot_idx -> {y_offset, scale, rot, alpha}
    "hole_backdrop": None
}

# --------------------
# hole background pattern builder
# --------------------
def build_hole_backdrop():
    backdrop = pygame.Surface((core.canvas_width, core.canvas_height))
    backdrop.fill((16, 15, 20))
    if hole_img:
        # if hole is full background size scale it directly
        if hole_img.get_width() >= 300:
            backdrop.blit(pygame.transform.scale(hole_img, (core.canvas_width, core.canvas_height)), (0, 0))
        else:
            hw, hh = 48, 48
            scaled_hole = pygame.transform.scale(hole_img, (hw, hh))
            for y in range(-10, core.canvas_height + hh, 40):
                x_offset = (hw // 2) if (y // 40) % 2 == 1 else 0
                for x in range(-10 - x_offset, core.canvas_width + hw, 44):
                    backdrop.blit(scaled_hole, (x, y))
    else:
        for y in range(0, core.canvas_height, 32):
            for x in range(0, core.canvas_width, 32):
                pygame.draw.circle(backdrop, (28, 25, 32), (x + 16, y + 16), 14)
    try:
        backdrop = backdrop.convert()
    except Exception:
        pass
    return backdrop

# --------------------
# scan map colors
# --------------------
def analyze_map_colors(surf):
    w, h = surf.get_size()
    counts = {}
    # sample at step 4 for speed
    for x in range(0, w, 4):
        for y in range(0, h, 4):
            c = surf.get_at((x, y))
            if c.a < 32:
                continue
            rgb = (c.r, c.g, c.b)
            counts[rgb] = counts.get(rgb, 0) + 1

    total_samples = sum(counts.values())
    valid_colors = []
    for c, cnt in counts.items():
        # require at least 1.5% coverage of the map
        if cnt / max(1, total_samples) >= 0.015:
            valid_colors.append(c)

    if not valid_colors and counts:
        valid_colors = list(counts.keys())
    return valid_colors

# --------------------
# bake current map and isolated color
# --------------------
def select_new_round():
    if not loaded_maps:
        return

    # pick a random map or cycle
    game_data["current_map_idx"] = random.randrange(len(loaded_maps))
    raw_map = loaded_maps[game_data["current_map_idx"]]

    # scale map to canvas dimensions
    map_surf = pygame.transform.scale(raw_map, (core.canvas_width, core.canvas_height))
    colors = analyze_map_colors(map_surf)

    if not colors:
        colors = [(255, 255, 255)]

    chosen_color = random.choice(colors)
    _, color_label = get_closest_palette_info(chosen_color)

    # convert map surface to match display format for instantaneous blitting
    try:
        converted_map = map_surf.convert()
    except Exception:
        converted_map = map_surf

    game_data["map_colors"] = colors
    game_data["target_color"] = chosen_color
    game_data["target_color_name"] = color_label
    game_data["cached_map_surface"] = converted_map

    # create dropped surface where only chosen color remains visible
    dropped_surf = map_surf.copy()
    try:
        arr = pygame.surfarray.pixels3d(dropped_surf)
        alpha = pygame.surfarray.pixels_alpha(dropped_surf)
        mask = (arr[:, :, 0] == chosen_color[0]) & (arr[:, :, 1] == chosen_color[1]) & (arr[:, :, 2] == chosen_color[2])
        alpha[~mask] = 0
        del arr
        del alpha
        game_data["cached_mask_array"] = mask
    except Exception:
        # fallback pixel-by-pixel if surfarray not available
        mask_arr = np.zeros((core.canvas_width, core.canvas_height), dtype=bool)
        for x in range(core.canvas_width):
            for y in range(core.canvas_height):
                c = map_surf.get_at((x, y))
                if (c.r, c.g, c.b) == chosen_color:
                    mask_arr[x, y] = True
                else:
                    dropped_surf.set_at((x, y), (0, 0, 0, 0))
        game_data["cached_mask_array"] = mask_arr

    # precomposite the dropped tiles directly onto the hole backdrop
    # this completely eliminates 24ms per-frame alpha blending overhead
    backdrop = game_data.get("hole_backdrop")
    if backdrop:
        composited_dropped = backdrop.copy()
        composited_dropped.blit(dropped_surf, (0, 0))
        try:
            composited_dropped = composited_dropped.convert()
        except Exception:
            pass
        game_data["cached_dropped_surface"] = composited_dropped
    else:
        try:
            game_data["cached_dropped_surface"] = dropped_surf.convert_alpha()
        except Exception:
            game_data["cached_dropped_surface"] = dropped_surf

    # start countdown phase
    # countdown gets faster as cycles increase
    cycle = game_data["cycle_count"]
    duration = max(2.2, 4.8 - cycle * 0.35)
    game_data["state"] = "countdown"
    game_data["timer"] = duration
    game_data["max_timer"] = duration

# --------------------
# arena setup
# --------------------
def setup_arena(space):
    global bg_img
    if bg_raw and bg_img is None:
        bg_img = pygame.transform.scale(bg_raw, (core.canvas_width, core.canvas_height))

    game_data["round_time"] = 0.0
    game_data["cycle_count"] = 0
    game_data["falling_players"].clear()
    game_data["hole_backdrop"] = build_hole_backdrop()

    # create stage boundaries so players stay on the board
    walls = create_screen_stage(space, elasticity=0.35, friction=0.55)
    game_data["walls"] = walls

    select_new_round()
    return walls

# --------------------
# player safety evaluation
# --------------------
def is_player_safe(px, py, mask):
    if mask is None:
        return True
    ipx = int(px)
    ipy = int(py)
    # test player contact point directly under the player
    # check center plus small footprint around the base
    footprint = (
        (0, 0),
        (-6, 0),
        (6, 0),
        (0, -6),
        (0, 6)
    )
    for ox, oy in footprint:
        cx = ipx + ox
        cy = ipy + oy
        if 0 <= cx < core.canvas_width and 0 <= cy < core.canvas_height:
            if mask[cx, cy]:
                return True
    return False
# --------------------
# player spawns
# --------------------
def get_spawn_positions(num_players, avoid_zones=None):
    return get_standard_spawn_positions(num_players, margin=140, min_dist=200.0, avoid_zones=avoid_zones)

# --------------------
# update game logic
# --------------------
def update(dt, player_bodies, minigame_scores=None, food_particles=None, player_kill=None, award_point=None, **kwargs):
    import sound
    import profiler
    profiler.start_section("cp_update_total")
    game_data["round_time"] += dt
    game_data["timer"] -= dt

    alive_players = [p for p in player_bodies if p.get("alive")]

    # update falling players visual animation
    dead_slots = []
    for slot, f in game_data["falling_players"].items():
        f["scale"] = max(0.0, f["scale"] - dt * 2.2)
        f["y_offset"] += dt * 45.0
        f["rot"] += dt * 240.0
        if f["scale"] <= 0.01:
            dead_slots.append(slot)
    for s in dead_slots:
        del game_data["falling_players"][s]

    if game_data["state"] == "countdown":
        # tick sound on last second countdown
        if game_data["timer"] <= 1.0 and game_data["timer"] + dt > 1.0:
            sound.play("tick", volume=0.7)

        # countdown finished - drop other colors
        if game_data["timer"] <= 0:
            game_data["state"] = "dropped"
            game_data["timer"] = 2.4 # time players stand on remaining color and can bump each other
            game_data["cycle_count"] += 1
            sound.play("whoosh", volume=0.9)

            mask = game_data.get("cached_mask_array")
            for pl in alive_players:
                body = pl["body"]
                px = int(body.position.x)
                py = int(body.position.y)
                on_safe_color = is_player_safe(px, py, mask)

                if not on_safe_color:
                    # player was caught on the falling floor
                    game_data["falling_players"][pl["slot_idx"]] = {
                        "scale": 1.0,
                        "y_offset": 0.0,
                        "rot": 0.0,
                        "x": body.position.x,
                        "y": body.position.y,
                        "color": pl.get("color", (255, 255, 255))
                    }
                    if food_particles is not None:
                        pcol = pl.get("color", (255, 200, 50))
                        spawn_square_particles(food_particles, (px, py), [(30, 30, 40), pcol], count=24)
                    sound.play("fall", volume=0.85)
                    if callable(player_kill):
                        player_kill(pl, how="by the hole")
                    else:
                        pl["alive"] = False

    elif game_data["state"] == "dropped":
        # check if players get bumped off the safe platform during the dropped state
        mask = game_data.get("cached_mask_array")
        for pl in [p for p in player_bodies if p.get("alive")]:
            body = pl["body"]
            px = int(body.position.x)
            py = int(body.position.y)
            on_safe_color = is_player_safe(px, py, mask)

            if not on_safe_color:
                # player bumped into the hole
                game_data["falling_players"][pl["slot_idx"]] = {
                    "scale": 1.0,
                    "y_offset": 0.0,
                    "rot": 0.0,
                    "x": body.position.x,
                    "y": body.position.y,
                    "color": pl.get("color", (255, 255, 255))
                }
                if food_particles is not None:
                    pcol = pl.get("color", (255, 200, 50))
                    spawn_square_particles(food_particles, (px, py), [(30, 30, 40), pcol], count=20)
                sound.play("fall", volume=0.85)
                if callable(player_kill):
                    player_kill(pl, how="by the hole")
                else:
                    pl["alive"] = False

        # dropped state finished - cycle to a new map
        if game_data["timer"] <= 0:
            profiler.start_section("cp_select_new_round")
            select_new_round()
            profiler.end_section("cp_select_new_round")

    profiler.end_section("cp_update_total")

# --------------------
# win condition
# --------------------
def check_winner(minigame_scores, player_bodies):
    alive = [p for p in player_bodies if p.get("alive")]
    if len(alive) == 1 and len(player_bodies) > 1:
        return alive[0]["slot_idx"]
    if len(alive) == 0 and len(player_bodies) > 0:
        return "draw"
    return None

# --------------------
# background render (hole backdrop and map/color floor)
# --------------------
def render_background(surf):
    state = game_data.get("state")
    if state == "countdown":
        map_surf = game_data.get("cached_map_surface")
        if map_surf:
            surf.blit(map_surf, (0, 0))
    else:
        # dropped_surf is pre-composited with hole_backdrop
        dropped_surf = game_data.get("cached_dropped_surface")
        if dropped_surf:
            surf.blit(dropped_surf, (0, 0))

# --------------------
# foreground render (falling players, top banner, timer bar)
# --------------------
def render_foreground(surf):
    import profiler
    profiler.start_section("cp_safe_icons")
    # render safe / unsafe status icons at top right of players
    mask = game_data.get("cached_mask_array")
    import game
    for pl in getattr(game, "player_bodies", []):
        if not pl.get("alive"):
            continue
        body = pl.get("body")
        if not body:
            continue
        px = int(body.position.x)
        py = int(body.position.y)

        # check if player is currently on safe color using the exact elimination footprint
        is_safe = is_player_safe(body.position.x, body.position.y, mask)

        icon = safe_icon if is_safe else unsafe_icon
        if icon:
            # offset to top-right of player circle
            pradius = int(pl.get("radius", 24))
            ix = px + pradius - 4
            iy = py - pradius - 18
            surf.blit(icon, (ix, iy))
    profiler.end_section("cp_safe_icons")

    profiler.start_section("cp_falling_players")
    # render falling players into the hole
    for slot, f in game_data.get("falling_players", {}).items():
        sc = f["scale"]
        if sc > 0.02:
            r = int(18 * sc)
            col = f.get("color", (255, 255, 255))
            fx = int(f["x"])
            fy = int(f["y"] + f["y_offset"])
            pygame.draw.circle(surf, (15, 15, 20), (fx, fy + 4), max(2, r))
            pygame.draw.circle(surf, col, (fx, fy), max(2, r))
    profiler.end_section("cp_falling_players")

    profiler.start_section("cp_banner_timer")
    # render top target color callout banner
    render_color_callout(surf)

    # render timer bar
    if game_data.get("state") == "countdown":
        elapsed = game_data["max_timer"] - max(0.0, game_data["timer"])
        render_timer_bar(surf, elapsed, game_data["max_timer"], y=core.canvas_height - 30)
    profiler.end_section("cp_banner_timer")

# keep render_arena as alias for compatibility
def render_arena(surf):
    render_background(surf)
    render_foreground(surf)

# --------------------
# target color callout
# --------------------
def render_color_callout(surf):
    font = core.font_medium
    name_str = game_data.get("target_color_name", "color").upper()
    col = game_data.get("target_color", (255, 255, 255))

    banner_w = 260
    banner_h = 36
    bx = (core.canvas_width - banner_w) // 2
    by = 16

    # sharp unrounded banner box
    border_col = (255, 255, 255) if game_data["state"] == "countdown" else (160, 160, 160)
    pygame.draw.rect(surf, (0, 0, 0), (bx - 2, by - 2, banner_w + 4, banner_h + 4))
    pygame.draw.rect(surf, (18, 18, 22), (bx, by, banner_w, banner_h))
    pygame.draw.rect(surf, border_col, (bx, by, banner_w, banner_h), width=2)

    # color swatch
    swatch_sz = 22
    sx = bx + 10
    sy = by + (banner_h - swatch_sz) // 2
    pygame.draw.rect(surf, (0, 0, 0), (sx - 1, sy - 1, swatch_sz + 2, swatch_sz + 2))
    pygame.draw.rect(surf, col, (sx, sy, swatch_sz, swatch_sz))
    pygame.draw.rect(surf, (255, 255, 255), (sx, sy, swatch_sz, swatch_sz), width=1)

    # label text
    txt_surf = font.render(name_str, False, (255, 255, 255))
    surf.blit(txt_surf, (sx + swatch_sz + 12, by + (banner_h - txt_surf.get_height()) // 2))

# --------------------
# bot ai helper
# --------------------
def get_ai_target(bot_entry, alive_players):
    import profiler
    profiler.start_section("cp_bot_ai")
    body = bot_entry["body"]
    px = body.position.x
    py = body.position.y
    vx = body.velocity.x
    vy = body.velocity.y
    mask = game_data.get("cached_mask_array")

    if mask is None:
        return (960.0, 540.0)

    ipx = int(px)
    ipy = int(py)
    in_bounds = (0 <= ipx < core.canvas_width and 0 <= ipy < core.canvas_height)
    is_safe = in_bounds and bool(mask[ipx, ipy])

    # look ahead based on current velocity to see if bot is hurtling towards an edge
    speed = math.hypot(vx, vy)
    lookahead_dist = min(50.0, speed * 0.18)
    if speed > 20.0:
        ahead_x = int(px + (vx / speed) * lookahead_dist)
        ahead_y = int(py + (vy / speed) * lookahead_dist)
        ahead_safe = (0 <= ahead_x < core.canvas_width and 0 <= ahead_y < core.canvas_height and mask[ahead_x, ahead_y])
    else:
        ahead_safe = True

    # if already safely on the target color
    if is_safe:
        # if heading towards the edge of the safe zone, brake hard by counter-steering
        if not ahead_safe and speed > 40.0:
            profiler.end_section("cp_bot_ai")
            return (px - vx * 0.8, py - vy * 0.8)

        # check if bot is deep inside safe zone (surrounded by safe color)
        margin = 28
        deep_safe = True
        for ox, oy in ((margin, 0), (-margin, 0), (0, margin), (0, -margin)):
            cx, cy = ipx + ox, ipy + oy
            if not (0 <= cx < core.canvas_width and 0 <= cy < core.canvas_height and mask[cx, cy]):
                deep_safe = False
                break

        # if near the edge of safe island, steer gently towards deeper safe interior
        if not deep_safe:
            best_interior = None
            max_safe_neighbors = -1
            for r in (20, 40):
                for ang_i in range(8):
                    ang = ang_i * (math.pi / 4)
                    tx = int(px + math.cos(ang) * r)
                    ty = int(py + math.sin(ang) * r)
                    if 0 <= tx < core.canvas_width and 0 <= ty < core.canvas_height and mask[tx, ty]:
                        # count safe neighbors around candidate
                        safe_count = sum(
                            1 for dx, dy in ((18, 0), (-18, 0), (0, 18), (0, -18))
                            if 0 <= tx + dx < core.canvas_width and 0 <= ty + dy < core.canvas_height and mask[tx + dx, ty + dy]
                        )
                        if safe_count > max_safe_neighbors:
                            max_safe_neighbors = safe_count
                            best_interior = (tx, ty)
            if best_interior:
                profiler.end_section("cp_bot_ai")
                return best_interior

        # during dropped floor phase push rivals off the edge if safely positioned
        if game_data["state"] == "dropped":
            for op in alive_players:
                if op == bot_entry:
                    continue
                ob = op["body"]
                dx = ob.position.x - px
                dy = ob.position.y - py
                d = math.hypot(dx, dy)
                if d < 75.0 and deep_safe:
                    profiler.end_section("cp_bot_ai")
                    return (ob.position.x, ob.position.y)

        # comfortably safe: actively brake to stop drifting
        profiler.end_section("cp_bot_ai")
        if speed > 30.0:
            return (px - vx * 0.5, py - vy * 0.5)
        return (px, py)

    # bot is not on safe color: search for nearest safe cluster with high interior safety
    best_dist = 999999.0
    best_candidate = None

    for r in range(25, 600, 30):
        found_in_ring = False
        for ang_step in range(16):
            ang = ang_step * (math.pi * 2 / 16)
            tx = int(px + math.cos(ang) * r)
            ty = int(py + math.sin(ang) * r)
            if 0 <= tx < core.canvas_width and 0 <= ty < core.canvas_height:
                if mask[tx, ty]:
                    # bonus for points that have surrounding safe pixels
                    safe_neighbors = sum(
                        1 for dx, dy in ((16, 0), (-16, 0), (0, 16), (0, -16))
                        if 0 <= tx + dx < core.canvas_width and 0 <= ty + dy < core.canvas_height and mask[tx + dx, ty + dy]
                    )
                    effective_dist = r - safe_neighbors * 8
                    if effective_dist < best_dist:
                        best_dist = effective_dist
                        best_candidate = (tx, ty)
                        found_in_ring = True
        if found_in_ring and best_candidate:
            break

    if best_candidate:
        profiler.end_section("cp_bot_ai")
        return best_candidate

    profiler.end_section("cp_bot_ai")
    return (960.0, 540.0)

# bot_think fallback alias
def bot_think(player, other_players, food, dt):
    tgt = get_ai_target(player, other_players)
    body = player["body"]
    dx = tgt[0] - body.position.x
    dy = tgt[1] - body.position.y
    d = math.hypot(dx, dy)
    if d > 1.0:
        return (dx / d, dy / d)
    return (0.0, 0.0)
