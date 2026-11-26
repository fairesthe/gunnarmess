import os
import math
import random
import pygame
import core

# --------------------
# mess metadata
# --------------------
name = "Luna!"
description = "watch out for the hungry dog"
accent_color = (255, 175, 45)
weight = 12.5

# --------------------
# modular asset loading
# --------------------
luna_img = None
luna_path = os.path.join(core.res_dir, "messes", "luna.png")
if not os.path.exists(luna_path):
    luna_path = os.path.join(core.res_dir, "luna.png")
if os.path.exists(luna_path):
    raw_luna = pygame.image.load(luna_path)
    lw, lh = raw_luna.get_size()
    target_h = 130
    target_w = int(lw * (target_h / lh))
    luna_surf = pygame.Surface(raw_luna.get_size(), pygame.SRCALPHA)
    luna_surf.blit(raw_luna, (0, 0))
    luna_img = pygame.transform.scale(luna_surf, (target_w, target_h))

# --------------------
# luna hazard state
# --------------------
luna_data = {
    "active": False,
    "x": 960.0,
    "y": 540.0,
    "state": "idle",
    "timer": 2.5,
    "target_pos": (960.0, 540.0),
    "dart_dir": (0.0, 0.0),
    "dart_distance": 0.0,
    "dart_travelled": 0.0,
    "speed": 1650.0,
    "trail": []
}

# --------------------
# round initialization
# --------------------
def init_round(space, active_players):
    luna_data["active"] = True
    # random starting position across the arena
    luna_data["x"] = random.uniform(300.0, 1620.0)
    luna_data["y"] = random.uniform(220.0, 860.0)
    luna_data["state"] = "idle"
    luna_data["timer"] = random.uniform(1.2, 1.8)
    luna_data["trail"].clear()

# --------------------
# round update and insta kill
# --------------------
def update(dt, player_bodies, player_kill=None, **kwargs):
    if not luna_data["active"]:
        return

    if luna_data["state"] == "idle":
        luna_data["timer"] -= dt
        if luna_data["timer"] <= 0.0:
            alive = [p for p in player_bodies if p["alive"]]
            if alive:
                target_p = random.choice(alive)
                tx = target_p["body"].position.x
                ty = target_p["body"].position.y
            else:
                tx = random.uniform(300, 1500)
                ty = random.uniform(200, 900)
            luna_data["target_pos"] = (tx, ty)
            luna_data["state"] = "telegraph"
            luna_data["timer"] = 1.15

    elif luna_data["state"] == "telegraph":
        luna_data["timer"] -= dt
        if luna_data["timer"] <= 0.0:
            sx, sy = luna_data["x"], luna_data["y"]
            tx, ty = luna_data["target_pos"]
            dx = tx - sx
            dy = ty - sy
            dist = math.hypot(dx, dy)
            if dist > 1.0:
                nx = dx / dist
                ny = dy / dist
            else:
                nx, ny = 1.0, 0.0
            luna_data["dart_dir"] = (nx, ny)
            luna_data["dart_distance"] = dist
            luna_data["dart_travelled"] = 0.0
            luna_data["state"] = "darting"

            import sound
            sound.play("luna_jump", volume=0.85)

    elif luna_data["state"] == "darting":
        step = luna_data["speed"] * dt
        luna_data["x"] += luna_data["dart_dir"][0] * step
        luna_data["y"] += luna_data["dart_dir"][1] * step
        luna_data["dart_travelled"] += step

        luna_data["trail"].append({
            "x": luna_data["x"],
            "y": luna_data["y"],
            "life": 0.22,
            "max_life": 0.22
        })

        if (luna_data["x"] < 120 or luna_data["x"] > 1800 or
            luna_data["y"] < 100 or luna_data["y"] > 980 or
            luna_data["dart_travelled"] >= luna_data["dart_distance"]):
            luna_data["x"] = max(160, min(1740, luna_data["x"]))
            luna_data["y"] = max(140, min(940, luna_data["y"]))
            luna_data["state"] = "idle"
            luna_data["timer"] = random.uniform(1.8, 3.0)

    for tr in luna_data["trail"]:
        tr["life"] -= dt
    luna_data["trail"] = [tr for tr in luna_data["trail"] if tr["life"] > 0]

    # insta killing anyone she touches
    lx, ly = luna_data["x"], luna_data["y"]
    hit_r = 44.0
    for p_entry in player_bodies:
        if p_entry["alive"]:
            body = p_entry["body"]
            px, py = body.position.x, body.position.y
            dist = math.hypot(px - lx, py - ly)
            if dist < (hit_r + p_entry["radius"]):
                if callable(player_kill):
                    player_kill(p_entry, how="by Luna")
                else:
                    p_entry["alive"] = False

# --------------------
# entity rendering
# --------------------
def render_entities(surf):
    if not luna_data["active"]:
        return

    # red x telegraph marker
    if luna_data["state"] == "telegraph":
        tx, ty = luna_data["target_pos"]
        pulse = 0.5 + 0.5 * math.sin(luna_data["timer"] * 18.0)
        arm = int(42 + 8 * pulse)
        pygame.draw.line(surf, (240, 45, 45, 120), (int(luna_data["x"]), int(luna_data["y"])), (int(tx), int(ty)), 2)
        pygame.draw.circle(surf, (245, 40, 40), (int(tx), int(ty)), int(arm * 1.3), width=3)
        pygame.draw.line(surf, (255, 30, 30), (tx - arm, ty - arm), (tx + arm, ty + arm), 8)
        pygame.draw.line(surf, (255, 30, 30), (tx - arm, ty + arm), (tx + arm, ty - arm), 8)

    # ghost afterimage trail
    for tr in luna_data["trail"]:
        ratio = tr["life"] / tr["max_life"]
        alpha = int(120 * ratio)
        if alpha > 0 and luna_img:
            ghost = luna_img.copy()
            ghost.set_alpha(alpha)
            surf.blit(ghost, ghost.get_rect(center=(int(tr["x"]), int(tr["y"]))))

    # shadow and luna sprite
    lx, ly = int(luna_data["x"]), int(luna_data["y"])
    shadow_surf = pygame.Surface((70, 32), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow_surf, (10, 12, 16, 140), (0, 0, 70, 32))
    surf.blit(shadow_surf, (lx - 35, ly + 46))

    if luna_img:
        if luna_data["state"] == "darting":
            ang = -math.degrees(math.atan2(luna_data["dart_dir"][1], luna_data["dart_dir"][0])) - 90
            rot_luna = pygame.transform.rotate(luna_img, ang)
            surf.blit(rot_luna, rot_luna.get_rect(center=(lx, ly)))
        else:
            surf.blit(luna_img, luna_img.get_rect(center=(lx, ly)))
    else:
        pygame.draw.circle(surf, (220, 40, 40), (lx, ly), 44)

# --------------------
# modular bot flee hazards
# --------------------
def get_ai_hazards():
    if not luna_data["active"]:
        return []

    hazards = []
    lx, ly = luna_data["x"], luna_data["y"]

    if luna_data["state"] == "telegraph":
        tx, ty = luna_data["target_pos"]
        hazards.append({
            "type": "point",
            "pos": (tx, ty),
            "radius": 320,
            "weight": 3.5,
            "danger_level": 2.0
        })

    hazards.append({
        "type": "point",
        "pos": (lx, ly),
        "radius": 260,
        "weight": 2.5,
        "danger_level": 1.5
    })

    return hazards
