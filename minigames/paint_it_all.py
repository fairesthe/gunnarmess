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
    render_timer_bar
)

# --------------------
# minigame metadata
# --------------------
name = "paint it all"
description = "splatter the arena with your color accents and smash paint jars"

# --------------------
# modular asset loading
# --------------------
res_dir = os.path.join(core.res_dir, "minigames", "paint_it_all")
bg_img = None
paint_jar_img = None

bg_path = os.path.join(res_dir, "background.png")
if os.path.exists(bg_path):
    raw_bg = pygame.image.load(bg_path)
    bg_img = pygame.transform.scale(raw_bg, (core.canvas_width, core.canvas_height))

jar_path = os.path.join(res_dir, "paint_jar.png")
if os.path.exists(jar_path):
    raw_jar = pygame.image.load(jar_path)
    # make paint jar sprite noticeably bigger
    paint_jar_img = pygame.transform.scale(raw_jar, (82, 82))

# --------------------
# paint it all minigame state
# --------------------
bounds = screen_bounds
round_duration = 35.0
grid_w = 96
grid_h = 54
cell_size = 20.0

paint_data = {
    "round_time": 0.0,
    "jar_timer": 4.0,
    "crates": [],
    "jars": [],
    "grid": [-1] * (grid_w * grid_h),
    "percentages": {},
    "particles": [],
    "paint_surface": None,
    "players_meta": {}
}

# --------------------
# arena setup
# --------------------
def setup_arena(space):
    paint_data["round_time"] = 0.0
    paint_data["jar_timer"] = 3.5
    paint_data["jars"].clear()
    paint_data["particles"].clear()
    paint_data["grid"] = [-1] * (grid_w * grid_h)
    paint_data["percentages"].clear()
    paint_data["players_meta"].clear()

    # pre-populate players metadata and 0.0% scores so scoreboard renders immediately during intro
    active_players = core.get_players()
    from game.players import player_colors
    bot_counter = 0
    for i, p in enumerate(active_players):
        dev_type = p.get("type", "keyboard")
        if dev_type == "bot":
            bot_counter += 1
            tag_str = f"BOT {bot_counter}"
        else:
            tag_str = f"P{i + 1}"
        col = player_colors[i % len(player_colors)]
        paint_data["players_meta"][i] = {
            "tag": tag_str,
            "color": col,
            "char_idx": p.get("char_idx", i)
        }
        paint_data["percentages"][i] = 0.0

    # create persistent colorkey surface for paint splatters without alpha blending overhead
    paint_data["paint_surface"] = pygame.Surface((core.canvas_width, core.canvas_height))
    paint_data["paint_surface"].set_colorkey((0, 0, 0))
    paint_data["paint_surface"].fill((0, 0, 0))

    # clean up previous crates
    for c in paint_data["crates"]:
        try:
            space.remove(c["body"], c["shape"])
        except Exception:
            pass
    paint_data["crates"].clear()

    # spawn modular crates across the full window stage
    paint_data["crates"] = spawn_arena_crates(space, count=8, res_dir=core.res_dir)

    # spawn initial paint jars
    spawn_paint_jar()
    spawn_paint_jar()

    return create_screen_stage(space, elasticity=0.92, friction=0.25)

# --------------------
# dynamic spawn positions across arena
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
# helper to spawn a floating paint jar
# --------------------
def spawn_paint_jar():
    if len(paint_data["jars"]) >= 3:
        return
    jx = random.uniform(bounds["left"] + 200, bounds["right"] - 200)
    jy = random.uniform(bounds["top"] + 160, bounds["bottom"] - 160)
    paint_data["jars"].append({
        "x": jx,
        "y": jy,
        "bob_offset": random.uniform(0, math.pi * 2),
        "radius": 36.0
    })

