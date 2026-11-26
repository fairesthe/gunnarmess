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
name = "the big ketchup laser"
description = "hide behind crates to survive the giant rotating ketchup laser"

# --------------------
# modular asset loading
# --------------------
res_dir = os.path.join(core.res_dir, "minigames", "ketchup_laser")
bg_img = None
bottle_img = None

bg_path = os.path.join(res_dir, "background.png")
if os.path.exists(bg_path):
    raw_bg = pygame.image.load(bg_path)
    bg_img = pygame.transform.scale(raw_bg, (core.canvas_width, core.canvas_height))

bottle_path = os.path.join(res_dir, "ketchup_laser.png")
if os.path.exists(bottle_path):
    raw_bottle = pygame.image.load(bottle_path)
    # enlarged ketchup bottle sprite
    bottle_img = pygame.transform.scale(raw_bottle, (120, 120))

# --------------------
# ketchup laser state
# --------------------
bounds = screen_bounds
warmup_duration = 3.0

laser_data = {
    "round_time": 0.0,
    "emitter_x": 960.0,
    "emitter_y": 540.0,
    "angle": 0.0,
    "rot_dir": 1.0,
    "switch_timer": 12.0,
    "hit_dist": 2200.0,
    "crates": [],
    "particles": [],
    "sizzle_timer": 0.0,
    "sizzle_channel": None,
    "bottle_body": None,
    "bottle_shape": None,
    "touch_timers": {}
}

# --------------------
# arena setup
# --------------------
def setup_arena(space):
    try:
        import sound
        sound.stop("sizzle")
        sound.stop_sizzle()
        if laser_data.get("sizzle_channel"):
            laser_data["sizzle_channel"].stop()
    except Exception:
        pass

    laser_data["round_time"] = 0.0
    laser_data["emitter_x"] = 960.0
    laser_data["emitter_y"] = 540.0
    laser_data["angle"] = random.uniform(0, math.pi * 2)
    laser_data["rot_dir"] = random.choice([-1.0, 1.0])
    laser_data["switch_timer"] = random.uniform(10.0, 15.0)
    laser_data["hit_dist"] = 2200.0
    laser_data["particles"].clear()
    laser_data["sizzle_timer"] = 0.0
    laser_data["sizzle_channel"] = None
    laser_data["touch_timers"].clear()

    # clean up previous bottle body and shape
    if laser_data.get("bottle_shape") and laser_data.get("bottle_body"):
        try:
            space.remove(laser_data["bottle_body"], laser_data["bottle_shape"])
        except Exception:
            pass

    # bottle kinematic body so players collide with the ketchup bottle
    b_body = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
    b_body.position = (960.0, 540.0)
    b_shape = pymunk.Circle(b_body, 50.0)
    b_shape.elasticity = 0.95
    b_shape.friction = 0.40
    space.add(b_body, b_shape)
    laser_data["bottle_body"] = b_body
    laser_data["bottle_shape"] = b_shape

    # clean up previous crates
    for c in laser_data["crates"]:
        try:
            space.remove(c["body"], c["shape"])
        except Exception:
            pass
    laser_data["crates"].clear()

    # spawn extra crates so players have plenty of cover
    laser_data["crates"] = spawn_arena_crates(space, count=10, res_dir=core.res_dir)

    return create_screen_stage(space, elasticity=0.92, friction=0.25)

def cleanup(space=None):
    stop_laser_sizzle()

# --------------------
# dynamic spawn positions across arena
# --------------------
def get_spawn_positions(num_players, avoid_zones=None):
    left = bounds["left"] + 180
    right = bounds["right"] - 180
    top = bounds["top"] + 180
    bottom = bounds["bottom"] - 180
    center_avoid = [{"x": 960.0, "y": 540.0, "radius": 180.0}]
    if avoid_zones:
        center_avoid.extend(avoid_zones)
    return generate_spread_positions(num_players, (left, right), (top, bottom), min_dist=240.0, avoid_zones=center_avoid)

