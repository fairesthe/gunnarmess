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
name = "king of the crown"
description = "hold the crown for 15 seconds total to win"

# --------------------
# modular asset loading
# --------------------
res_dir = os.path.join(core.res_dir, "minigames", "king_of_the_crown")
bg_img = None
crown_img = None

bg_path = os.path.join(res_dir, "background.png")
if os.path.exists(bg_path):
    raw_bg = pygame.image.load(bg_path)
    bg_img = pygame.transform.scale(raw_bg, (core.canvas_width, core.canvas_height))

crown_path = os.path.join(res_dir, "crown.png")
if os.path.exists(crown_path):
    raw_crown = pygame.image.load(crown_path)
    # keep aspect ratio (30x24) -> crisp 50x40 without squishing
    crown_img = pygame.transform.scale(raw_crown, (50, 40))

# --------------------
# crown minigame state
# --------------------
bounds = screen_bounds
target_hold_time = 15.0

crown_data = {
    "x": 960.0,
    "y": 540.0,
    "holder_slot": None,
    "hold_times": {},
    "bob_timer": 0.0,
    "tag_cooldown": 0.0,
    "crates": [],
    "particles": [],
    "player_ref": []
}

# --------------------
# arena setup
# --------------------
def setup_arena(space):
    crown_data["holder_slot"] = None
    crown_data["hold_times"].clear()
    crown_data["bob_timer"] = 0.0
    crown_data["tag_cooldown"] = 0.0
    crown_data["particles"].clear()

    # ensure crown doesn't spawn under blooch or luna at center
    import game
    cur_mess = getattr(game, "current_mess", None)
    mess_name = getattr(cur_mess, "name", "").lower() if cur_mess else ""

    if "blooch" in mess_name or "luna" in mess_name:
        # spawn safely to the side
        crown_data["x"] = random.choice([520.0, 1400.0])
        crown_data["y"] = random.choice([340.0, 740.0])
    else:
        crown_data["x"] = 960.0
        crown_data["y"] = 540.0

    # clean up previous crates
    for c in crown_data["crates"]:
        try:
            space.remove(c["body"], c["shape"])
        except Exception:
            pass
    crown_data["crates"].clear()

    # spawn modular crates across window stage
    crown_data["crates"] = spawn_arena_crates(space, count=8, res_dir=core.res_dir)
    return create_screen_stage(space, elasticity=0.92, friction=0.25)

# --------------------
# dynamic spawn positions across screen
# --------------------
def get_spawn_positions(num_players, avoid_zones=None):
    left = bounds["left"] + 140
    right = bounds["right"] - 140
    top = bounds["top"] + 140
    bottom = bounds["bottom"] - 140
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
# bot ai steering
# --------------------
def get_ai_target(bot_entry, alive_players):
    bx = bot_entry["body"].position.x
    by = bot_entry["body"].position.y
    slot = bot_entry["slot_idx"]
    holder = crown_data.get("holder_slot")

    if slot == holder:
        rivals = [p for p in alive_players if p != bot_entry and p.get("alive")]
        if not rivals:
            return None
        nearest = min(rivals, key=lambda p: math.hypot(p["body"].position.x - bx, p["body"].position.y - by))
        nx = nearest["body"].position.x
        ny = nearest["body"].position.y
        dx = bx - nx
        dy = by - ny
        dist = math.hypot(dx, dy)
        if dist > 0.001:
            return (bx + (dx / dist) * 360, by + (dy / dist) * 360)
        return (960.0, 540.0)

    if holder is not None:
        holder_entry = next((p for p in alive_players if p["slot_idx"] == holder and p.get("alive")), None)
        if holder_entry:
            hb = holder_entry["body"]
            return (hb.position.x + hb.velocity.x * 0.16, hb.position.y + hb.velocity.y * 0.16)

    return (crown_data["x"], crown_data["y"])

