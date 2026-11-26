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
    apply_impact_impulse,
    spawn_arena_crates,
    update_crates_physics,
    render_arena_crates
)

# --------------------
# minigame metadata
# --------------------
name = "hot potato"
description = "pass the ticking potato before it explodes!"

# --------------------
# modular assets
# --------------------
potato_res_dir = os.path.join(core.res_dir, "minigames", "potato")
potato_img = None
bg_img = None

p_path = os.path.join(potato_res_dir, "potato.png")
if os.path.exists(p_path):
    raw_potato = pygame.image.load(p_path)
    p_surf = pygame.Surface(raw_potato.get_size(), pygame.SRCALPHA)
    p_surf.blit(raw_potato, (0, 0))
    # scale crisp 32x32 potato to 56x56
    potato_img = pygame.transform.scale(p_surf, (56, 56))

bg_path = os.path.join(potato_res_dir, "background.png")
if os.path.exists(bg_path):
    raw_bg = pygame.image.load(bg_path)
    bg_img = pygame.transform.scale(raw_bg, (core.canvas_width, core.canvas_height))

bounds = screen_bounds

# --------------------
# potato round state
# --------------------
potato_data = {
    "holder_slot": None,
    "fuse_timer": 15.0,
    "fuse_max": 15.0,
    "pass_cooldown": 0.0,
    "prev_holder": None,
    "bob_timer": 0.0,
    "sparks": []
}

crates_data = []

# --------------------
# arena setup
# --------------------
def setup_arena(space):
    global crates_data
    potato_data["holder_slot"] = None
    potato_data["fuse_timer"] = random.uniform(14.0, 18.0)
    potato_data["fuse_max"] = potato_data["fuse_timer"]
    potato_data["pass_cooldown"] = 0.6
    potato_data["prev_holder"] = None
    potato_data["bob_timer"] = 0.0
    potato_data["sparks"].clear()

    # clean up previous crates from space
    for c in crates_data:
        try:
            space.remove(c["body"], c["shape"])
        except Exception:
            pass
    crates_data.clear()

    # spawn modular crates across the full window stage
    crates_data = spawn_arena_crates(space, count=8, res_dir=core.res_dir)

    return create_screen_stage(space, elasticity=0.92, friction=0.25)

# --------------------
# dynamic spawn positions across screen
# --------------------
def get_spawn_positions(num_players, avoid_zones=None):
    l = bounds["left"] + 140
    r = bounds["right"] - 140
    t = bounds["top"] + 140
    b = bounds["bottom"] - 140
    return generate_spread_positions(num_players, (l, r), (t, b), min_dist=240.0, avoid_zones=avoid_zones)

# --------------------
# player out of bounds safety check
# --------------------
def check_out_of_bounds(p_entry):
    body = p_entry["body"]
    px = body.position.x
    py = body.position.y
    l = bounds["left"]
    t = bounds["top"]
    r = bounds["right"]
    b = bounds["bottom"]

    if px < (l - 60) or px > (r + 60) or py < (t - 60) or py > (b + 60):
        return True, (960.0, 540.0)
    return False, None

# --------------------
# strategic bot steering for hot potato
# --------------------
def get_ai_target(bot_entry, alive_players):
    bx = bot_entry["body"].position.x
    by = bot_entry["body"].position.y
    slot = bot_entry["slot_idx"]
    holder = potato_data.get("holder_slot")

    # if bot holds the potato chase the nearest rival to pass it
    if slot == holder:
        targets = [p for p in alive_players if p != bot_entry and p.get("alive")]
        if not targets:
            return None
        nearest = min(targets, key=lambda p: math.hypot(p["body"].position.x - bx, p["body"].position.y - by))
        nb = nearest["body"]
        return (nb.position.x + nb.velocity.x * 0.16, nb.position.y + nb.velocity.y * 0.16)

    # if bot does not hold the potato flee from the holder
    holder_entry = next((p for p in alive_players if p["slot_idx"] == holder and p.get("alive")), None)
    if holder_entry:
        hx = holder_entry["body"].position.x
        hy = holder_entry["body"].position.y
        dx = bx - hx
        dy = by - hy
        d = math.hypot(dx, dy)
        if d > 0.001:
            return (bx + (dx / d) * 360, by + (dy / d) * 360)

    return None

