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
    render_timer_bar
)

# --------------------
# minigame metadata
# --------------------
name = "capture"
description = "zoom out and capture territory, cut enemy trails to eliminate them"

# --------------------
# zoomed out configuration
# --------------------
player_scale = 0.58
base_radius = 24
# make players slower by default
force_mult = 0.62

# --------------------
# capture arena and territory grid
# --------------------
bounds = screen_bounds
round_duration = 25.0

grid_w = 120
grid_h = 68
cell_w = core.canvas_width / grid_w
cell_h = core.canvas_height / grid_h

# --------------------
# minigame state
# --------------------
capture_data = {
    "round_time": 0.0,
    "grid": [-1] * (grid_w * grid_h),
    "percentages": {},
    "players": {},
    "particles": [],
    "cached_surface": None
}

# --------------------
# helper: check if point is in player's captured territory
# --------------------
def is_in_territory(px, py, slot):
    gx = int(px / cell_w)
    gy = int(py / cell_h)
    if 0 <= gx < grid_w and 0 <= gy < grid_h:
        return capture_data["grid"][gy * grid_w + gx] == slot
    return False

# --------------------
# helper: flood fill polygon / enclosed loop on 2d grid
# --------------------
def fill_captured_area(slot, trail_points):
    if len(trail_points) < 3:
        return

    # convert trail coordinates into small grid space
    poly_grid = []
    for tx, ty in trail_points:
        gx = max(0, min(grid_w - 1, int(tx / cell_w)))
        gy = max(0, min(grid_h - 1, int(ty / cell_h)))
        if not poly_grid or poly_grid[-1] != (gx, gy):
            poly_grid.append((gx, gy))

    if len(poly_grid) < 3:
        return

    # ensure the polygon loop is fully closed
    if poly_grid[0] != poly_grid[-1]:
        poly_grid.append(poly_grid[0])

    # draw polygon directly into 8-bit surface
    temp_surf = pygame.Surface((grid_w, grid_h), 0, 8)
    temp_surf.set_palette([(0, 0, 0), (255, 255, 255)])

    # thick outline along the path plus polygon fill ensures no narrow sections or corners fail to fill
    if len(poly_grid) >= 2:
        pygame.draw.lines(temp_surf, 1, True, poly_grid, 3)
    if len(poly_grid) >= 3:
        pygame.draw.polygon(temp_surf, 1, poly_grid)

    buf = bytes(temp_surf.get_buffer())
    grid = capture_data["grid"]

    # fill cells into owner territory
    for i in range(len(grid)):
        if buf[i] == 1:
            grid[i] = slot

    # redraw cached territory surface
    rebuild_territory_surface()

# --------------------
# helper: stamp initial base circle for player
# --------------------
def stamp_home_base(slot, cx, cy, radius_px=110.0):
    grid = capture_data["grid"]
    rad_gx = radius_px / cell_w
    rad_gy = radius_px / cell_h

    center_gx = cx / cell_w
    center_gy = cy / cell_h

    min_gx = max(0, int(center_gx - rad_gx - 1))
    max_gx = min(grid_w, int(center_gx + rad_gx + 2))
    min_gy = max(0, int(center_gy - rad_gy - 1))
    max_gy = min(grid_h, int(center_gy + rad_gy + 2))

    for gy in range(min_gy, max_gy):
        for gx in range(min_gx, max_gx):
            dx = (gx - center_gx) / rad_gx
            dy = (gy - center_gy) / rad_gy
            if (dx * dx + dy * dy) <= 1.0:
                grid[gy * grid_w + gx] = slot

# --------------------
# helper: rebuild territory rendering surface
# --------------------
palette_colors = [
    (18, 20, 26),
    (75, 160, 255),
    (255, 95, 95),
    (80, 225, 120),
    (255, 205, 75),
    (190, 95, 255),
    (255, 130, 60),
    (70, 220, 220),
    (240, 100, 170)
]

