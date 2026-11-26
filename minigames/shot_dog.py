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
name = "shot dog"
description = "line up your aim to auto-shoot lethal bouncing hot dogs!"

# --------------------
# modular asset loading
# --------------------
res_dir = os.path.join(core.res_dir, "minigames", "shot_dog")
bg_img = None
gun_img = None
hotdog_img = None

bg_path = os.path.join(res_dir, "background.png")
if os.path.exists(bg_path):
    raw_bg = pygame.image.load(bg_path)
    bg_img = pygame.transform.scale(raw_bg, (core.canvas_width, core.canvas_height))

gun_path = os.path.join(res_dir, "gun.png")
if os.path.exists(gun_path):
    raw_gun = pygame.image.load(gun_path)
    # scale up gun to prominent 114x42
    gw, gh = 114, 42
    gun_surf = pygame.Surface(raw_gun.get_size(), pygame.SRCALPHA)
    gun_surf.blit(raw_gun, (0, 0))
    gun_img = pygame.transform.scale(gun_surf, (gw, gh))

hotdog_path = os.path.join(res_dir, "hot_dog.png")
if os.path.exists(hotdog_path):
    raw_hd = pygame.image.load(hotdog_path)
    hdw, hdh = 52, 30
    hd_surf = pygame.Surface(raw_hd.get_size(), pygame.SRCALPHA)
    hd_surf.blit(raw_hd, (0, 0))
    hotdog_img = pygame.transform.scale(hd_surf, (hdw, hdh))

# --------------------
# shot dog state
# --------------------
shot_dog_data = {
    "round_time": 0.0,
    "projectiles": [],
    "crates": [],
    "player_aim": {},
    "shoot_cooldown": {},
    "player_ref": []
}

bounds = screen_bounds
warmup_duration = 3.0

# --------------------
# arena setup
# --------------------
def setup_arena(space):
    shot_dog_data["round_time"] = 0.0
    shot_dog_data["projectiles"].clear()
    shot_dog_data["player_aim"].clear()
    shot_dog_data["shoot_cooldown"].clear()
    shot_dog_data["player_ref"].clear()

    # clean up old crates from space
    for c in shot_dog_data["crates"]:
        try:
            space.remove(c["body"], c["shape"])
        except Exception:
            pass
    shot_dog_data["crates"].clear()

    # 14 crates for good maze cover
    shot_dog_data["crates"] = spawn_arena_crates(space, count=14, res_dir=core.res_dir)

    return create_screen_stage(space, elasticity=0.92, friction=0.25)

# --------------------
# dynamic spawn positions across arena
# --------------------
def get_spawn_positions(num_players, avoid_zones=None):
    return generate_spread_positions(num_players, (180, core.canvas_width - 180), (160, core.canvas_height - 160), min_dist=250.0, avoid_zones=avoid_zones)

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
# bot ai steering for shot dog
# --------------------
def get_ai_hazards():
    hazards = []
    for proj in shot_dog_data.get("projectiles", []):
        hazards.append({
            "type": "point",
            "pos": (proj["x"], proj["y"]),
            "radius": proj["radius"] + 120.0,
            "weight": 4.5,
            "danger_level": 1.6
        })
    return hazards

def get_ai_target(bot_entry, alive_players):
    bx = bot_entry["body"].position.x
    by = bot_entry["body"].position.y

    # dodge nearby flying hotdogs
    for proj in shot_dog_data.get("projectiles", []):
        dist = math.hypot(bx - proj["x"], by - proj["y"])
        if dist < 240:
            dx = bx - proj["x"]
            dy = by - proj["y"]
            d = max(1.0, math.hypot(dx, dy))
            return (bx + (dx / d) * 300, by + (dy / d) * 300)

    # hunt enemies to get in line with them
    rivals = [p for p in alive_players if p != bot_entry and p.get("alive")]
    if rivals:
        nearest = min(rivals, key=lambda p: math.hypot(p["body"].position.x - bx, p["body"].position.y - by))
        return (nearest["body"].position.x, nearest["body"].position.y)

    return None

