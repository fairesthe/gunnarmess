import os
import math
import random
import pygame
import pymunk
import core
from minigames.common import (
    screen_bounds,
    create_screen_stage,
    generate_spread_positions,
    spawn_square_particles,
    spawn_arena_crates,
    update_crates_physics,
    render_arena_crates
)

# --------------------
# minigame metadata
# --------------------
name = "sliced"
description = "dodge the incoming laser-aimed sawblades!"

# --------------------
# modular assets loading
# --------------------
sliced_res_dir = os.path.join(core.res_dir, "minigames", "sliced")
saw_img = None
bg_img = None

bg_path = os.path.join(sliced_res_dir, "background.png")
if os.path.exists(bg_path):
    raw_bg = pygame.image.load(bg_path)
    bg_img = pygame.transform.scale(raw_bg, (core.canvas_width, core.canvas_height))

saw_path = os.path.join(sliced_res_dir, "sawblade.png")
if not os.path.exists(saw_path):
    saw_path = os.path.join(sliced_res_dir, "saw.png")
if os.path.exists(saw_path):
    raw_saw = pygame.image.load(saw_path)
    saw_surf = pygame.Surface(raw_saw.get_size(), pygame.SRCALPHA)
    saw_surf.blit(raw_saw, (0, 0))
    # scale crisp 2000x2000 master art down to responsive 110x110 sawblade
    saw_img = pygame.transform.scale(saw_surf, (110, 110))

# --------------------
# sliced round state
# --------------------
sliced_data = {
    "round_time": 0.0,
    "spawn_timer": 1.2,
    "saws": [],
    "saw_spin_angle": 0.0,
    "crates": []
}

bounds = screen_bounds

# --------------------
# arena setup
# --------------------
def setup_arena(space):
    sliced_data["round_time"] = 0.0
    sliced_data["spawn_timer"] = 1.0
    sliced_data["saws"].clear()
    sliced_data["saw_spin_angle"] = 0.0

    # clean up previous crates
    for c in sliced_data["crates"]:
        try:
            space.remove(c["body"], c["shape"])
        except Exception:
            pass
    sliced_data["crates"].clear()

    # spawn modular crates across the full window stage
    sliced_data["crates"] = spawn_arena_crates(space, count=8, res_dir=core.res_dir)

    # full screen-edge walls
    return create_screen_stage(space, elasticity=0.92, friction=0.25)

# --------------------
# dynamic spawn positions across arena
# --------------------
def get_spawn_positions(num_players, avoid_zones=None):
    return generate_spread_positions(num_players, (160, core.canvas_width - 160), (140, core.canvas_height - 140), min_dist=240.0, avoid_zones=avoid_zones)

# --------------------
# player out of bounds safety check
# --------------------
def check_out_of_bounds(p_entry):
    body = p_entry["body"]
    px = body.position.x
    py = body.position.y
    if px < -60 or px > (core.canvas_width + 60) or py < -60 or py > (core.canvas_height + 60):
        return True, (960.0, 540.0)
    return False, None

# --------------------
# sawblade spawner with laser warning
# --------------------
def spawn_saw():
    cw = core.canvas_width
    ch = core.canvas_height

    # pick a random perimeter side offscreen
    side = random.choice(["top", "bottom", "left", "right"])
    offset = 120.0

    if side == "top":
        start_x = random.uniform(80, cw - 80)
        start_y = -offset
    elif side == "bottom":
        start_x = random.uniform(80, cw - 80)
        start_y = ch + offset
    elif side == "left":
        start_x = -offset
        start_y = random.uniform(80, ch - 80)
    else:
        start_x = cw + offset
        start_y = random.uniform(80, ch - 80)

    # pick a destination on the opposite / diagonal side to slice across playfield
    dest_candidates = []
    if side != "bottom":
        dest_candidates.append((random.uniform(80, cw - 80), ch + offset))
    if side != "top":
        dest_candidates.append((random.uniform(80, cw - 80), -offset))
    if side != "right":
        dest_candidates.append((cw + offset, random.uniform(80, ch - 80)))
    if side != "left":
        dest_candidates.append((-offset, random.uniform(80, ch - 80)))

    target_x, target_y = random.choice(dest_candidates)

    dx = target_x - start_x
    dy = target_y - start_y
    dist = math.hypot(dx, dy)
    if dist < 1.0:
        dist = 1.0
    dir_x = dx / dist
    dir_y = dy / dist

    # speed ramps up as match progresses with slower base pace
    elapsed = sliced_data["round_time"]
    base_spd = random.uniform(320.0, 440.0) + min(180.0, elapsed * 6.0)

    # warning duration before saw launches
    warn_time = max(1.1, 2.0 - elapsed * 0.02)

    sliced_data["saws"].append({
        "start": (start_x, start_y),
        "target": (target_x, target_y),
        "dir": (dir_x, dir_y),
        "total_dist": dist,
        "travelled": 0.0,
        "x": start_x,
        "y": start_y,
        "speed": base_spd,
        "state": "warning",
        "timer": warn_time,
        "warn_max": warn_time,
        "radius": 46.0,
        "sparks": []
    })