# --------------------
# player out of bounds safety check
# --------------------
def check_out_of_bounds(p_entry):
    body = p_entry["body"]
    px = body.position.x
    py = body.position.y
    left = bounds["left"]
    top = bounds["top"]
    right = bounds["right"]
    bottom = bounds["bottom"]

    if px < (left - 60) or px > (right + 60) or py < (top - 60) or py > (bottom + 60):
        return True, (960.0, 540.0)
    return False, None

# --------------------
# bot ai steering
# --------------------
def get_ai_target(bot_entry, alive_players):
    bx = bot_entry["body"].position.x
    by = bot_entry["body"].position.y
    ex = laser_data["emitter_x"]
    ey = laser_data["emitter_y"]

    crates = laser_data.get("crates", [])
    if not crates:
        return (960.0, 540.0)

    best_cover = None
    best_dist = 999999.0

    # add slight random variation in chosen cover crates
    candidates = []
    for cr in crates:
        cb = cr["body"]
        cx = cb.position.x
        cy = cb.position.y
        d_emitter = math.hypot(cx - ex, cy - ey)
        if d_emitter > 40.0:
            dir_x = (cx - ex) / d_emitter
            dir_y = (cy - ey) / d_emitter
            # add small random jitter to hiding spot behind crate
            safe_x = cx + dir_x * (cr["size"] * 0.75 + random.uniform(20.0, 45.0))
            safe_y = cy + dir_y * (cr["size"] * 0.75 + random.uniform(20.0, 45.0))

            dist_to_bot = math.hypot(safe_x - bx, safe_y - by)
            candidates.append((dist_to_bot, (safe_x, safe_y)))

    if candidates:
        candidates.sort(key=lambda c: c[0])
        # pick between top 2 nearest crates for variety
        pick_pool = candidates[:min(2, len(candidates))]
        return random.choice(pick_pool)[1]
    return (960.0, 540.0)