# --------------------
# strategic bot dash hook
# --------------------
def should_bot_dash(bot_entry, alive_players, mess_mod=None):
    bx = bot_entry["body"].position.x
    by = bot_entry["body"].position.y
    slot = bot_entry["slot_idx"]
    holder = potato_data.get("holder_slot")
    bdir = bot_entry.get("bot_dir", (1.0, 0.0))

    if slot == holder:
        # dash to tag an opponent when lined up
        for other in alive_players:
            if other != bot_entry and other.get("alive"):
                ox = other["body"].position.x
                oy = other["body"].position.y
                dist = math.hypot(ox - bx, oy - by)
                if 70 < dist < 260:
                    dx = (ox - bx) / dist
                    dy = (oy - by) / dist
                    if (bdir[0] * dx + bdir[1] * dy) > 0.68:
                        return True
    else:
        # dash away if potato holder is dangerously close
        holder_entry = next((p for p in alive_players if p["slot_idx"] == holder and p.get("alive")), None)
        if holder_entry:
            hx = holder_entry["body"].position.x
            hy = holder_entry["body"].position.y
            dist = math.hypot(bx - hx, by - hy)
            if dist < 230:
                dx = (bx - hx) / dist
                dy = (by - hy) / dist
                if (bdir[0] * dx + bdir[1] * dy) > 0.40:
                    return True

    return False

# --------------------
# dynamic ai hazard points
# --------------------
def get_ai_hazards():
    # potato holder is treated as an active danger point for other players
    holder_slot = potato_data.get("holder_slot")
    if holder_slot is None:
        return []

    holder_entry = potato_data.get("current_holder_entry")
    if holder_entry and holder_entry.get("alive"):
        hb = holder_entry["body"]
        return [
            {
                "type": "point",
                "pos": (hb.position.x, hb.position.y),
                "radius": 340,
                "weight": 2.8,
                "danger_level": 1.4
            }
        ]
    return []

# --------------------
# minigame update
# --------------------
def update(dt, player_bodies, player_kill=None, award_point=None, food_particles=None, **kwargs):
    # update crates physics
    update_crates_physics(crates_data, dt)

    alive = [p for p in player_bodies if p.get("alive")]
    if len(alive) <= 1:
        return

    # assign initial holder if none set or holder died
    current_holder = next((p for p in alive if p["slot_idx"] == potato_data["holder_slot"]), None)
    if not current_holder:
        chosen = random.choice(alive)
        potato_data["holder_slot"] = chosen["slot_idx"]
        potato_data["current_holder_entry"] = chosen
        potato_data["fuse_timer"] = random.uniform(7.5, 9.5)
        potato_data["fuse_max"] = potato_data["fuse_timer"]
        potato_data["pass_cooldown"] = 0.5
        current_holder = chosen
    else:
        potato_data["current_holder_entry"] = current_holder

    if potato_data["pass_cooldown"] > 0:
        potato_data["pass_cooldown"] = max(0.0, potato_data["pass_cooldown"] - dt)

    potato_data["bob_timer"] += dt * 8.0
    potato_data["fuse_timer"] -= dt

    # sizzle sound while fuse is burning
    import sound
    sound.start_sizzle(volume=0.55)

    hb = current_holder["body"]
    hx, hy = hb.position.x, hb.position.y

    # update and spawn burning spark particles above potato
    sparks = potato_data["sparks"]
    for sp in sparks:
        sp["x"] += sp["vx"] * dt
        sp["y"] += sp["vy"] * dt
        sp["life"] -= dt
    potato_data["sparks"] = [sp for sp in sparks if sp["life"] > 0]

    if random.random() < 0.65:
        sp_colors = [(255, 70, 20), (255, 170, 30), (255, 230, 60), (90, 85, 95)]
        sparks.append({
            "x": hx + random.uniform(-14, 14),
            "y": hy - current_holder["radius"] - 48 + random.uniform(-6, 6),
            "vx": random.uniform(-35, 35) + hb.velocity.x * 0.15,
            "vy": random.uniform(-110, -40),
            "color": random.choice(sp_colors),
            "radius": random.uniform(2.5, 6.0),
            "life": random.uniform(0.25, 0.45)
        })

    # potato passing collision detection
    if potato_data["pass_cooldown"] <= 0:
        hradius = current_holder["radius"]
        for other in alive:
            if other["slot_idx"] == current_holder["slot_idx"]:
                continue
            ob = other["body"]
            dist = math.hypot(ob.position.x - hx, ob.position.y - hy)
            touch_dist = hradius + other["radius"] + 10

            if dist < touch_dist:
                # pass potato to new holder
                potato_data["prev_holder"] = current_holder["slot_idx"]
                potato_data["holder_slot"] = other["slot_idx"]
                potato_data["current_holder_entry"] = other
                potato_data["pass_cooldown"] = 0.70

                import sound
                sound.play("smack", volume=1.0)

                apply_impact_impulse(other["body"], (hx, hy), base_impulse=220.0, speed_mult=1.2)
                apply_impact_impulse(current_holder["body"], (ob.position.x, ob.position.y), base_impulse=160.0, speed_mult=1.0)

                # tag particles burst
                if food_particles is not None:
                    tag_colors = [(255, 120, 30), (255, 220, 50), (240, 50, 40), other["color"]]
                    spawn_square_particles(food_particles, (ob.position.x, ob.position.y), tag_colors, count=18, speed_range=(90, 320), life=0.45)
                break

    # detonation when fuse expires
    if potato_data["fuse_timer"] <= 0:
        victim = current_holder
        vx, vy = victim["body"].position.x, victim["body"].position.y

        import sound
        sound.play("explosion", volume=1.0)

        if food_particles is not None:
            boom_colors = [(255, 50, 20), (255, 140, 30), (255, 230, 60), (130, 70, 30), (45, 45, 45)]
            spawn_square_particles(food_particles, (vx, vy), boom_colors, count=64, speed_range=(140, 720), life=0.90)

        if callable(player_kill):
            player_kill(victim, how="by the hot potato")

        # choose next potato holder among survivors
        survivors = [p for p in player_bodies if p.get("alive") and p["slot_idx"] != victim["slot_idx"]]
        if len(survivors) > 1:
            next_p = random.choice(survivors)
            potato_data["holder_slot"] = next_p["slot_idx"]
            potato_data["current_holder_entry"] = next_p
            potato_data["fuse_timer"] = random.uniform(14.0, 18.0)
            potato_data["fuse_max"] = potato_data["fuse_timer"]
            potato_data["pass_cooldown"] = 0.90
        else:
            potato_data["holder_slot"] = survivors[0]["slot_idx"] if survivors else None

