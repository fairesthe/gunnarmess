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
    render_arena_crates,
    render_timer_bar,
    get_standard_spawn_positions,
    default_out_of_bounds,
    load_minigame_background,
    render_default_background,
    draw_drop_shadow
)

# --------------------
# minigame metadata
# --------------------
name = "zach attack"
description = "eat food to get bigger, biggest player wins when time runs out!"

# --------------------
# modular asset loading
# --------------------
res_dir = os.path.join(core.res_dir, "minigames", "zach_attack")
bg_img = load_minigame_background("zach_attack", core.res_dir)
food_imgs = []

for fn in ("food1.png", "food2.png", "food3.png"):
    fp = os.path.join(res_dir, fn)
    if os.path.exists(fp):
        raw_f = pygame.image.load(fp)
        food_imgs.append(raw_f)

# --------------------
# configuration and game rules
# --------------------
bounds = screen_bounds
round_duration = 30.0
uses_points = True
target_score = None
player_scale = 1.0

# --------------------
# game state
# --------------------
game_data = {
    "round_time": 0.0,
    "spawn_timer": 0.0,
    "foods": [],
    "player_sizes": {},
    "walls": [],
    "crates": []
}

# --------------------
# arena setup
# --------------------
def setup_arena(space):
    game_data["round_time"] = 0.0
    game_data["spawn_timer"] = 0.4
    game_data["foods"].clear()
    game_data["player_sizes"].clear()
    game_data["walls"].clear()

    # clean up any leftover crates in space
    for c in game_data.get("crates", []):
        try:
            space.remove(c["body"], c["shape"])
        except Exception:
            pass
    game_data["crates"].clear()

    # create screen bounding walls
    walls = create_screen_stage(space, elasticity=0.88, friction=0.25)
    game_data["walls"] = walls

    # spawn modular crates throughout arena
    game_data["crates"] = spawn_arena_crates(space, count=8, res_dir=core.res_dir)

    # pre-spawn initial batch of food across arena
    for _ in range(16):
        spawn_single_food()

    return walls

# --------------------
# spawn positions for players
# --------------------
def get_spawn_positions(num_players, avoid_zones=None):
    return get_standard_spawn_positions(num_players, margin=140, min_dist=220.0, avoid_zones=avoid_zones)

# --------------------
# food spawning helper
# --------------------
def spawn_single_food():
    pad = 140
    fx = random.uniform(bounds["left"] + pad, bounds["right"] - pad)
    fy = random.uniform(bounds["top"] + pad, bounds["bottom"] - pad)
    food_type = random.randint(0, len(food_imgs) - 1) if food_imgs else 0

    # food dimensions roughly 64x38
    base_w = 64
    base_h = 38
    f_rad = 22.0

    game_data["foods"].append({
        "x": fx,
        "y": fy,
        "type": food_type,
        "radius": f_rad,
        "w": base_w,
        "h": base_h,
        "bob": random.uniform(0.0, math.pi * 2),
        "scale": random.uniform(0.9, 1.1)
    })

# --------------------
# out of bounds safety check
# --------------------
def check_out_of_bounds(p_entry):
    return default_out_of_bounds(p_entry, bounds=bounds)

# --------------------
# bot ai targeting
# --------------------
def get_ai_target(bot_entry, alive_players):
    bx = bot_entry["body"].position.x
    by = bot_entry["body"].position.y
    bot_size = game_data["player_sizes"].get(bot_entry["slot_idx"], 1.0)

    # look for nearest food item
    foods = game_data["foods"]
    if foods:
        best_f = min(foods, key=lambda f: math.hypot(f["x"] - bx, f["y"] - by))
        return (best_f["x"], best_f["y"])

    # if no food target smaller opponents or wander
    smaller = [
        p for p in alive_players
        if p != bot_entry and p.get("alive") and game_data["player_sizes"].get(p["slot_idx"], 1.0) < bot_size
    ]
    if smaller:
        target_p = min(smaller, key=lambda p: math.hypot(p["body"].position.x - bx, p["body"].position.y - by))
        return (target_p["body"].position.x, target_p["body"].position.y)

    return (960.0, 540.0)