# --------------------
# per frame update
# --------------------
def update(dt, player_bodies, player_kill=None, award_point=None, food_particles=None, **kwargs):
    laser_data["round_time"] += dt
    elapsed = laser_data["round_time"]

    # update crates
    update_crates_physics(laser_data["crates"], dt)

    # smooth random wandering of emitter center across arena as time passes
    drift_amt = min(1.0, max(0.0, (elapsed - 2.0) / 10.0))
    laser_data["emitter_x"] = 960.0 + (math.sin(elapsed * 0.42) * 360.0 + math.sin(elapsed * 1.05) * 160.0) * drift_amt
    laser_data["emitter_y"] = 540.0 + (math.cos(elapsed * 0.36) * 220.0 + math.cos(elapsed * 0.85) * 120.0) * drift_amt

    # keep pymunk collision bottle body synced to emitter position
    if laser_data.get("bottle_body"):
        laser_data["bottle_body"].position = (laser_data["emitter_x"], laser_data["emitter_y"])

    # countdown timer to randomly reverse rotation direction every 10 to 15 seconds
    laser_data["switch_timer"] -= dt
    if laser_data["switch_timer"] <= 0.0:
        laser_data["rot_dir"] = -laser_data.get("rot_dir", 1.0)
        laser_data["switch_timer"] = random.uniform(10.0, 15.0)

    # laser sweeps continuously with accelerating rotation and random direction switches
    rot_speed = (0.85 + min(1.15, elapsed * 0.038)) * laser_data.get("rot_dir", 1.0)
    laser_data["angle"] = (laser_data["angle"] + rot_speed * dt) % (math.pi * 2)

    ex = laser_data["emitter_x"]
    ey = laser_data["emitter_y"]
    ang = laser_data["angle"]
    dir_x = math.cos(ang)
    dir_y = math.sin(ang)

    # laser waits a few seconds before turning on
    laser_active = elapsed >= warmup_duration

    # raycast against all crates to find earliest beam blockage
    max_dist = 2200.0
    hit_dist = max_dist
    hit_crate = None

    if laser_active:
        for cr in laser_data["crates"]:
            cb = cr["body"]
            cx = cb.position.x
            cy = cb.position.y
            cr_r = cr["size"] * 0.62

            to_cx = cx - ex
            to_cy = cy - ey
            t_proj = to_cx * dir_x + to_cy * dir_y
            if t_proj > 0:
                perp_sq = (to_cx * to_cx + to_cy * to_cy) - (t_proj * t_proj)
                if perp_sq <= (cr_r * cr_r):
                    perp_d = math.sqrt(max(0.0, perp_sq))
                    d_entry = max(0.0, t_proj - math.sqrt(max(0.0, cr_r * cr_r - perp_d * perp_d)))
                    if d_entry < hit_dist:
                        hit_dist = d_entry
                        hit_crate = cr

    laser_data["hit_dist"] = hit_dist

    # push the hit crate slightly along beam trajectory
    if hit_crate is not None:
        c_body = hit_crate["body"]
        push_force = 180.0 * dt
        c_body.apply_impulse_at_local_point((dir_x * push_force, dir_y * push_force))

    # update particles
    alive_particles = []
    for p in laser_data["particles"]:
        p["life"] -= dt
        if p["life"] > 0:
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            alive_particles.append(p)
    laser_data["particles"] = alive_particles

    import sound
    if laser_active and hit_dist < max_dist:
        bx = ex + dir_x * hit_dist
        by = ey + dir_y * hit_dist
        laser_data["sizzle_timer"] -= dt
        if laser_data["sizzle_timer"] <= 0:
            laser_data["sizzle_timer"] = 0.28
            sound.play("sizzle", volume=0.85)

        for _ in range(2):
            spark_ang = ang + math.pi + random.uniform(-0.8, 0.8)
            spd = random.uniform(60, 240)
            laser_data["particles"].append({
                "x": bx,
                "y": by,
                "vx": math.cos(spark_ang) * spd,
                "vy": math.sin(spark_ang) * spd,
                "life": random.uniform(0.18, 0.35),
                "max_life": 0.35,
                "color": random.choice([(255, 60, 40), (255, 210, 40), (255, 255, 255)]),
                "size": random.uniform(3, 7)
            })

    # check player intersection with laser beam
    beam_half_w = 20.0
    alive_players = [p for p in player_bodies if p.get("alive")]
    touch_timers = laser_data["touch_timers"]

    for pl in alive_players:
        slot = pl["slot_idx"]
        if not pl.get("alive"):
            touch_timers.pop(slot, None)
            continue

        body = pl["body"]
        px = body.position.x
        py = body.position.y
        prad = pl.get("radius", 28.0)

        is_touching = False
        if laser_active:
            to_px = px - ex
            to_py = py - ey
            t_p = to_px * dir_x + to_py * dir_y

            if 0 < t_p < hit_dist:
                perp_sq = (to_px * to_px + to_py * to_py) - (t_p * t_p)
                if perp_sq >= 0:
                    perp_d = math.sqrt(perp_sq)
                    if perp_d < (beam_half_w + prad):
                        is_touching = True

        if is_touching:
            touch_timers[slot] = touch_timers.get(slot, 0.0) + dt
            if random.random() < 0.3:
                sound.play("sizzle", volume=0.75)

            # must touch player for at least 0.10 seconds before killing
            if touch_timers[slot] >= 0.10:
                sound.play("explosion", volume=0.75)

                pcol = pl.get("color", (255, 40, 40))
                ketchup_colors = [(220, 25, 25), (255, 65, 45), pcol]
                if food_particles is not None:
                    spawn_square_particles(food_particles, (px, py), ketchup_colors, count=40, speed_range=(120, 640), life=0.8)

                if callable(player_kill):
                    player_kill(pl, how="by the ketchup laser")
                else:
                    pl["alive"] = False
                touch_timers.pop(slot, None)
        else:
            # reset or decrease touch timer if player escaped beam
            if slot in touch_timers:
                touch_timers[slot] = max(0.0, touch_timers[slot] - dt * 2.0)