# --------------------
# bot ai steering avoidance for sliced
# --------------------
def get_ai_hazards():
    hazards = []
    for s in sliced_data.get("saws", []):
        if s["state"] == "flying":
            hazards.append({
                "type": "point",
                "pos": (s["x"], s["y"]),
                "radius": s["radius"] + 110.0,
                "weight": 4.0,
                "danger_level": 1.5
            })
    return hazards

def get_ai_target(bot_entry, alive_players):
    bx = bot_entry["body"].position.x
    by = bot_entry["body"].position.y

    # dodge nearby flying saws or warning beams
    for s in sliced_data.get("saws", []):
        if s["state"] == "flying":
            dist = math.hypot(bx - s["x"], by - s["y"])
            if dist < 260:
                # perpendicular dodge
                dx = bx - s["x"]
                dy = by - s["y"]
                d = max(1.0, math.hypot(dx, dy))
                return (bx + (dx / d) * 320, by + (dy / d) * 320)
    return None

def should_bot_dash(bot_entry, alive_players, mess_mod=None):
    bx = bot_entry["body"].position.x
    by = bot_entry["body"].position.y
    for s in sliced_data.get("saws", []):
        if s["state"] == "flying":
            dist = math.hypot(bx - s["x"], by - s["y"])
            if dist < 170:
                return True
    return False