# --------------------
# per frame update
# --------------------
def update(dt, player_bodies, player_kill=None, award_point=None, food_particles=None, **kwargs):
    game_data["round_time"] += dt
    import sound

    # update crates physics
    update_crates_physics(game_data.get("crates", []), dt)

    # initialize baseline size for any newly joined player
    for p in player_bodies:
        slot = p["slot_idx"]
        if slot not in game_data["player_sizes"]:
            game_data["player_sizes"][slot] = 1.0

    # periodic food spawning
    game_data["spawn_timer"] -= dt
    max_foods = 24
    if game_data["spawn_timer"] <= 0.0:
        game_data["spawn_timer"] = random.uniform(0.6, 1.2)
        if len(game_data["foods"]) < max_foods:
            spawn_single_food()

    # animate food bobbing
    for f in game_data["foods"]:
        f["bob"] += dt * 3.0

    alive_players = [p for p in player_bodies if p.get("alive")]

    # food consumption collision check
    remaining_foods = []
    for f in game_data["foods"]:
        fx = f["x"]
        fy = f["y"] + math.sin(f["bob"]) * 4.0
        frad = f["radius"]
        eaten_by = None

        for p in alive_players:
            body = p["body"]
            prad = p.get("radius", 36.0)
            dist = math.hypot(body.position.x - fx, body.position.y - fy)
            if dist < (prad + frad):
                eaten_by = p
                break

        if eaten_by is not None:
            slot = eaten_by["slot_idx"]
            game_data["player_sizes"][slot] = game_data["player_sizes"].get(slot, 1.0) + 0.12

            # update physics shape and scale smoothly
            cur_size = game_data["player_sizes"][slot]
            new_radius = int(36 * cur_size)
            eaten_by["radius"] = new_radius
            eaten_by["scale"] = 0.88 * cur_size
            if eaten_by.get("shape"):
                eaten_by["shape"].unsafe_set_radius(new_radius)

            # update minigame score for hud
            if award_point is not None:
                award_point(slot, 1)

            # sound and crunch particle burst
            sound.play("smack", volume=0.85)
            if food_particles is not None:
                food_colors = [
                    (230, 80, 40),
                    (245, 175, 45),
                    (255, 230, 80),
                    (120, 200, 60),
                    eaten_by.get("color", (255, 200, 50))
                ]
                spawn_square_particles(food_particles, (fx, fy), food_colors, count=16, speed_range=(80, 340), life=0.55)
        else:
            remaining_foods.append(f)

    game_data["foods"] = remaining_foods

    # bigger players bump and shove smaller players harder
    for i in range(len(alive_players)):
        p1 = alive_players[i]
        b1 = p1["body"]
        s1 = game_data["player_sizes"].get(p1["slot_idx"], 1.0)
        r1 = p1.get("radius", 36.0)
        for j in range(i + 1, len(alive_players)):
            p2 = alive_players[j]
            b2 = p2["body"]
            s2 = game_data["player_sizes"].get(p2["slot_idx"], 1.0)
            r2 = p2.get("radius", 36.0)

            dx = b2.position.x - b1.position.x
            dy = b2.position.y - b1.position.y
            dist = math.hypot(dx, dy)
            min_dist = r1 + r2
            if 0.001 < dist < min_dist:
                nx = dx / dist
                ny = dy / dist
                # size difference determines extra knockback impulse
                diff = s1 - s2
                shove_strength = 240.0 * abs(diff)
                if shove_strength > 30.0:
                    if diff > 0:
                        b2.apply_impulse_at_world_point((nx * shove_strength, ny * shove_strength), b2.position)
                    else:
                        b1.apply_impulse_at_world_point((-nx * shove_strength, -ny * shove_strength), b1.position)

# --------------------
# win condition
# --------------------
def check_winner(minigame_scores, player_bodies):
    # winner is determined when match round timer expires
    if game_data["round_time"] < round_duration:
        return None

    # biggest player wins
    best_slot = None
    best_size = -1.0
    for p in player_bodies:
        slot = p["slot_idx"]
        size = game_data["player_sizes"].get(slot, 1.0)
        if size > best_size:
            best_size = size
            best_slot = slot

    return best_slot

# --------------------
# background rendering
# --------------------
def render_background(surf):
    render_default_background(surf, bg_img)

# --------------------
# foreground food and effects rendering
# --------------------
def render_foreground(surf):
    # render crates
    render_arena_crates(surf, game_data.get("crates", []))

    # draw all active food items
    for f in game_data["foods"]:
        fx = int(f["x"])
        fy = int(f["y"] + math.sin(f["bob"]) * 4.0)
        t = f["type"]
        scale = f["scale"]

        if food_imgs and t < len(food_imgs):
            raw = food_imgs[t]
            w = int(f["w"] * scale)
            h = int(f["h"] * scale)
            scaled = pygame.transform.scale(raw, (w, h))
            rect = scaled.get_rect(center=(fx, fy))

            # soft ground shadow under food
            draw_drop_shadow(surf, (rect.centerx, rect.bottom - 4), w - 8, 12, alpha=110)

            surf.blit(scaled, rect)
        else:
            # fallback procedural food pellet
            pygame.draw.circle(surf, (245, 180, 50), (fx, fy), int(f["radius"]))
            pygame.draw.circle(surf, (255, 240, 150), (fx, fy), int(f["radius"] * 0.6))

    # draw time remaining bar at the bottom with seconds above
    render_timer_bar(surf, game_data["round_time"], round_duration)
