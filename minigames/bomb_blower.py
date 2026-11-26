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
name = "bomb blower"
description = "dodge the bombs before they blow giant holes in the floor"

# --------------------
# modular asset loading
# --------------------
res_dir = os.path.join(core.res_dir, "minigames", "bomb_blower")
bg_img = None
bomb_img = None
hole_img = None

bg_path = os.path.join(res_dir, "background.png")
if os.path.exists(bg_path):
    raw_bg = pygame.image.load(bg_path)
    bg_img = pygame.transform.scale(raw_bg, (core.canvas_width, core.canvas_height))

bomb_path = os.path.join(res_dir, "bomb.png")
if os.path.exists(bomb_path):
    raw_bomb = pygame.image.load(bomb_path)
    # enlarged bomb sprite
    bomb_img = pygame.transform.scale(raw_bomb, (78, 78))

hole_path = os.path.join(res_dir, "hole.png")
if os.path.exists(hole_path):
    raw_hole = pygame.image.load(hole_path)
    # hole sprite is scaled dynamically or statically
    hole_img = raw_hole

# --------------------
# bomb blower minigame state
# --------------------
bounds = screen_bounds

bomb_data = {
    "round_time": 0.0,
    "drop_timer": 1.6,
    "crates": [],
    "bombs": [],
    "holes": [],
    "particles": [],
    "space": None
}

# --------------------
# arena setup
# --------------------
def setup_arena(space):
    bomb_data["space"] = space
    bomb_data["round_time"] = 0.0
    bomb_data["drop_timer"] = 1.4

    # clean up previous bombs
    for b in bomb_data["bombs"]:
        if b.get("body") and b.get("shape"):
            try:
                space.remove(b["body"], b["shape"])
            except Exception:
                pass
    bomb_data["bombs"].clear()
    bomb_data["holes"].clear()
    bomb_data["particles"].clear()

    # clean up previous crates
    for c in bomb_data["crates"]:
        try:
            space.remove(c["body"], c["shape"])
        except Exception:
            pass
    bomb_data["crates"].clear()

    # spawn modular crates across the full window stage
    bomb_data["crates"] = spawn_arena_crates(space, count=8, res_dir=core.res_dir)

    return create_screen_stage(space, elasticity=0.92, friction=0.25)

# --------------------
# dynamic spawn positions across arena
# --------------------
def get_spawn_positions(num_players, avoid_zones=None):
    left = bounds["left"] + 160
    right = bounds["right"] - 160
    top = bounds["top"] + 160
    bottom = bounds["bottom"] - 160
    return generate_spread_positions(num_players, (left, right), (top, bottom), min_dist=240.0, avoid_zones=avoid_zones)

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
# helper to spawn a bomb directly at player's feet as dynamic physics body
# --------------------
def spawn_bomb_at(bx, by):
    space = bomb_data.get("space")
    rad = 28.0
    mass = 2.4

    b_body = None
    b_shape = None
    if space is not None:
        moment = pymunk.moment_for_circle(mass, 0, rad)
        b_body = pymunk.Body(mass, moment)
        b_body.position = (bx, by)
        b_shape = pymunk.Circle(b_body, rad)
        # highly bouncable elastic physics
        b_shape.elasticity = 0.94
        b_shape.friction = 0.22
        space.add(b_body, b_shape)

    bomb_data["bombs"].append({
        "x": bx,
        "y": by,
        "body": b_body,
        "shape": b_shape,
        "state": "ticking",
        "fall_timer": 0.0,
        "fuse_timer": 2.85,
        "radius": rad
    })

