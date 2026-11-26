import os
import math
import random
import pygame
import pymunk
import core

# --------------------
# mess metadata
# --------------------
name = "Portals!"
description = "teleport across the arena"
accent_color = (65, 145, 255)
weight = 12.0

# --------------------
# modular asset loading
# --------------------
base_portal_img = None
portal_w = 90
portal_h = 160

portal_path = os.path.join(core.res_dir, "messes", "portal.png")
if not os.path.exists(portal_path):
    portal_path = os.path.join(core.res_dir, "messes", "portals", "blue.png")

if os.path.exists(portal_path):
    raw_portal = pygame.image.load(portal_path)
    p_surf = pygame.Surface(raw_portal.get_size(), pygame.SRCALPHA)
    p_surf.blit(raw_portal, (0, 0))
    base_portal_img = pygame.transform.scale(p_surf, (portal_w, portal_h))

# cached hue-shifted portal surfaces
hue_cache = {}

def get_hue_shifted_portal(hue_angle):
    int_hue = int(hue_angle) % 360
    if int_hue in hue_cache:
        return hue_cache[int_hue]
    if not base_portal_img:
        return None

    w, h = base_portal_img.get_size()
    res = base_portal_img.copy()
    for x in range(w):
        for y in range(h):
            r, g, b, a = res.get_at((x, y))
            if a > 0:
                c = pygame.Color(r, g, b, a)
                ch, cs, cv, ca = c.hsva
                c.hsva = ((ch + int_hue) % 360, cs, cv, ca)
                res.set_at((x, y), c)
    hue_cache[int_hue] = res
    return res

# --------------------
# get object portal scale multiplier
# --------------------
def get_object_scale(body_or_id):
    b_id = id(body_or_id) if not isinstance(body_or_id, int) else body_or_id
    anim = portal_data.get("scale_anims", {}).get(b_id)
    if not anim:
        return 1.0
    progress = anim["elapsed"] / max(0.001, anim["duration"])
    # dip down to 0.15 scale at midpoint, then elastic stretch pop back to 1.0
    if progress < 0.35:
        r = progress / 0.35
        return max(0.12, 1.0 - (0.88 * r))
    else:
        r = (progress - 0.35) / 0.65
        return 0.12 + (0.88 * math.sin(r * math.pi * 0.5))

portal_data = {
    "active": False,
    "pairs": [],
    "radius_x": 40.0,
    "radius_y": 70.0,
    "space_ref": None,
    "cooldowns": {},
    "pulse_timer": 0.0,
    "spawn_timer": 0.0,
    "particles": [],
    "scale_anims": {}
}

# --------------------
# helper: spawn a new linked pair of portals
# --------------------
def spawn_portal_pair():
    min_x, max_x = 280.0, 1640.0
    min_y, max_y = 220.0, 860.0

    pair_idx = len(portal_data["pairs"])
    # each pair gets its own distinct hue shift across the spectrum
    hue_deg = (pair_idx * 75) % 360

    # sample particle color by shifting a base bright tone
    temp_c = pygame.Color(230, 60, 60)
    th, ts, tv, ta = temp_c.hsva
    temp_c.hsva = ((th + hue_deg) % 360, ts, tv, ta)
    particle_color = (temp_c.r, temp_c.g, temp_c.b)

    # find two positions that are separated from each other and existing portals
    p1 = None
    p2 = None
    for _ in range(50):
        c1 = (random.uniform(min_x, max_x), random.uniform(min_y, max_y))
        c2 = (random.uniform(min_x, max_x), random.uniform(min_y, max_y))
        if math.hypot(c1[0] - c2[0], c1[1] - c2[1]) < 380.0:
            continue

        # ensure not too close to existing portal endpoints
        conflict = False
        for p in portal_data["pairs"]:
            for ex_pos in (p["pos_a"], p["pos_b"]):
                if math.hypot(c1[0] - ex_pos[0], c1[1] - ex_pos[1]) < 180.0 or math.hypot(c2[0] - ex_pos[0], c2[1] - ex_pos[1]) < 180.0:
                    conflict = True
                    break
            if conflict:
                break
        if not conflict:
            p1 = c1
            p2 = c2
            break

    if not p1 or not p2:
        p1 = (random.uniform(min_x, min_x + 450.0), random.uniform(min_y, max_y))
        p2 = (random.uniform(max_x - 450.0, max_x), random.uniform(min_y, max_y))

    # cache the shifted portal surface for this pair
    portal_surf = get_hue_shifted_portal(hue_deg)

    portal_data["pairs"].append({
        "pos_a": p1,
        "pos_b": p2,
        "hue": hue_deg,
        "surf": portal_surf,
        "color": particle_color
    })