# --------------------
# helper to stamp paint onto grid and surface
# --------------------
def stamp_paint(center_x, center_y, radius, slot_idx, color):
    surf = paint_data["paint_surface"]
    if surf is None:
        return

    # solid splatter drops without per pixel alpha
    pygame.draw.circle(surf, color, (int(center_x), int(center_y)), int(radius))

    # add smaller surrounding specks
    speck_count = int(max(3, radius * 0.15))
    for _ in range(speck_count):
        ang = random.uniform(0, math.pi * 2)
        dist = random.uniform(radius * 0.6, radius * 1.25)
        sx = int(center_x + math.cos(ang) * dist)
        sy = int(center_y + math.sin(ang) * dist)
        sr = random.randint(3, max(4, int(radius * 0.22)))
        pygame.draw.circle(surf, color, (sx, sy), sr)

    # update grid cells
    r_sq = radius * radius
    min_gx = max(0, int((center_x - radius) / cell_size))
    max_gx = min(grid_w - 1, int((center_x + radius) / cell_size))
    min_gy = max(0, int((center_y - radius) / cell_size))
    max_gy = min(grid_h - 1, int((center_y + radius) / cell_size))

    grid = paint_data["grid"]
    for gy in range(min_gy, max_gy + 1):
        cy = (gy + 0.5) * cell_size
        row_offset = gy * grid_w
        for gx in range(min_gx, max_gx + 1):
            cx = (gx + 0.5) * cell_size
            dx = cx - center_x
            dy = cy - center_y
            if (dx * dx + dy * dy) <= r_sq:
                grid[row_offset + gx] = slot_idx

# --------------------
# bot ai steering
# --------------------
def get_ai_target(bot_entry, alive_players):
    bx = bot_entry["body"].position.x
    by = bot_entry["body"].position.y
    slot = bot_entry["slot_idx"]

    # chase paint jars
    jars = paint_data.get("jars", [])
    if jars:
        nearest_jar = min(jars, key=lambda j: math.hypot(j["x"] - bx, j["y"] - by))
        return (nearest_jar["x"], nearest_jar["y"])

    # seek unpainted or rival cells
    grid = paint_data.get("grid", [])
    if grid:
        best_candidate = None
        best_dist = 999999.0
        for _ in range(12):
            rx = random.randint(4, grid_w - 5)
            ry = random.randint(4, grid_h - 5)
            cell_owner = grid[ry * grid_w + rx]
            if cell_owner != slot:
                tx = (rx + 0.5) * cell_size
                ty = (ry + 0.5) * cell_size
                d = math.hypot(tx - bx, ty - by)
                if d < best_dist:
                    best_dist = d
                    best_candidate = (tx, ty)
        if best_candidate:
            return best_candidate

    return (960.0, 540.0)