# --------------------
# bot ai steering
# --------------------
def get_ai_target(bot_entry, alive_players):
    bx = bot_entry["body"].position.x
    by = bot_entry["body"].position.y

    # calculate avoidance vector from active holes and bombs
    repel_x = 0.0
    repel_y = 0.0

    # avoid existing holes
    for h in bomb_data.get("holes", []):
        dx = bx - h["x"]
        dy = by - h["y"]
        dist = math.hypot(dx, dy)
        danger_dist = h["radius"] + 80.0
        if dist < danger_dist and dist > 0.001:
            force = (danger_dist - dist) / danger_dist * 380.0
            repel_x += (dx / dist) * force
            repel_y += (dy / dist) * force

    # avoid ticking bombs that are about to blow
    for b in bomb_data.get("bombs", []):
        if b["state"] == "ticking" and b["fuse_timer"] < 0.9:
            dx = bx - b["x"]
            dy = by - b["y"]
            dist = math.hypot(dx, dy)
            danger_dist = 180.0
            if dist < danger_dist and dist > 0.001:
                force = (danger_dist - dist) / danger_dist * 450.0
                repel_x += (dx / dist) * force
                repel_y += (dy / dist) * force

    # if repelled move strongly away
    repel_len = math.hypot(repel_x, repel_y)
    if repel_len > 10.0:
        return (bx + repel_x, by + repel_y)

    # otherwise stay near safe central zones
    return (960.0, 540.0)

# --------------------
# per frame update
# --------------------
def update(dt, player_bodies, player_kill=None, award_point=None, food_particles=None, **kwargs):
    bomb_data["round_time"] += dt
    elapsed = bomb_data["round_time"]

    # update crates physics
    update_crates_physics(bomb_data["crates"], dt)

    alive_players = [p for p in player_bodies if p.get("alive")]

    # bomb spawn rate starts slow and gets very fast
    bomb_data["drop_timer"] -= dt
    spawn_interval = max(0.42, 1.95 - elapsed * 0.045)

    if bomb_data["drop_timer"] <= 0:
        bomb_data["drop_timer"] = spawn_interval
        # spawn bombs at each alive player position
        if alive_players:
            for pl in alive_players:
                pb = pl["body"]
                spawn_bomb_at(pb.position.x, pb.position.y)
        else:
            rx = random.uniform(bounds["left"] + 120, bounds["right"] - 120)
            ry = random.uniform(bounds["top"] + 100, bounds["bottom"] - 100)
            spawn_bomb_at(rx, ry)

    # update particles
    alive_particles = []
    for p in bomb_data["particles"]:
        p["life"] -= dt
        if p["life"] > 0:
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            alive_particles.append(p)
    bomb_data["particles"] = alive_particles

    active_bombs = []
    space = bomb_data.get("space")
    import sound
    for b in bomb_data["bombs"]:
        if b["state"] == "falling":
            b["fall_timer"] -= dt
            if b["fall_timer"] <= 0:
                b["state"] = "ticking"
                sound.play("smack", volume=0.55)
            active_bombs.append(b)
        elif b["state"] == "ticking":
            b["fuse_timer"] -= dt

            # sync position from physics body so bombs bounce around
            if b.get("body"):
                b["x"] = b["body"].position.x
                b["y"] = b["body"].position.y
                # apply linear friction damping
                b["body"].velocity *= (0.97 ** (dt * 60))

            bx = b["x"]
            by = b["y"]
            # fuse spark particles directly at bomb
            fuse_y = (by - b["radius"] - 8) if not bomb_img else (by - 36)
            bomb_data["particles"].append({
                "x": bx + random.uniform(-4, 4),
                "y": fuse_y,
                "vx": random.uniform(-40, 40),
                "vy": random.uniform(-70, -20),
                "life": 0.28,
                "max_life": 0.28,
                "color": random.choice([(255, 235, 70), (255, 120, 30), (255, 255, 255)]),
                "size": random.uniform(4, 7)
            })

            if b["fuse_timer"] <= 0:
                # remove physics body on detonation
                if space is not None and b.get("body") and b.get("shape"):
                    try:
                        space.remove(b["body"], b["shape"])
                    except Exception:
                        pass
                # detonation
                bx = b["x"]
                by = b["y"]
                sound.play("explosion", volume=0.95)

                # spawn explosion particles
                for _ in range(36):
                    ang = random.uniform(0, math.pi * 2)
                    spd = random.uniform(100, 550)
                    bomb_data["particles"].append({
                        "x": bx,
                        "y": by,
                        "vx": math.cos(ang) * spd,
                        "vy": math.sin(ang) * spd,
                        "life": random.uniform(0.35, 0.70),
                        "max_life": 0.70,
                        "color": random.choice([(255, 45, 45), (255, 160, 40), (255, 230, 70), (40, 40, 50)]),
                        "size": random.uniform(6, 14)
                    })

                if food_particles is not None:
                    boom_colors = [(255, 50, 50), (255, 180, 40), (80, 80, 90)]
                    spawn_square_particles(food_particles, (bx, by), boom_colors, count=32)

                # push nearby players with explosion shockwave
                for pl in alive_players:
                    body = pl["body"]
                    dx = body.position.x - bx
                    dy = body.position.y - by
                    d = math.hypot(dx, dy)
                    if d < 190.0 and d > 0.001:
                        f = (190.0 - d) * 4.5
                        body.apply_impulse_at_local_point((dx / d * f, dy / d * f))

                # push nearby crates
                for cr in bomb_data["crates"]:
                    cb = cr["body"]
                    dx = cb.position.x - bx
                    dy = cb.position.y - by
                    d = math.hypot(dx, dy)
                    if d < 220.0 and d > 0.001:
                        f = (220.0 - d) * 3.5
                        cb.apply_impulse_at_local_point((dx / d * f, dy / d * f))

                # leave a permanent gaping hole in the arena floor
                bomb_data["holes"].append({
                    "x": bx,
                    "y": by,
                    "radius": random.uniform(48.0, 58.0)
                })
            else:
                active_bombs.append(b)

    bomb_data["bombs"] = active_bombs

    # check if players step into holes and fall into the abyss
    for pl in alive_players:
        if not pl.get("alive"):
            continue
        body = pl["body"]
        px = body.position.x
        py = body.position.y

        for h in bomb_data["holes"]:
            dist = math.hypot(px - h["x"], py - h["y"])
            if dist < (h["radius"] * 0.72):
                # fell into hole
                sound.play("whoosh", volume=0.90)
                if food_particles is not None:
                    pcol = pl.get("color", (255, 200, 50))
                    spawn_square_particles(food_particles, (px, py), [(30, 30, 40), pcol], count=28)
                if callable(player_kill):
                    player_kill(pl, how="by a hole")
                else:
                    pl["alive"] = False
                break