def rebuild_territory_surface():
    surf = pygame.Surface((grid_w, grid_h), 0, 8)
    surf.set_palette(palette_colors + [(0, 0, 0)] * (256 - len(palette_colors)))

    grid = capture_data["grid"]
    buf = bytearray(grid_w * grid_h)
    for i, val in enumerate(grid):
        buf[i] = (val + 1) if val >= 0 else 0

    surf.get_buffer().write(bytes(buf))
    surf.set_colorkey(0)

    # scale to full arena canvas
    scaled = pygame.transform.scale(surf, (core.canvas_width, core.canvas_height))
    capture_data["cached_surface"] = scaled

# --------------------
# arena setup
# --------------------
def setup_arena(space):
    capture_data["round_time"] = 0.0
    capture_data["grid"] = [-1] * (grid_w * grid_h)
    capture_data["percentages"].clear()
    capture_data["players"].clear()
    capture_data["particles"].clear()
    capture_data["cached_surface"] = None

    active_players = core.get_players()
    from game.players import player_colors

    bot_counter = 0
    for i, p in enumerate(active_players):
        dev_type = p.get("type", "keyboard")
        tag_str = f"BOT {bot_counter + 1}" if dev_type == "bot" else f"P{i + 1}"
        if dev_type == "bot":
            bot_counter += 1

        p_col = player_colors[i % len(player_colors)]
        capture_data["players"][i] = {
            "tag": tag_str,
            "color": p_col,
            "char_idx": p.get("char_idx", i),
            "trail": [],
            "outside": False,
            "last_pos": (0.0, 0.0),
            "home_pos": (0.0, 0.0),
            "alive": True
        }
        capture_data["percentages"][i] = 0.0

    return create_screen_stage(space, elasticity=0.92, friction=0.25)

# --------------------
# dynamic spawn positions across arena
# --------------------
def get_spawn_positions(num_players, avoid_zones=None):
    left = bounds["left"] + 240
    right = bounds["right"] - 240
    top = bounds["top"] + 180
    bottom = bounds["bottom"] - 180

    spawns = generate_spread_positions(num_players, (left, right), (top, bottom), min_dist=380.0, avoid_zones=avoid_zones)

    # stamp starting home circles
    for i, (sx, sy) in enumerate(spawns):
        stamp_home_base(i, sx, sy, radius_px=115.0)
        if i in capture_data["players"]:
            capture_data["players"][i]["home_pos"] = (sx, sy)
            capture_data["players"][i]["last_pos"] = (sx, sy)

    rebuild_territory_surface()
    return spawns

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

    if px < (left - 40) or px > (right + 40) or py < (top - 40) or py > (bottom + 40):
        slot = p_entry["slot_idx"]
        home = capture_data["players"].get(slot, {}).get("home_pos", (960.0, 540.0))
        return True, home
    return False, None

# --------------------
# bot ai steering
# --------------------
def get_ai_target(bot_entry, alive_players):
    slot = bot_entry["slot_idx"]
    p_info = capture_data["players"].get(slot)
    if not p_info:
        return (960.0, 540.0)

    body = bot_entry["body"]
    bx, by = body.position.x, body.position.y

    trail = p_info["trail"]

    # 1. if enemy trail is nearby, attack it
    for other_slot, other_info in capture_data["players"].items():
        if other_slot != slot and other_info["alive"] and other_info["trail"]:
            for tx, ty in other_info["trail"]:
                d = math.hypot(bx - tx, by - ty)
                if d < 320.0:
                    return (tx, ty)

    # 2. if out making a loop and trail is long enough, head back to home base
    if len(trail) > 14:
        hx, hy = p_info["home_pos"]
        return (hx, hy)

    # 3. otherwise roam outward to capture space with randomized arc direction
    turn_dir = bot_entry.get("bot_turn_dir", 1.0)
    if random.random() < 0.05:
        turn_dir = -turn_dir
        bot_entry["bot_turn_dir"] = turn_dir
    ang = body.angle + (0.45 * turn_dir)
    target_x = max(180, min(core.canvas_width - 180, bx + math.cos(ang) * 260.0))
    target_y = max(140, min(core.canvas_height - 140, by + math.sin(ang) * 260.0))
    return (target_x, target_y)