# --------------------
# round initialization
# --------------------
def init_round(space, active_players):
    portal_data["active"] = True
    portal_data["space_ref"] = space
    portal_data["pairs"].clear()
    portal_data["cooldowns"].clear()
    portal_data["particles"].clear()
    portal_data["scale_anims"].clear()
    portal_data["pulse_timer"] = 0.0
    portal_data["spawn_timer"] = 9.0

    # spawn initial pair of portals
    spawn_portal_pair()

# --------------------
# spawn avoid zones
# --------------------
def get_spawn_avoid_zones():
    if not portal_data["active"]:
        return []
    zones = []
    for pair in portal_data["pairs"]:
        ax, ay = pair["pos_a"]
        bx, by = pair["pos_b"]
        zones.append({"x": ax, "y": ay, "radius_x": 100.0, "radius_y": 120.0})
        zones.append({"x": bx, "y": by, "radius_x": 100.0, "radius_y": 120.0})
    return zones

# --------------------
# mess update and physics teleportation
# --------------------
def update(dt, player_bodies, **kwargs):
    if not portal_data["active"]:
        return

    portal_data["pulse_timer"] += dt
    space = portal_data.get("space_ref")
    if not space:
        return

    # periodic portal pair spawning as the game progresses (up to 4 pairs)
    portal_data["spawn_timer"] -= dt
    if portal_data["spawn_timer"] <= 0.0:
        portal_data["spawn_timer"] = random.uniform(8.0, 12.0)
        if len(portal_data["pairs"]) < 4:
            spawn_portal_pair()
            import sound
            sound.play("ui_click")

    # update cooldown timers and scale animation timers
    expired = []
    for b_id, timer in portal_data["cooldowns"].items():
        new_timer = timer - dt
        if new_timer <= 0.0:
            expired.append(b_id)
        else:
            portal_data["cooldowns"][b_id] = new_timer
    for b_id in expired:
        del portal_data["cooldowns"][b_id]

    expired_scales = []
    for b_id, anim in portal_data["scale_anims"].items():
        anim["elapsed"] += dt
        if anim["elapsed"] >= anim["duration"]:
            expired_scales.append(b_id)
    for b_id in expired_scales:
        del portal_data["scale_anims"][b_id]

    # update portal aura particles
    alive_particles = []
    for p in portal_data["particles"]:
        p["life"] -= dt
        if p["life"] > 0:
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            alive_particles.append(p)
    portal_data["particles"] = alive_particles

    # emit occasional swirl aura particles for each portal in every active pair
    if random.random() < 0.65:
        for pair in portal_data["pairs"]:
            col = pair["color"]
            for pos in (pair["pos_a"], pair["pos_b"]):
                px, py = pos
                ang = random.uniform(0, math.pi * 2)
                portal_data["particles"].append({
                    "x": px + math.cos(ang) * random.uniform(5, 30),
                    "y": py + math.sin(ang) * random.uniform(10, 50),
                    "vx": math.cos(ang + math.pi / 2) * random.uniform(20, 60),
                    "vy": -random.uniform(30, 80),
                    "color": col,
                    "radius": random.uniform(2, 4),
                    "life": 0.45,
                    "max_life": 0.45
                })

    rad_x = portal_data["radius_x"]
    rad_y = portal_data["radius_y"]

    # check all dynamic physics bodies in the active space
    for body in space.bodies:
        if body.body_type != pymunk.Body.DYNAMIC:
            continue

        b_id = id(body)
        if b_id in portal_data["cooldowns"]:
            continue

        pos_x = body.position.x
        pos_y = body.position.y

        target_portal = None
        portal_col = None

        for pair in portal_data["pairs"]:
            pa = pair["pos_a"]
            pb = pair["pos_b"]

            # check endpoint A
            dx_a = (pos_x - pa[0]) / rad_x
            dy_a = (pos_y - pa[1]) / rad_y
            if (dx_a * dx_a + dy_a * dy_a) <= 1.0:
                target_portal = pb
                portal_col = pair["color"]
                break

            # check endpoint B
            dx_b = (pos_x - pb[0]) / rad_x
            dy_b = (pos_y - pb[1]) / rad_y
            if (dx_b * dx_b + dy_b * dy_b) <= 1.0:
                target_portal = pa
                portal_col = pair["color"]
                break

        if target_portal:
            # retain velocity direction and speed, push slightly in velocity direction
            vx, vy = body.velocity.x, body.velocity.y
            speed = math.hypot(vx, vy)
            push_offset_x = 0.0
            push_offset_y = 0.0
            if speed > 20.0:
                push_offset_x = (vx / speed) * (rad_x + 15.0)
                push_offset_y = (vy / speed) * (rad_y * 0.4)

            new_x = target_portal[0] + push_offset_x
            new_y = target_portal[1] + push_offset_y
            body.position = (new_x, new_y)

            # cooldown prevents immediate bounce back
            portal_data["cooldowns"][b_id] = 0.55

            # trigger scale down and scale up pop animation
            portal_data["scale_anims"][b_id] = {
                "elapsed": 0.0,
                "duration": 0.35
            }

            # sound and burst effect
            import sound
            sound.play("whoosh", volume=0.75)

            # spawn exit sparkle burst
            for _ in range(14):
                ang = random.uniform(0, math.pi * 2)
                spd = random.uniform(60, 240)
                portal_data["particles"].append({
                    "x": new_x,
                    "y": new_y,
                    "vx": math.cos(ang) * spd,
                    "vy": math.sin(ang) * spd,
                    "color": portal_col or (255, 255, 255),
                    "radius": random.uniform(3, 5),
                    "life": 0.40,
                    "max_life": 0.40
                })