# --------------------
# per frame update
# --------------------
def update(dt, player_bodies, player_kill=None, award_point=None, food_particles=None, current_mess=None, **kwargs):
    paint_data["round_time"] += dt
    elapsed = paint_data["round_time"]

    # update crates
    update_crates_physics(paint_data["crates"], dt)

    # update floating jars timer
    paint_data["jar_timer"] -= dt
    if paint_data["jar_timer"] <= 0:
        paint_data["jar_timer"] = random.uniform(3.5, 6.0)
        spawn_paint_jar()

    # update particles
    alive_particles = []
    for p in paint_data["particles"]:
        p["life"] -= dt
        if p["life"] > 0:
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            alive_particles.append(p)
    paint_data["particles"] = alive_particles

    alive_players = [p for p in player_bodies if p.get("alive")]

    # determine if big mode mess is active
    is_big_mode = False
    if current_mess is not None:
        if getattr(current_mess, "player_scale", 1.0) > 1.5 or "big" in getattr(current_mess, "name", "").lower():
            is_big_mode = True

    # players paint continuously beneath their feet
    import sound
    for p in alive_players:
        body = p["body"]
        slot = p["slot_idx"]
        speed = body.velocity.length
        p_color = p.get("color", core.get_character_color(p.get("char_idx", 0)))

        # running painting footprint size: smaller unless in big mode
        if speed > 25.0:
            if is_big_mode:
                foot_rad = 44.0 if speed < 350.0 else 58.0
            else:
                foot_rad = 16.0 if speed < 350.0 else 24.0
            stamp_paint(body.position.x, body.position.y, foot_rad, slot, p_color)

        # check jar collision
        px = body.position.x
        py = body.position.y
        remaining_jars = []
        for jar in paint_data["jars"]:
            dist = math.hypot(px - jar["x"], py - jar["y"])
            if dist < (jar["radius"] + p.get("radius", 28.0)):
                # jar smash explosion
                sound.play("explosion", volume=0.85)
                # massive burst of paint in this player's color
                stamp_paint(jar["x"], jar["y"], 210.0, slot, p_color)
                # spark particles
                for _ in range(24):
                    ang = random.uniform(0, math.pi * 2)
                    spd = random.uniform(120, 500)
                    paint_data["particles"].append({
                        "x": jar["x"],
                        "y": jar["y"],
                        "vx": math.cos(ang) * spd,
                        "vy": math.sin(ang) * spd,
                        "color": p_color,
                        "life": random.uniform(0.4, 0.7),
                        "max_life": 0.7,
                        "size": random.uniform(5, 11)
                    })
                if food_particles is not None:
                    spawn_square_particles(food_particles, (jar["x"], jar["y"]), [p_color, (255, 255, 255)], count=32)
            else:
                remaining_jars.append(jar)
        paint_data["jars"] = remaining_jars

    # compute paint percentages
    grid = paint_data["grid"]
    total_cells = float(len(grid))
    counts = {}
    for slot_owner in grid:
        if slot_owner >= 0:
            counts[slot_owner] = counts.get(slot_owner, 0) + 1

    percentages = {}
    for p in player_bodies:
        slot = p["slot_idx"]
        percentages[slot] = (counts.get(slot, 0) / total_cells) * 100.0
        # cache player metadata for accurate hud rendering
        paint_data["players_meta"][slot] = {
            "tag": p.get("tag", f"P{slot + 1}"),
            "color": p.get("color", (75, 160, 255)),
            "char_idx": p.get("char_idx", slot)
        }
    paint_data["percentages"] = percentages

# --------------------
# win condition
# --------------------
def check_winner(minigame_scores, player_bodies):
    percentages = paint_data.get("percentages", {})

    # instant win if any player reaches 50 percent or more
    for slot, pct in percentages.items():
        if pct >= 50.0:
            return slot

    # timer expiration win
    if paint_data["round_time"] >= round_duration:
        if percentages:
            highest_slot = max(percentages.keys(), key=lambda s: percentages[s])
            return highest_slot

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
        surf.fill((22, 24, 30))
        for x in range(0, core.canvas_width, 120):
            pygame.draw.line(surf, (30, 34, 44), (x, 0), (x, core.canvas_height), 1)
        for y in range(0, core.canvas_height, 120):
            pygame.draw.line(surf, (30, 34, 44), (0, y), (core.canvas_width, y), 1)

    # blit active paint layer
    if paint_data["paint_surface"] is not None:
        surf.blit(paint_data["paint_surface"], (0, 0))

    # render crates
    render_arena_crates(surf, paint_data["crates"])