# --------------------
# per frame update
# --------------------
def update(dt, player_bodies, player_kill=None, award_point=None, food_particles=None, **kwargs):
    capture_data["round_time"] += dt
    import sound

    alive_players = [p for p in player_bodies if p.get("alive")]

    # update particles
    alive_particles = []
    for p in capture_data["particles"]:
        p["life"] -= dt
        if p["life"] > 0:
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            alive_particles.append(p)
    capture_data["particles"] = alive_particles

    # 1. record trails and check loop closure
    for p in alive_players:
        slot = p["slot_idx"]
        body = p["body"]
        px, py = body.position.x, body.position.y

        p_data = capture_data["players"].get(slot)
        if not p_data:
            continue

        p_data["alive"] = True
        inside = is_in_territory(px, py, slot)

        if inside:
            if p_data["outside"] and len(p_data["trail"]) >= 3:
                # completed loop: close trail and capture territory
                sound.play("ui_select", volume=0.85)
                # add home base entry point to complete polygon
                p_data["trail"].append((px, py))
                fill_captured_area(slot, p_data["trail"])
                p_data["trail"].clear()

                # spawn colorful capture sparkle burst
                p_col = p_data["color"]
                for _ in range(16):
                    ang = random.uniform(0, math.pi * 2)
                    spd = random.uniform(80, 260)
                    capture_data["particles"].append({
                        "x": px,
                        "y": py,
                        "vx": math.cos(ang) * spd,
                        "vy": math.sin(ang) * spd,
                        "color": p_col,
                        "life": random.uniform(0.3, 0.6),
                        "max_life": 0.6,
                        "size": random.uniform(4, 8)
                    })
            p_data["outside"] = False
        else:
            p_data["outside"] = True
            # add point to trail if moved enough distance
            trail = p_data["trail"]
            if not trail:
                trail.append((px, py))
            else:
                last_x, last_y = trail[-1]
                if math.hypot(px - last_x, py - last_y) >= 12.0:
                    trail.append((px, py))

    # 2. check player-to-trail collisions (cutting enemy trails kills the trail owner)
    killed_slots = set()
    for p in alive_players:
        body = p["body"]
        px, py = body.position.x, body.position.y
        prad = p.get("radius", 20.0)
        slot = p["slot_idx"]

        for other_slot, other_data in capture_data["players"].items():
            if other_slot != slot and other_data["alive"] and other_data["trail"]:
                trail = other_data["trail"]
                # check collision with trail segments
                for idx in range(len(trail)):
                    tx, ty = trail[idx]
                    if math.hypot(px - tx, py - ty) < (prad + 10.0):
                        killed_slots.add(other_slot)
                        break

    # 3. execute eliminations
    for dead_slot in killed_slots:
        target_p = next((p for p in alive_players if p["slot_idx"] == dead_slot), None)
        dead_data = capture_data["players"].get(dead_slot)
        if dead_data:
            dead_data["alive"] = False
            dead_data["trail"].clear()

        # clear dead player's captured territory
        grid = capture_data["grid"]
        for i in range(len(grid)):
            if grid[i] == dead_slot:
                grid[i] = -1
        rebuild_territory_surface()

        sound.play("explosion", volume=0.85)

        if target_p:
            t_body = target_p["body"]
            t_col = dead_data["color"] if dead_data else (255, 60, 60)
            if food_particles is not None:
                spawn_square_particles(food_particles, (t_body.position.x, t_body.position.y), [t_col, (255, 255, 255)], count=36)
            if callable(player_kill):
                player_kill(target_p, how="a cut trail")
            else:
                target_p["alive"] = False

    # 4. compute territory percentages
    grid = capture_data["grid"]
    total = float(len(grid))
    counts = {}
    for cell in grid:
        if cell >= 0:
            counts[cell] = counts.get(cell, 0) + 1

    for s in capture_data["players"]:
        capture_data["percentages"][s] = (counts.get(s, 0) / total) * 100.0