# --------------------
# win condition
# --------------------
def check_winner(minigame_scores, player_bodies):
    alive = [p for p in player_bodies if p.get("alive")]
    if len(alive) <= 1:
        import sound
        sound.stop_sizzle()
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
        surf.fill((22, 26, 34))

    # subtle hot warning perimeter line when fuse is low
    fuse = potato_data.get("fuse_timer", 8.0)
    if fuse < 2.5:
        hot_glow = (210, 80, 40)
        pygame.draw.rect(surf, hot_glow, (0, 0, core.canvas_width, core.canvas_height), width=6)

# --------------------
# foreground entities and potato rendering
# --------------------
def render_foreground(surf):
    # render non-rotating pushable wooden crates
    render_arena_crates(surf, crates_data)

    holder = potato_data.get("current_holder_entry")
    if not holder or not holder.get("alive"):
        return

    hb = holder["body"]
    hx = int(hb.position.x)
    hy = int(hb.position.y)
    bob = math.sin(potato_data["bob_timer"]) * 6.0
    pot_y = hy - holder["radius"] - 42 + bob

    # render burning sparks as square particles
    for sp in potato_data.get("sparks", []):
        sz = max(2, int(sp["radius"] * 2))
        rect = pygame.Rect(int(sp["x"] - sz // 2), int(sp["y"] - sz // 2), sz, sz)
        pygame.draw.rect(surf, sp["color"], rect)

    # render potato sprite
    time_left = max(0.0, potato_data.get("fuse_timer", 0.0))
    flash = (time_left < 2.2 and int(time_left * 9) % 2 == 0)

    if potato_img:
        rot_ang = math.sin(potato_data["bob_timer"] * 1.5) * 12.0
        rot_pot = pygame.transform.rotate(potato_img, rot_ang)
        if flash:
            # flash red warning tint
            tint_surf = rot_pot.copy()
            tint_surf.fill((255, 60, 60, 140), special_flags=pygame.BLEND_RGBA_MULT)
            surf.blit(tint_surf, tint_surf.get_rect(center=(hx, int(pot_y))))
        else:
            surf.blit(rot_pot, rot_pot.get_rect(center=(hx, int(pot_y))))
    else:
        pygame.draw.circle(surf, (165, 105, 50), (hx, int(pot_y)), 24)

    # fuse timer countdown badge
    timer_col = (255, 60, 60) if (time_left < 2.2 or flash) else (255, 230, 70)
    txt_str = f"{time_left:.1f}s"
    txt_surf = core.font_small.render(txt_str, True, timer_col)
    txt_rect = txt_surf.get_rect(center=(hx, int(pot_y) - 34))

    bg_rect = txt_rect.inflate(16, 8)
    pygame.draw.rect(surf, (14, 16, 22, 225), bg_rect)
    pygame.draw.rect(surf, timer_col, bg_rect, width=2)
    surf.blit(txt_surf, txt_rect)