# --------------------
# win condition
# --------------------
def check_winner(minigame_scores, player_bodies):
    alive = [p for p in player_bodies if p.get("alive")]
    if len(alive) == 1 and len(player_bodies) > 1:
        return alive[0]["slot_idx"]
    return None

# --------------------
# background render
# --------------------
def render_background(surf):
    if bg_img:
        surf.blit(bg_img, (0, 0))
    else:
        surf.fill((28, 25, 23))
        # arena tile grid fallback
        for x in range(0, core.canvas_width, 140):
            pygame.draw.line(surf, (38, 34, 30), (x, 0), (x, core.canvas_height), 1)
        for y in range(0, core.canvas_height, 140):
            pygame.draw.line(surf, (38, 34, 30), (0, y), (core.canvas_width, y), 1)

    # render gaping holes in the floor
    for h in bomb_data["holes"]:
        hx = int(h["x"])
        hy = int(h["y"])
        hr = int(h["radius"])
        h_diam = hr * 2

        if hole_img:
            scaled_hole = pygame.transform.scale(hole_img, (h_diam, h_diam))
            surf.blit(scaled_hole, (hx - hr, hy - hr))
        else:
            pygame.draw.circle(surf, (15, 12, 10), (hx, hy), hr + 5)
            pygame.draw.circle(surf, (4, 4, 6), (hx, hy), hr)
            inner_surf = pygame.Surface((hr * 2, hr * 2), pygame.SRCALPHA)
            pygame.draw.circle(inner_surf, (0, 0, 0, 180), (hr, hr), hr)
            surf.blit(inner_surf, (hx - hr, hy - hr))
            pygame.draw.circle(surf, (55, 48, 42), (hx, hy), hr + 2, width=2)

    # render crates
    render_arena_crates(surf, bomb_data["crates"])