# --------------------
# win condition
# --------------------
def check_winner(minigame_scores, player_bodies):
    percentages = capture_data.get("percentages", {})

    # instant win at 40% territory
    for slot, pct in percentages.items():
        if pct >= 40.0:
            return slot

    # timer expiration win
    if capture_data["round_time"] >= round_duration:
        if percentages:
            return max(percentages.keys(), key=lambda s: percentages[s])

    alive = [p for p in player_bodies if p.get("alive")]
    if len(alive) == 1 and len(player_bodies) > 1:
        return alive[0]["slot_idx"]

    return None

# --------------------
# background render
# --------------------
def render_background(surf):
    surf.fill((16, 18, 24))

    # grid line pattern
    grid_gap = 60
    for x in range(0, core.canvas_width, grid_gap):
        pygame.draw.line(surf, (24, 28, 36), (x, 0), (x, core.canvas_height), 1)
    for y in range(0, core.canvas_height, grid_gap):
        pygame.draw.line(surf, (24, 28, 36), (0, y), (core.canvas_width, y), 1)

    # render captured territory surfaces with smooth alpha
    if capture_data.get("cached_surface"):
        territory_surf = capture_data["cached_surface"]
        surf.blit(territory_surf, (0, 0))

    # render ghost trails behind players in the background layer
    for slot, p_data in capture_data["players"].items():
        trail = p_data.get("trail", [])
        if len(trail) >= 2:
            color = p_data["color"]
            # thick outer border for crisp definition
            border_col = (max(0, int(color[0] * 0.40)), max(0, int(color[1] * 0.40)), max(0, int(color[2] * 0.40)))
            pygame.draw.lines(surf, border_col, False, trail, 24)
            # thick solid colored trail body
            pygame.draw.lines(surf, color, False, trail, 16)

# --------------------
# foreground render
# --------------------
def render_foreground(surf):
    t = capture_data["round_time"]

    # 1. render particles
    for p in capture_data["particles"]:
        alpha_factor = p["life"] / p["max_life"]
        size = int(p["size"] * alpha_factor)
        if size > 0:
            pygame.draw.rect(surf, p["color"], (int(p["x"] - size // 2), int(p["y"] - size // 2), size, size))

    # 2. scoreboard at top center
    percentages = capture_data.get("percentages", {})
    if percentages:
        total_p = len(percentages)
        card_w = 176
        card_h = 50
        gap = 14
        total_w = total_p * card_w + (total_p - 1) * gap
        start_x = 960 - total_w // 2
        base_y = 18

        highest_pct = -1.0
        winning_slot = None
        for s, pct in percentages.items():
            if pct > highest_pct:
                highest_pct = pct
                winning_slot = s

        for idx, (slot, pct) in enumerate(sorted(percentages.items())):
            p_data = capture_data["players"].get(slot, {})
            p_color = p_data.get("color", (255, 255, 255))
            tag_name = p_data.get("tag", f"P{slot + 1}")
            is_winner = (slot == winning_slot and highest_pct > 0.0)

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
            pygame.draw.rect(surf, (18, 20, 26), bg_rect)

            border_col = p_color if is_winner else (55, 60, 75)
            border_w = 3 if is_winner else 2
            pygame.draw.rect(surf, border_col, bg_rect, border_w)

            bar_pad = 12
            bar_w_max = cw - (bar_pad * 2)
            bar_w = int(bar_w_max * min(1.0, pct / 40.0))
            bar_h = 6
            bar_y = cy + ch - bar_h - 10
            pygame.draw.rect(surf, (30, 34, 44), (cx + bar_pad, bar_y, bar_w_max, bar_h))
            if bar_w > 0:
                pygame.draw.rect(surf, p_color, (cx + bar_pad, bar_y, bar_w, bar_h))

            name_surf = core.font_tiny.render(tag_name, True, p_color if is_winner else (225, 230, 240))
            surf.blit(name_surf, (cx + bar_pad, cy + 10))

            pct_text = f"{pct:.1f}%"
            pct_surf = core.font_tiny.render(pct_text, True, (255, 235, 70) if is_winner else (245, 245, 250))
            pct_x = cx + cw - bar_pad - pct_surf.get_width()
            surf.blit(pct_surf, (pct_x, cy + 10))

    # show modular countdown timer bar at bottom
    render_timer_bar(surf, capture_data["round_time"], round_duration)