# --------------------
# per frame update
# --------------------
def update(dt, player_bodies, player_kill=None, award_point=None, food_particles=None, **kwargs):
    crown_data["bob_timer"] += dt
    crown_data["player_ref"] = player_bodies
    if crown_data["tag_cooldown"] > 0:
        crown_data["tag_cooldown"] = max(0.0, crown_data["tag_cooldown"] - dt)

    update_crates_physics(crown_data["crates"], dt)

    # update sparkle particles
    alive_particles = []
    for p in crown_data["particles"]:
        p["life"] -= dt
        if p["life"] > 0:
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            alive_particles.append(p)
    crown_data["particles"] = alive_particles

    alive_players = [p for p in player_bodies if p.get("alive")]
    holder_slot = crown_data["holder_slot"]
    holder_entry = next((p for p in player_bodies if p["slot_idx"] == holder_slot and p.get("alive")), None)

    # if holder died or was killed by a mess transfer crown to an alive player immediately
    if holder_slot is not None and not holder_entry:
        if alive_players:
            # transfer crown to nearest survivor or random survivor
            survivor = random.choice(alive_players)
            crown_data["holder_slot"] = survivor["slot_idx"]
            holder_entry = survivor
            holder_slot = survivor["slot_idx"]
            crown_data["tag_cooldown"] = 0.2
        else:
            crown_data["holder_slot"] = None
            holder_slot = None

    import sound

    # accumulate hold time for the active king
    if holder_entry:
        slot = holder_entry["slot_idx"]
        crown_data["hold_times"][slot] = crown_data["hold_times"].get(slot, 0.0) + dt
        hb = holder_entry["body"]
        crown_data["x"] = hb.position.x
        crown_data["y"] = hb.position.y - 60

        # sparkle trail for current king
        if random.random() < 0.35:
            crown_data["particles"].append({
                "x": crown_data["x"] + random.uniform(-14, 14),
                "y": crown_data["y"] + random.uniform(-10, 10),
                "vx": random.uniform(-20, 20),
                "vy": random.uniform(-40, -10),
                "life": 0.45,
                "max_life": 0.45,
                "color": random.choice([(255, 230, 80), (255, 190, 40), (255, 255, 255)]),
                "size": random.uniform(3, 6)
            })

        # crown transfers on just touch
        if crown_data["tag_cooldown"] <= 0:
            hradius = holder_entry.get("radius", 28.0)
            for p in player_bodies:
                if p["slot_idx"] == holder_slot or not p.get("alive"):
                    continue
                pb = p["body"]
                pradius = p.get("radius", 28.0)
                dist = math.hypot(pb.position.x - hb.position.x, pb.position.y - hb.position.y)
                if dist < (hradius + pradius + 8.0):
                    # transfer on touch
                    crown_data["holder_slot"] = p["slot_idx"]
                    crown_data["tag_cooldown"] = 0.25

                    # burst particles
                    if food_particles is not None:
                        spawn_square_particles(food_particles, ((hb.position.x + pb.position.x) * 0.5, (hb.position.y + pb.position.y) * 0.5), (255, 220, 50), count=14)

                    try:
                        sound.play("hit", volume=0.8)
                    except Exception:
                        pass
                    break
    else:
        # crown is loose on the floor
        cx = crown_data["x"]
        cy = crown_data["y"]
        for p in player_bodies:
            if not p.get("alive"):
                continue
            pb = p["body"]
            prad = p.get("radius", 28.0)
            dist = math.hypot(pb.position.x - cx, pb.position.y - cy)
            if dist < (prad + 26.0):
                # pick up crown on touch
                crown_data["holder_slot"] = p["slot_idx"]
                crown_data["tag_cooldown"] = 0.25
                if food_particles is not None:
                    spawn_square_particles(food_particles, (cx, cy), (255, 230, 70), count=16)
                try:
                    sound.play("score", volume=0.85)
                except Exception:
                    pass
                break

# --------------------
# win condition
# --------------------
def check_winner(minigame_scores, player_bodies):
    for slot, hold_time in crown_data["hold_times"].items():
        if hold_time >= target_hold_time:
            return slot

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
        surf.fill((24, 20, 32))
        for gx in range(int(bounds["left"]), int(bounds["right"]), 120):
            pygame.draw.line(surf, (34, 28, 46), (gx, bounds["top"]), (gx, bounds["bottom"]), 1)
        for gy in range(int(bounds["top"]), int(bounds["bottom"]), 120):
            pygame.draw.line(surf, (34, 28, 46), (bounds["left"], gy), (bounds["right"], gy), 1)

    render_arena_crates(surf, crown_data["crates"])