# --------------------
# entity rendering
# --------------------
def render_entities(surf):
    if not portal_data["active"]:
        return

    pulse = 1.0 + 0.05 * math.sin(portal_data["pulse_timer"] * 6.0)
    cur_w = int(portal_w * pulse)
    cur_h = int(portal_h * pulse)

    shadow_w = int(portal_w * 0.90)
    shadow_h = 24
    shadow = pygame.Surface((shadow_w, shadow_h), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow, (0, 0, 0, 110), (0, 0, shadow_w, shadow_h))

    for pair in portal_data["pairs"]:
        p_surf = pair.get("surf") or base_portal_img
        scaled_p = pygame.transform.scale(p_surf, (cur_w, cur_h)) if (pulse != 1.0 and p_surf) else p_surf

        for pos in (pair["pos_a"], pair["pos_b"]):
            px, py = int(pos[0]), int(pos[1])
            surf.blit(shadow, (px - shadow_w // 2, py + portal_h // 2 - 12))
            if scaled_p:
                surf.blit(scaled_p, scaled_p.get_rect(center=(px, py)))

    # render particles
    for p in portal_data["particles"]:
        alpha = int(255 * (p["life"] / p["max_life"]))
        if alpha > 0:
            sz = int(p["radius"])
            p_rect = pygame.Rect(int(p["x"] - sz), int(p["y"] - sz), sz * 2, sz * 2)
            pygame.draw.rect(surf, p["color"], p_rect)