def should_bot_dash(bot_entry, alive_players, mess_mod=None):
    bx = bot_entry["body"].position.x
    by = bot_entry["body"].position.y
    for proj in shot_dog_data.get("projectiles", []):
        dist = math.hypot(bx - proj["x"], by - proj["y"])
        if dist < 160:
            return True
    return False

# --------------------
# minigame update
# --------------------
def update(dt, player_bodies, player_kill=None, award_point=None, food_particles=None, **kwargs):
    shot_dog_data["round_time"] += dt
    shot_dog_data["player_ref"] = player_bodies
    elapsed = shot_dog_data["round_time"]

    # update crates physics
    update_crates_physics(shot_dog_data["crates"], dt)

    alive_players = [p for p in player_bodies if p.get("alive")]
    if len(alive_players) <= 1:
        return

    import sound

    # track gun aiming direction based on controls input or velocity
    keys = pygame.key.get_pressed()
    for p in alive_players:
        slot = p["slot_idx"]
        body = p["body"]
        p_info = p.get("player_info", {})
        dev_type = p_info.get("type", "keyboard")

        # check direct input direction first for instant responsiveness
        input_x = 0.0
        input_y = 0.0
        if dev_type == "keyboard":
            if keys[pygame.K_w] or keys[pygame.K_UP]:
                input_y -= 1.0
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:
                input_y += 1.0
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                input_x -= 1.0
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                input_x += 1.0
        elif dev_type == "controller":
            dev_id = p_info.get("id")
            if dev_id is not None and pygame.joystick.get_init():
                for j_idx in range(pygame.joystick.get_count()):
                    try:
                        joy = pygame.joystick.Joystick(j_idx)
                        if joy.get_instance_id() == dev_id:
                            ax = joy.get_axis(0)
                            ay = joy.get_axis(1)
                            if abs(ax) > 0.18 or abs(ay) > 0.18:
                                input_x = ax
                                input_y = ay
                            break
                    except Exception:
                        pass
        elif dev_type == "bot":
            b_dir = p.get("bot_dir")
            if b_dir:
                input_x, input_y = b_dir

        vx = body.velocity.x
        vy = body.velocity.y
        spd = math.hypot(vx, vy)

        current_aim = shot_dog_data["player_aim"].get(slot, body.angle)
        target_aim = None

        if math.hypot(input_x, input_y) > 0.2:
            target_aim = math.atan2(input_y, input_x)
        elif spd > 15.0:
            target_aim = math.atan2(vy, vx)

        if target_aim is not None:
            diff = (target_aim - current_aim + math.pi) % (2 * math.pi) - math.pi
            # snappy responsive angular tracking
            current_aim += diff * min(1.0, dt * 36.0)
            shot_dog_data["player_aim"][slot] = current_aim

        cd = shot_dog_data["shoot_cooldown"].get(slot, 0.0)
        if cd > 0:
            shot_dog_data["shoot_cooldown"][slot] = max(0.0, cd - dt)

    # only shoot after the warmup delay
    can_shoot = elapsed >= warmup_duration

    if can_shoot:
        for p in alive_players:
            slot = p["slot_idx"]
            if shot_dog_data["shoot_cooldown"].get(slot, 0.0) > 0:
                continue

            p_pos = (p["body"].position.x, p["body"].position.y)
            aim_ang = shot_dog_data["player_aim"].get(slot, 0.0)
            aim_dir_x = math.cos(aim_ang)
            aim_dir_y = math.sin(aim_ang)

            should_fire = False
            for target in alive_players:
                if target["slot_idx"] == slot:
                    continue

                t_pos = (target["body"].position.x, target["body"].position.y)
                dx = t_pos[0] - p_pos[0]
                dy = t_pos[1] - p_pos[1]
                dist = math.hypot(dx, dy)
                if dist < 40 or dist > 1400:
                    continue

                norm_dx = dx / dist
                norm_dy = dy / dist

                dot = aim_dir_x * norm_dx + aim_dir_y * norm_dy
                # slightly wider alignment tolerance so guns fire without needing pixel-perfect angle
                if dot > 0.93:
                    blocked = False
                    for c in shot_dog_data["crates"]:
                        cb = c["body"]
                        cx = cb.position.x
                        cy = cb.position.y
                        crate_dx = cx - p_pos[0]
                        crate_dy = cy - p_pos[1]
                        proj_len = crate_dx * norm_dx + crate_dy * norm_dy
                        if 0 < proj_len < dist:
                            perp_dist = abs(crate_dx * norm_dy - crate_dy * norm_dx)
                            if perp_dist < (c["size"] // 2 + 10):
                                blocked = True
                                break

                    if not blocked:
                        should_fire = True
                        break

            if should_fire:
                # snappier shot cooldown and faster projectile launch
                shot_dog_data["shoot_cooldown"][slot] = 0.45
                sound.play("smack", volume=0.85)

                # fast projectile speed
                muzzle_dist = p["radius"] + 36
                spawn_x = p_pos[0] + aim_dir_x * muzzle_dist
                spawn_y = p_pos[1] + aim_dir_y * muzzle_dist
                speed = 640.0

                shot_dog_data["projectiles"].append({
                    "owner_slot": slot,
                    "x": spawn_x,
                    "y": spawn_y,
                    "vx": aim_dir_x * speed,
                    "vy": aim_dir_y * speed,
                    "radius": 18.0,
                    "bounces": 0,
                    "max_bounces": 1,
                    "alive": True,
                    "life": 4.5
                })

                if food_particles is not None:
                    muzzle_colors = [(255, 235, 70), (255, 140, 30), p["color"]]
                    spawn_square_particles(food_particles, (spawn_x, spawn_y), muzzle_colors, count=8, speed_range=(80, 220), life=0.25)

    # update flying hot dog projectiles
    cw = core.canvas_width
    ch = core.canvas_height
    alive_projectiles = []

    for proj in shot_dog_data["projectiles"]:
        if not proj["alive"]:
            continue

        proj["life"] -= dt
        if proj["life"] <= 0:
            continue

        proj["x"] += proj["vx"] * dt
        proj["y"] += proj["vy"] * dt
        px = proj["x"]
        py = proj["y"]
        pr = proj["radius"]

        # 1. kill players touching projectile (self cannot be killed by own dog)
        exploded = False
        for p in alive_players:
            if p["slot_idx"] == proj.get("owner_slot"):
                continue

            pb = p["body"]
            p_dist = math.hypot(pb.position.x - px, pb.position.y - py)
            if p_dist < (pr + p["radius"]):
                sound.play("explosion", volume=0.90)
                if food_particles is not None:
                    boom_colors = [(255, 60, 40), (255, 220, 50), (200, 110, 40), p["color"]]
                    spawn_square_particles(food_particles, (px, py), boom_colors, count=48, speed_range=(140, 680), life=0.80)
                if callable(player_kill):
                    shooter_slot = proj.get("owner_slot")
                    shooter = next((pl for pl in player_bodies if pl.get("slot_idx") == shooter_slot), None)
                    shooter_tag = shooter.get("tag", f"P{shooter_slot + 1}") if shooter else (f"P{shooter_slot + 1}" if shooter_slot is not None else None)
                    kill_how = f"by {shooter_tag}'s hot dog" if shooter_tag else "by a hot dog"
                    player_kill(p, how=kill_how)
                else:
                    p["alive"] = False
                exploded = True
                break

        if exploded:
            continue

        # 2. check collision with crates
        for c in shot_dog_data["crates"]:
            cb = c["body"]
            cx = cb.position.x
            cy = cb.position.y
            half = c["size"] // 2
            if (cx - half - pr) <= px <= (cx + half + pr) and (cy - half - pr) <= py <= (cy + half + pr):
                if proj["bounces"] >= proj["max_bounces"]:
                    sound.play("explosion", volume=0.75)
                    cb.apply_impulse_at_world_point((proj["vx"] * 0.45, proj["vy"] * 0.45), (px, py))
                    if food_particles is not None:
                        burst_colors = [(255, 140, 30), (255, 230, 60), (160, 100, 45)]
                        spawn_square_particles(food_particles, (px, py), burst_colors, count=28, speed_range=(100, 450), life=0.55)
                    exploded = True
                    break
                else:
                    proj["bounces"] += 1
                    sound.play("clang", volume=0.70)
                    dx = px - cx
                    dy = py - cy
                    if abs(dx) > abs(dy):
                        proj["vx"] = -proj["vx"]
                        proj["x"] = cx + (half + pr + 2) * (1 if dx > 0 else -1)
                    else:
                        proj["vy"] = -proj["vy"]
                        proj["y"] = cy + (half + pr + 2) * (1 if dy > 0 else -1)
                    cb.apply_impulse_at_world_point((proj["vx"] * 0.20, proj["vy"] * 0.20), (px, py))
                    break

        if exploded:
            continue

        # 3. check collision with outer arena walls
        hit_wall = False
        if px - pr <= 0:
            hit_wall = True
            norm_x, norm_y = 1, 0
            px = pr + 1
        elif px + pr >= cw:
            hit_wall = True
            norm_x, norm_y = -1, 0
            px = cw - pr - 1
        elif py - pr <= 0:
            hit_wall = True
            norm_x, norm_y = 0, 1
            py = pr + 1
        elif py + pr >= ch:
            hit_wall = True
            norm_x, norm_y = 0, -1
            py = ch - pr - 1

        if hit_wall:
            if proj["bounces"] >= proj["max_bounces"]:
                sound.play("explosion", volume=0.85)
                if food_particles is not None:
                    boom_colors = [(255, 50, 30), (255, 200, 50), (180, 90, 40)]
                    spawn_square_particles(food_particles, (px, py), boom_colors, count=36, speed_range=(120, 520), life=0.65)
                continue
            else:
                proj["bounces"] += 1
                sound.play("clang", volume=0.80)
                if norm_x != 0:
                    proj["vx"] = -proj["vx"]
                if norm_y != 0:
                    proj["vy"] = -proj["vy"]
                proj["x"] = px
                proj["y"] = py

        alive_projectiles.append(proj)

    shot_dog_data["projectiles"] = alive_projectiles

# --------------------
# win condition
# --------------------
def check_winner(minigame_scores, player_bodies):
    alive = [p for p in player_bodies if p.get("alive")]
    if len(alive) == 1:
        return alive[0]["slot_idx"]
    return None

# --------------------
# background rendering
# --------------------
def render_background(surf):
    if bg_img:
        surf.blit(bg_img, (0, 0))
    else:
        surf.fill((20, 22, 28))

# --------------------
# foreground entities, crates, guns and flying hot dogs
# --------------------
def render_foreground(surf):
    # render crates
    render_arena_crates(surf, shot_dog_data["crates"])

    # render flying hot dog projectiles
    for proj in shot_dog_data.get("projectiles", []):
        px = int(proj["x"])
        py = int(proj["y"])
        ang_rad = math.atan2(proj["vy"], proj["vx"])
        deg = -math.degrees(ang_rad)

        if hotdog_img:
            rot_hd = pygame.transform.rotate(hotdog_img, deg)
            surf.blit(rot_hd, rot_hd.get_rect(center=(px, py)))
        else:
            pygame.draw.circle(surf, (220, 120, 50), (px, py), int(proj["radius"]))

        # mustard trail square particles behind projectile
        trail_x = px - math.cos(ang_rad) * 16
        trail_y = py - math.sin(ang_rad) * 16
        pygame.draw.rect(surf, (255, 230, 80), (int(trail_x - 3), int(trail_y - 3), 6, 6))

    # render players' aiming guns
    players = shot_dog_data.get("player_ref", [])
    if not players:
        import game
        players = getattr(game, "player_bodies", [])

    for p in players:
        if not p.get("alive"):
            continue

        slot = p["slot_idx"]
        body = p["body"]
        bx = int(body.position.x)
        by = int(body.position.y)
        rad = p["radius"]

        aim_ang = shot_dog_data["player_aim"].get(slot, 0.0)
        aim_deg = -math.degrees(aim_ang)

        # full raycast showing trajectory where player would shoot
        aim_cos = math.cos(aim_ang)
        aim_sin = math.sin(aim_ang)
        line_start_x = bx + aim_cos * (rad + 14)
        line_start_y = by + aim_sin * (rad + 14)

        # find distance to outer arena wall along aim ray
        hit_dist = 2200.0
        cw = float(core.canvas_width)
        ch = float(core.canvas_height)

        if aim_cos > 0.0001:
            hit_dist = min(hit_dist, (cw - line_start_x) / aim_cos)
        elif aim_cos < -0.0001:
            hit_dist = min(hit_dist, -line_start_x / aim_cos)

        if aim_sin > 0.0001:
            hit_dist = min(hit_dist, (ch - line_start_y) / aim_sin)
        elif aim_sin < -0.0001:
            hit_dist = min(hit_dist, -line_start_y / aim_sin)

        # raycast against all crates in arena
        for c in shot_dog_data["crates"]:
            cb = c["body"]
            cx = cb.position.x
            cy = cb.position.y
            cr_r = c["size"] * 0.60

            to_cx = cx - line_start_x
            to_cy = cy - line_start_y
            t_proj = to_cx * aim_cos + to_cy * aim_sin
            if 0 < t_proj < hit_dist:
                perp_sq = (to_cx * to_cx + to_cy * to_cy) - (t_proj * t_proj)
                if perp_sq <= (cr_r * cr_r):
                    perp_d = math.sqrt(max(0.0, perp_sq))
                    d_entry = max(0.0, t_proj - math.sqrt(max(0.0, cr_r * cr_r - perp_d * perp_d)))
                    if d_entry < hit_dist:
                        hit_dist = d_entry

        line_end_x = int(line_start_x + aim_cos * hit_dist)
        line_end_y = int(line_start_y + aim_sin * hit_dist)

        p_color = p.get("color", (255, 230, 80))
        # raycast line in player accent with highlighted endpoint
        pygame.draw.line(surf, (p_color[0] // 2, p_color[1] // 2, p_color[2] // 2), (int(line_start_x), int(line_start_y)), (line_end_x, line_end_y), 2)
        pygame.draw.line(surf, p_color, (int(line_start_x), int(line_start_y)), (int(line_start_x + aim_cos * min(hit_dist, 70.0)), int(line_start_y + aim_sin * min(hit_dist, 70.0))), 1)
        # small impact reticle dot on raycast hit
        pygame.draw.rect(surf, p_color, (line_end_x - 3, line_end_y - 3, 6, 6))

        gun_offset = rad + 24
        gx = bx + int(aim_cos * gun_offset)
        gy = by + int(aim_sin * gun_offset)

        if gun_img:
            base_g = gun_img
            if abs(aim_deg) > 90:
                base_g = pygame.transform.flip(gun_img, False, True)
            rot_gun = pygame.transform.rotate(base_g, aim_deg)
            surf.blit(rot_gun, rot_gun.get_rect(center=(gx, gy)))
        else:
            pygame.draw.line(surf, (50, 50, 50), (bx, by), (gx, gy), 6)