# --------------------
# --------------------
# helper to create outlined crown surface
# --------------------
def get_outlined_crown(base_img, outline_col):
    if not base_img:
        return None
    mask = pygame.mask.from_surface(base_img)
    w, h = base_img.get_size()
    surf = pygame.Surface((w + 6, h + 6), pygame.SRCALPHA)
    for ox in range(7):
        for oy in range(7):
            if (ox - 3)**2 + (oy - 3)**2 <= 9:
                m_surf = mask.to_surface(setcolor=outline_col, unsetcolor=(0, 0, 0, 0))
                surf.blit(m_surf, (ox, oy))
    surf.blit(base_img, (3, 3))
    return surf

# --------------------
# foreground render
# --------------------
def render_foreground(surf, player_bodies=None, **kwargs):
    players = player_bodies if player_bodies is not None else crown_data.get("player_ref", [])
    # render particles
    for p in crown_data["particles"]:
        alpha_factor = p["life"] / p["max_life"]
        size = int(p["size"] * alpha_factor)
        if size > 0:
            pygame.draw.rect(surf, p["color"], (int(p["x"] - size // 2), int(p["y"] - size // 2), size, size))

    holder_slot = crown_data["holder_slot"]
    holder_p = next((p for p in players if p["slot_idx"] == holder_slot and p.get("alive")), None) if holder_slot is not None else None

    # render crown sprite
    if holder_slot is None:
        float_y = crown_data["y"] + math.sin(crown_data["bob_timer"] * 4.0) * 8.0
        if crown_img:
            # gold neutral outline when on floor
            out_crown = get_outlined_crown(crown_img, (255, 235, 80))
            c_rect = out_crown.get_rect(center=(int(crown_data["x"]), int(float_y)))
            surf.blit(out_crown, c_rect)
        else:
            pygame.draw.circle(surf, (255, 215, 30), (int(crown_data["x"]), int(float_y)), 22)
    else:
        float_y = crown_data["y"] + math.sin(crown_data["bob_timer"] * 6.0) * 3.0
        p_accent = holder_p.get("color", (255, 215, 40)) if holder_p else (255, 215, 40)
        if crown_img:
            # player accent outline when worn by player
            out_crown = get_outlined_crown(crown_img, p_accent)
            c_rect = out_crown.get_rect(center=(int(crown_data["x"]), int(float_y)))
            surf.blit(out_crown, c_rect)
        else:
            pygame.draw.circle(surf, p_accent, (int(crown_data["x"]), int(float_y)), 20)

    # overhead crown completion progress bars and seconds left above player name tag
    if players:
        for p in players:
            if not p.get("alive"):
                continue
            body = p["body"]
            slot = p["slot_idx"]
            px = body.position.x
            py = body.position.y
            prad = p.get("radius", 28.0)

            hold_time = crown_data["hold_times"].get(slot, 0.0)
            pct = min(1.0, max(0.0, hold_time / target_hold_time))
            time_left = max(0.0, target_hold_time - hold_time)

            # bar dimensions - larger, positioned above the player's name tag (name tag top is py - prad - 36)
            bar_w = 90
            bar_h = 10
            bar_x = int(px - bar_w // 2 - 20)
            bar_y = int(py - prad - 52)

            # background box with border
            pygame.draw.rect(surf, (16, 14, 22), (bar_x - 1, bar_y - 1, bar_w + 2, bar_h + 2))
            pygame.draw.rect(surf, (60, 54, 76), (bar_x - 1, bar_y - 1, bar_w + 2, bar_h + 2), 1)

            # filled completion bar
            fill_w = int(bar_w * pct)
            if fill_w > 0:
                p_col = p.get("color", (255, 215, 40))
                pygame.draw.rect(surf, p_col, (bar_x, bar_y, fill_w, bar_h))

            # time remaining text next to progress bar
            time_txt = f"{time_left:.1f}s"
            sec_surf = core.font_tiny.render(time_txt, True, core.text_main)
            surf.blit(sec_surf, (bar_x + bar_w + 6, bar_y - 2))