# --------------------
# foreground render
# --------------------
def render_foreground(surf):
    # render particles
    for p in paint_data["particles"]:
        alpha_factor = p["life"] / p["max_life"]
        size = int(p["size"] * alpha_factor)
        if size > 0:
            pygame.draw.rect(surf, p["color"], (int(p["x"] - size // 2), int(p["y"] - size // 2), size, size))

    # render floating paint jars
    t = paint_data["round_time"]
    for jar in paint_data["jars"]:
        jx = jar["x"]
        jy = jar["y"] + math.sin(t * 3.5 + jar["bob_offset"]) * 7.0
        rad = int(jar["radius"])

        # drop shadow on ground beneath floating jar
        shadow_w = 68
        shadow_h = 24
        shadow_surf = pygame.Surface((shadow_w, shadow_h), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow_surf, (0, 0, 0, 125), (0, 0, shadow_w, shadow_h))
        surf.blit(shadow_surf, (int(jx - shadow_w // 2), int(jar["y"] + 36)))

        # render paint jar sprite
        if paint_jar_img:
            j_rect = paint_jar_img.get_rect(center=(int(jx), int(jy)))
            surf.blit(paint_jar_img, j_rect)
        else:
            jar_rect = pygame.Rect(int(jx - rad), int(jy - rad), rad * 2, rad * 2)
            pygame.draw.rect(surf, (240, 240, 255), jar_rect)
            liquid_rect = pygame.Rect(int(jx - rad + 4), int(jy - rad + 8), rad * 2 - 8, rad * 2 - 12)
            pygame.draw.rect(surf, (230, 45, 45), liquid_rect)
            lid_rect = pygame.Rect(int(jx - rad * 0.7), int(jy - rad - 5), int(rad * 1.4), 6)
            pygame.draw.rect(surf, (70, 75, 90), lid_rect)
            pygame.draw.rect(surf, (30, 35, 45), jar_rect, 2)

    # render paint percentage scoreboard at top center with square corners
    percentages = paint_data.get("percentages", {})
    if percentages:
        total_p = len(percentages)
        # comfortable width so name and score never overlap
        card_w = 176
        card_h = 50
        gap = 14
        total_w = total_p * card_w + (total_p - 1) * gap
        start_x = 960 - total_w // 2
        base_y = 18

        # find winning leading player slot (highest percentage strictly above 0)
        highest_pct = -1.0
        winning_slot = None
        for slot, pct in percentages.items():
            if pct > highest_pct:
                highest_pct = pct
                winning_slot = slot

        meta = paint_data.get("players_meta", {})
        t = paint_data["round_time"]

        for idx, (slot, pct) in enumerate(sorted(percentages.items())):
            p_info = meta.get(slot, {})
            p_color = p_info.get("color", core.get_character_color(slot))
            tag_name = p_info.get("tag", f"P{slot + 1}")

            is_winner = (slot == winning_slot and highest_pct > 0.0)

            # sine size bounce for leading player box
            if is_winner:
                bounce = math.sin(t * 8.0) * 0.06
                cw = int(card_w * (1.0 + bounce))
                ch = int(card_h * (1.0 + bounce))
            else:
                cw = card_w
                ch = card_h

            cx = start_x + idx * (card_w + gap) - (cw - card_w) // 2
            cy = base_y - (ch - card_h) // 2

            bg_rect = pygame.Rect(cx, cy, cw, ch)
            # solid dark backing with square corners
            pygame.draw.rect(surf, (18, 20, 26), bg_rect)

            # leading player gets a vibrant outline in their color
            if is_winner:
                border_color = p_color
                border_width = 3
            else:
                border_color = (55, 60, 75)
                border_width = 2
            pygame.draw.rect(surf, border_color, bg_rect, border_width)

            # horizontal fill progress bar
            bar_pad = 12
            bar_w_max = cw - (bar_pad * 2)
            bar_w = int(bar_w_max * min(1.0, pct / 50.0))
            bar_h = 6
            bar_y = cy + ch - bar_h - 10
            # bar background slot
            pygame.draw.rect(surf, (30, 34, 44), (cx + bar_pad, bar_y, bar_w_max, bar_h))
            if bar_w > 0:
                pygame.draw.rect(surf, p_color, (cx + bar_pad, bar_y, bar_w, bar_h))

            # compact font avoids any overlap even with longer names
            name_surf = core.font_tiny.render(tag_name, True, p_color if is_winner else (225, 230, 240))
            surf.blit(name_surf, (cx + bar_pad, cy + 10))

            # percentage score on right with percent symbol cleanly contained inside box
            pct_text = f"{pct:.1f}%"
            pct_surf = core.font_tiny.render(pct_text, True, (255, 235, 70) if is_winner else (245, 245, 250))
            pct_x = cx + cw - bar_pad - pct_surf.get_width()
            surf.blit(pct_surf, (pct_x, cy + 10))

    # show modular countdown timer bar at bottom
    render_timer_bar(surf, paint_data["round_time"], round_duration)