# --------------------
# foreground render
# --------------------
def render_foreground(surf):
    # render particles
    for p in bomb_data["particles"]:
        alpha_factor = p["life"] / p["max_life"]
        size = int(p["size"] * alpha_factor)
        if size > 0:
            pygame.draw.rect(surf, p["color"], (int(p["x"] - size // 2), int(p["y"] - size // 2), size, size))

    # render falling and ticking bombs
    for b in bomb_data["bombs"]:
        bx = int(b["x"])
        by = int(b["y"])
        rad = int(b["radius"])

        if b["state"] == "falling":
            progress = max(0.0, b["fall_timer"] / 0.55)
            offset_y = int(progress * 180)
            shadow_rad = int(rad * (1.0 - progress * 0.5))

            # smaller landing shadow on ground
            shadow_w = int(shadow_rad * 2.2)
            shadow_h = int(shadow_rad * 1.1)
            shadow_surf = pygame.Surface((shadow_w, shadow_h), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow_surf, (0, 0, 0, 100), (0, 0, shadow_w, shadow_h))
            surf.blit(shadow_surf, (bx - shadow_w // 2, by - shadow_h // 2 + 10))

            # falling bomb sprite
            draw_y = by - offset_y
            if bomb_img:
                bw = bomb_img.get_width()
                bh = bomb_img.get_height()
                surf.blit(bomb_img, (bx - bw // 2, draw_y - bh // 2))
            else:
                pygame.draw.circle(surf, (35, 35, 45), (bx, draw_y), rad)
                pygame.draw.circle(surf, (60, 60, 75), (bx - 5, draw_y - 5), rad // 3)
                pygame.draw.line(surf, (160, 120, 60), (bx, draw_y - rad), (bx + 8, draw_y - rad - 8), 3)

        elif b["state"] == "ticking":
            # speed up pulse frequency as fuse runs down
            pulse_speed = 12.0 if b["fuse_timer"] > 1.2 else 22.0
            pulse = math.sin((2.85 - b["fuse_timer"]) * pulse_speed)

            # smaller tight ground shadow
            shadow_w = int(rad * 2.2)
            shadow_h = int(rad * 1.1)
            shadow_surf = pygame.Surface((shadow_w, shadow_h), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow_surf, (0, 0, 0, 115), (0, 0, shadow_w, shadow_h))
            surf.blit(shadow_surf, (bx - shadow_w // 2, by - shadow_h // 2 + 12))

            if bomb_img:
                scale_factor = 1.0 + pulse * 0.12
                bw = int(bomb_img.get_width() * scale_factor)
                bh = int(bomb_img.get_height() * scale_factor)
                scaled_b = pygame.transform.scale(bomb_img, (bw, bh))

                # smooth red tint when close to detonation (extended flashing duration)
                if b["fuse_timer"] < 1.35 and pulse > 0:
                    tint_ratio = min(1.0, pulse * 1.4)
                    red_tint = scaled_b.copy()
                    red_tint.fill((255, 45, 45, 255), special_flags=pygame.BLEND_RGBA_MULT)
                    red_tint.set_alpha(int(tint_ratio * 225))
                    drawn_b = scaled_b.copy()
                    drawn_b.blit(red_tint, (0, 0))
                    surf.blit(drawn_b, (bx - bw // 2, by - bh // 2))
                else:
                    surf.blit(scaled_b, (bx - bw // 2, by - bh // 2))
            else:
                draw_rad = int(rad + pulse * 2.5)
                body_color = (220, 45, 45) if (b["fuse_timer"] < 1.35 and pulse > 0) else (35, 35, 45)
                pygame.draw.circle(surf, body_color, (bx, by), draw_rad)
                pygame.draw.circle(surf, (80, 80, 95), (bx - 5, by - 5), draw_rad // 3)
                pygame.draw.line(surf, (160, 120, 60), (bx, by - draw_rad), (bx + 8, by - draw_rad - 8), 3)
                pygame.draw.circle(surf, (255, 230, 80), (bx + 8, by - draw_rad - 8), 5)