# --------------------
# win condition
# --------------------
def check_winner(minigame_scores, player_bodies):
    alive = [p for p in player_bodies if p.get("alive")]
    if len(alive) <= 1 and len(player_bodies) > 1:
        # stop sizzle sound properly when round concludes
        stop_laser_sizzle()
        if len(alive) == 1:
            return alive[0]["slot_idx"]
    return None

def stop_laser_sizzle():
    try:
        import sound
        sound.stop_sizzle()
        sound.stop("sizzle")
        if laser_data.get("sizzle_channel"):
            laser_data["sizzle_channel"].stop()
            laser_data["sizzle_channel"] = None
    except Exception:
        pass

# --------------------
# background render
# --------------------
def render_background(surf):
    if bg_img:
        surf.blit(bg_img, (0, 0))
    else:
        surf.fill((25, 22, 26))
        for x in range(0, core.canvas_width, 140):
            pygame.draw.line(surf, (35, 30, 36), (x, 0), (x, core.canvas_height), 1)
        for y in range(0, core.canvas_height, 140):
            pygame.draw.line(surf, (35, 30, 36), (0, y), (core.canvas_width, y), 1)

    # render crates
    render_arena_crates(surf, laser_data["crates"])

# --------------------
# foreground render
# --------------------
def render_foreground(surf):
    ex = laser_data["emitter_x"]
    ey = laser_data["emitter_y"]
    ang = laser_data["angle"]
    dir_x = math.cos(ang)
    dir_y = math.sin(ang)
    hit_dist = laser_data["hit_dist"]
    elapsed = laser_data["round_time"]
    laser_active = elapsed >= warmup_duration

    beam_end_x = ex + dir_x * hit_dist
    beam_end_y = ey + dir_y * hit_dist

    if laser_active:
        # render big thick ketchup laser beam
        pygame.draw.line(surf, (160, 20, 20), (ex, ey), (beam_end_x, beam_end_y), 44)
        pygame.draw.line(surf, (240, 35, 35), (ex, ey), (beam_end_x, beam_end_y), 26)
        pygame.draw.line(surf, (255, 225, 160), (ex, ey), (beam_end_x, beam_end_y), 10)
        pygame.draw.line(surf, (255, 255, 255), (ex, ey), (beam_end_x, beam_end_y), 4)
    else:
        # thin warning aiming laser while warming up
        pulse = math.sin(elapsed * 12.0)
        if pulse > 0:
            pygame.draw.line(surf, (255, 60, 60), (ex, ey), (beam_end_x, beam_end_y), 2)

    # render sizzle sparks
    for p in laser_data["particles"]:
        alpha_factor = p["life"] / p["max_life"]
        size = int(p["size"] * alpha_factor)
        if size > 0:
            pygame.draw.rect(surf, p["color"], (int(p["x"] - size // 2), int(p["y"] - size // 2), size, size))

    # render ketchup laser bottle sprite
    turret_r = 38
    shadow_surf = pygame.Surface((turret_r * 4, turret_r * 2), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow_surf, (0, 0, 0, 150), (0, 0, turret_r * 4, turret_r * 2))
    surf.blit(shadow_surf, (int(ex - turret_r * 2), int(ey - turret_r * 0.4)))

    if bottle_img:
        # rotate ketchup bottle sprite towards current aim angle
        rot_deg = -math.degrees(ang) - 90.0
        rotated_bottle = pygame.transform.rotate(bottle_img, rot_deg)
        surf.blit(rotated_bottle, rotated_bottle.get_rect(center=(int(ex), int(ey))))
    else:
        pygame.draw.circle(surf, (45, 45, 55), (int(ex), int(ey)), turret_r + 6)
        pygame.draw.circle(surf, (70, 70, 85), (int(ex), int(ey)), turret_r)
        nx = ex + dir_x * 54
        ny = ey + dir_y * 54
        pygame.draw.line(surf, (200, 30, 30), (ex, ey), (nx, ny), 18)
        pygame.draw.circle(surf, (210, 35, 35), (int(ex), int(ey)), turret_r - 12)