# --------------------
# minigame update
# --------------------
def update(dt, player_bodies, player_kill=None, award_point=None, food_particles=None, **kwargs):
    sliced_data["round_time"] += dt
    # rotate saws the other way
    sliced_data["saw_spin_angle"] -= dt * 820.0
    elapsed = sliced_data["round_time"]

    # update crates physics
    update_crates_physics(sliced_data["crates"], dt)

    # sawblade spawn intervals decrease over time (more and more saws)
    sliced_data["spawn_timer"] -= dt
    spawn_interval = max(0.40, 1.40 - elapsed * 0.035)

    if sliced_data["spawn_timer"] <= 0:
        sliced_data["spawn_timer"] = spawn_interval
        spawn_saw()
        # occasionally spawn double or triple saws in later phase
        if elapsed > 12.0 and random.random() < 0.45:
            spawn_saw()
        if elapsed > 24.0 and random.random() < 0.35:
            spawn_saw()

    # update active sawblades
    alive_players = [p for p in player_bodies if p.get("alive")]
    active_saws = []

    import sound
    for s in sliced_data["saws"]:
        if s["state"] == "warning":
            s["timer"] -= dt
            if s["timer"] <= 0:
                s["state"] = "flying"
                sound.play("whoosh", volume=0.70)
            active_saws.append(s)
        elif s["state"] == "flying":
            step = s["speed"] * dt
            s["travelled"] += step
            s["x"] += s["dir"][0] * step
            s["y"] += s["dir"][1] * step

            sx = s["x"]
            sy = s["y"]
            sr = s["radius"]

            # check player slice collisions
            for p in alive_players:
                if not p.get("alive"):
                    continue
                pb = p["body"]
                p_dist = math.hypot(pb.position.x - sx, pb.position.y - sy)
                if p_dist < (sr + p["radius"]):
                    sound.play("smack", volume=1.0)
                    if food_particles is not None:
                        slice_colors = [(255, 45, 45), (255, 120, 30), p["color"]]
                        spawn_square_particles(food_particles, (sx, sy), slice_colors, count=36, speed_range=(120, 580), life=0.75)
                    if callable(player_kill):
                        player_kill(p, how="by a saw")
                    else:
                        p["alive"] = False

            # check push and sparks against crates
            for c in sliced_data["crates"]:
                cb = c["body"]
                c_dist = math.hypot(cb.position.x - sx, cb.position.y - sy)
                if c_dist < (sr + c["size"] // 2):
                    cb.apply_impulse_at_world_point((s["dir"][0] * 320, s["dir"][1] * 320), cb.position)
                    if food_particles is not None and random.random() < 0.35:
                        wood_colors = [(180, 120, 55), (140, 85, 35), (255, 200, 80)]
                        spawn_square_particles(food_particles, (sx, sy), wood_colors, count=6, speed_range=(60, 240), life=0.35)

            # keep saw alive until it exits the far end of its slice
            if s["travelled"] < (s["total_dist"] + 240.0):
                active_saws.append(s)

    sliced_data["saws"] = active_saws

# --------------------
# win condition
# --------------------
def check_winner(minigame_scores, player_bodies):
    alive = [p for p in player_bodies if p.get("alive")]
    if len(alive) == 1:
        return alive[0]["slot_idx"]
    return None

# --------------------
# background rendering with laser line animation
# --------------------
def render_background(surf):
    if bg_img:
        surf.blit(bg_img, (0, 0))
    else:
        surf.fill((20, 22, 28))

    # draw trajectory warning lines that shoot in, transition yellow to red, flash, then vanish on launch
    for s in sliced_data.get("saws", []):
        if s["state"] != "warning":
            continue

        p1 = s["start"]
        p2 = s["target"]
        warn_max = s.get("warn_max", 1.5)
        rem = max(0.0, s["timer"])
        elapsed = warn_max - rem
        progress = max(0.0, min(1.0, elapsed / max(0.001, warn_max)))

        # laser shoot-in reach animation over first 28% of warning
        reach = min(1.0, progress / 0.28)
        cur_end = (p1[0] + (p2[0] - p1[0]) * reach, p1[1] + (p2[1] - p1[1]) * reach)

        # transition from bright yellow to warning red
        color_prog = max(0.0, min(1.0, (progress - 0.20) / 0.55))
        r_val = 255
        g_val = int(235 * (1.0 - color_prog) + 30 * color_prog)
        b_val = int(40 * (1.0 - color_prog) + 30 * color_prog)

        # rapid blink flash during the final 32% of warning countdown
        is_flashing = (progress > 0.68)
        if is_flashing:
            flash_on = (int(rem * 16.0) % 2 == 0)
            if not flash_on:
                continue
            r_val, g_val, b_val = 255, 255, 255

        line_col = (r_val, g_val, b_val)
        pygame.draw.line(surf, line_col, p1, cur_end, 5 if is_flashing else 3)

        # bright energetic core
        core_col = (255, 255, 255)
        pygame.draw.line(surf, core_col, p1, cur_end, 1)

# --------------------
# foreground entities and sawblade rendering
# --------------------
def render_foreground(surf):
    # 1. render sawblade floor shadows underneath crates
    for s in sliced_data.get("saws", []):
        if s["state"] == "flying":
            sx = int(s["x"])
            sy = int(s["y"])
            sr = int(s["radius"])
            shadow_surf = pygame.Surface((sr * 2 + 16, sr + 12), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow_surf, (0, 0, 0, 110), (0, 0, sr * 2 + 16, sr + 12))
            surf.blit(shadow_surf, (sx - sr - 8, sy + 18))

    # 2. render crates (with crate shadows)
    render_arena_crates(surf, sliced_data["crates"])

    # 3. render flying sawblade sprites on top
    spin_ang = sliced_data["saw_spin_angle"]
    for s in sliced_data.get("saws", []):
        if s["state"] == "flying":
            sx = int(s["x"])
            sy = int(s["y"])

            if saw_img:
                rot_saw = pygame.transform.rotate(saw_img, spin_ang)
                surf.blit(rot_saw, rot_saw.get_rect(center=(sx, sy)))
            else:
                # fallback geometric sawblade
                pygame.draw.circle(surf, (225, 230, 240), (sx, sy), int(s["radius"]))
                pygame.draw.circle(surf, (180, 45, 45), (sx, sy), int(s["radius"]), width=5)
