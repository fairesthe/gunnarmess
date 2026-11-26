import math
import random
import pygame
import pymunk

# --------------------
# arena static boundaries builder
# --------------------
def create_walled_arena(space, bounds, corner_cut=80, wall_thickness=10, elasticity=0.90, friction=0.25, openings=None):
    l = bounds["left"]
    t = bounds["top"]
    r = bounds["right"]
    b = bounds["bottom"]
    cut = corner_cut

    if openings is None:
        openings = []

    # default segments forming an octagonal arena
    segments = [
        ((l + cut, t), (r - cut, t)),
        ((r - cut, t), (r, t + cut)),
        ((r, t + cut), (r, b - cut)),
        ((r, b - cut), (r - cut, b)),
        ((r - cut, b), (l + cut, b)),
        ((l + cut, b), (l, b - cut)),
        ((l, b - cut), (l, t + cut)),
        ((l, t + cut), (l + cut, t))
    ]

    walls = []
    for p1, p2 in segments:
        w = pymunk.Segment(space.static_body, p1, p2, wall_thickness)
        w.elasticity = elasticity
        w.friction = friction
        space.add(w)
        walls.append(w)

    return walls

# --------------------
# dynamic circle physics body creator
# --------------------
def create_circle_body(space, pos, radius, mass, elasticity=0.92, friction=0.25):
    moment = pymunk.moment_for_circle(mass, 0, radius)
    body = pymunk.Body(mass, moment)
    body.position = pos
    shape = pymunk.Circle(body, radius)
    shape.elasticity = elasticity
    shape.friction = friction
    space.add(body, shape)
    return body, shape

# --------------------
# shared spread spawn positions generator
# --------------------
def generate_spread_positions(num_players, x_range, y_range, min_dist=200.0, attempts=40, avoid_zones=None):
    min_x, max_x = x_range
    min_y, max_y = y_range
    positions = []

    if avoid_zones is None:
        avoid_zones = []

    for _ in range(num_players):
        best_pos = None
        best_dist = 0.0
        for _ in range(attempts):
            cx = random.uniform(min_x, max_x)
            cy = random.uniform(min_y, max_y)

            # check collision with avoid zones
            in_avoid = False
            for z in avoid_zones:
                zx = z.get("x", 0.0)
                zy = z.get("y", 0.0)
                rx = z.get("radius_x", z.get("radius", 100.0))
                ry = z.get("radius_y", z.get("radius", 100.0))
                norm_x = (cx - zx) / rx
                norm_y = (cy - zy) / ry
                if (norm_x * norm_x + norm_y * norm_y) <= 1.0:
                    in_avoid = True
                    break
            if in_avoid:
                continue

            if not positions:
                best_pos = (cx, cy)
                break
            closest = min(math.hypot(cx - px, cy - py) for px, py in positions)
            if closest >= min_dist:
                best_pos = (cx, cy)
                break
            if closest > best_dist:
                best_dist = closest
                best_pos = (cx, cy)

        if best_pos:
            positions.append(best_pos)
        else:
            positions.append((random.uniform(min_x, max_x), random.uniform(min_y, max_y)))

    random.shuffle(positions)
    return positions

# --------------------
# particle burst helper
# --------------------
def spawn_square_particles(food_particles, pos, colors, count=30, speed_range=(100, 500), radius_range=(4.0, 9.0), life=0.6):
    if food_particles is None:
        return

    from game.particles import food_pool
    px, py = pos
    color_list = colors if isinstance(colors, list) else [colors]

    for _ in range(count):
        ang = random.uniform(0, math.pi * 2)
        spd = random.uniform(speed_range[0], speed_range[1])
        c = random.choice(color_list)
        r = random.uniform(radius_range[0], radius_range[1])
        if food_pool:
            p = food_pool.pop()
            p["x"] = px
            p["y"] = py
            p["vx"] = math.cos(ang) * spd
            p["vy"] = math.sin(ang) * spd
            p["color"] = c
            p["radius"] = r
            p["life"] = life
            p["max_life"] = life
            food_particles.append(p)
        else:
            food_particles.append({
                "x": px,
                "y": py,
                "vx": math.cos(ang) * spd,
                "vy": math.sin(ang) * spd,
                "color": c,
                "radius": r,
                "life": life,
                "max_life": life
            })

# --------------------
# impact kick impulse helper
# --------------------
def apply_impact_impulse(target_body, source_pos, base_impulse=360.0, speed_mult=1.8, source_velocity=(0.0, 0.0)):
    bx = target_body.position.x
    by = target_body.position.y
    sx, sy = source_pos
    dx = bx - sx
    dy = by - sy
    dist = math.hypot(dx, dy)

    if dist < 0.001:
        nx, ny = 1.0, 0.0
    else:
        nx = dx / dist
        ny = dy / dist

    pspeed = math.hypot(source_velocity[0], source_velocity[1])
    impulse_strength = max(base_impulse, pspeed * speed_mult + base_impulse * 0.7)
    target_body.apply_impulse_at_local_point((nx * impulse_strength, ny * impulse_strength))
    return nx, ny

# --------------------
# full window screen-edge stage boundaries
# --------------------
screen_bounds = {
    "left": 0,
    "top": 0,
    "right": 1920,
    "bottom": 1080,
    "corner_cut": 0
}

def create_screen_stage(space, elasticity=0.92, friction=0.25, wall_thickness=12):
    return create_walled_arena(
        space,
        screen_bounds,
        corner_cut=0,
        wall_thickness=wall_thickness,
        elasticity=elasticity,
        friction=friction
    )

# --------------------
# modular pushable heavy crates manager
# --------------------
crate_img_cached = None

def load_crate_image(res_dir="resources"):
    global crate_img_cached
    if crate_img_cached is not None:
        return crate_img_cached
    import os
    crate_path = os.path.join(res_dir, "minigames", "crate.png")
    if os.path.exists(crate_path):
        raw = pygame.image.load(crate_path)
        crate_img_cached = pygame.Surface(raw.get_size(), pygame.SRCALPHA)
        crate_img_cached.blit(raw, (0, 0))
    return crate_img_cached

def spawn_arena_crates(space, count=8, avoid_zones=None, res_dir="resources"):
    raw_img = load_crate_image(res_dir)
    crate_sizes = [64, 76, 88, 100, 114, 128]
    crate_spawns = generate_spread_positions(count, (260, 1660), (220, 860), min_dist=220.0, avoid_zones=avoid_zones)

    crates = []
    for i in range(min(count, len(crate_spawns))):
        pos = crate_spawns[i]
        c_size = random.choice(crate_sizes)
        # lightweight pushable mass
        mass = max(1.2, (c_size / 64.0) * 1.6)

        # infinite moment of inertia prevents rotation
        c_body = pymunk.Body(mass, float("inf"))
        c_body.position = pos
        c_shape = pymunk.Poly.create_box(c_body, (c_size, c_size))
        c_shape.elasticity = 0.88
        c_shape.friction = 0.28
        space.add(c_body, c_shape)

        scaled_img = None
        if raw_img:
            scaled_img = pygame.transform.scale(raw_img, (c_size, c_size))

        crates.append({
            "body": c_body,
            "shape": c_shape,
            "size": c_size,
            "image": scaled_img
        })
    return crates

def update_crates_physics(crates, dt):
    # maintain upright non-rotating orientation and linear damping
    for c in crates:
        cb = c["body"]
        cb.angle = 0.0
        cb.angular_velocity = 0.0
        cb.velocity *= (0.96 ** (dt * 60))

def render_arena_crates(surf, crates):
    import game
    cur_mess = getattr(game, "current_mess", None)

    for c in crates:
        cb = c["body"]
        cx = int(cb.position.x)
        cy = int(cb.position.y)
        sz = c["size"]

        if cur_mess and hasattr(cur_mess, "get_object_scale"):
            p_scale = cur_mess.get_object_scale(cb)
            sz = max(4, int(sz * p_scale))

        # crate ground drop shadow
        shadow_w = int(sz * 1.12)
        shadow_h = int(sz * 0.36)
        draw_drop_shadow(surf, (cx, cy + sz // 2 + 4), shadow_w, shadow_h, alpha=115, pixel_step=4)

        img = c.get("image")
        if img:
            surf.blit(img, img.get_rect(center=(cx, cy)))
        else:
            crate_rect = pygame.Rect(cx - sz // 2, cy - sz // 2, sz, sz)
            pygame.draw.rect(surf, (160, 105, 50), crate_rect)
            pygame.draw.rect(surf, (100, 60, 25), crate_rect, width=3)

# --------------------
# modular round countdown timer bar
# --------------------
timer_icon_cached = None

def get_timer_icon(res_dir="resources"):
    global timer_icon_cached
    if timer_icon_cached is not None:
        return timer_icon_cached
    import os
    icon_path = os.path.join(res_dir, "ui", "timer_icon.png")
    if os.path.exists(icon_path):
        raw = pygame.image.load(icon_path)
        timer_icon_cached = pygame.Surface(raw.get_size(), pygame.SRCALPHA)
        timer_icon_cached.blit(raw, (0, 0))
    return timer_icon_cached

def render_timer_bar(surf, elapsed_time, total_duration, y=None, width=460, height=14, res_dir="resources"):
    import core
    time_left = max(0.0, total_duration - elapsed_time)
    ratio = max(0.0, min(1.0, time_left / max(0.001, total_duration)))

    bx = (core.canvas_width - width) // 2
    by = (core.canvas_height - 30) if y is None else y

    # text with seconds left in a prominent unrounded box with timer icon
    timer_str = f"{time_left:.1f}s"
    txt_col = (255, 235, 70) if ratio > 0.25 else (255, 80, 80)
    t_surf = core.font_small.render(timer_str, True, txt_col)

    icon = get_timer_icon(res_dir)
    icon_sz = 26
    scaled_icon = pygame.transform.scale(icon, (icon_sz, icon_sz)) if icon else None

    content_w = t_surf.get_width() + (icon_sz + 12 if scaled_icon else 0)
    box_pad_x = 18
    box_h = 38
    box_w = content_w + box_pad_x * 2
    box_x = (core.canvas_width - box_w) // 2
    box_y = by - box_h - 10

    box_rect = pygame.Rect(box_x, box_y, box_w, box_h)
    pygame.draw.rect(surf, (16, 18, 24), box_rect)
    border_col = (255, 255, 255) if ratio > 0.25 else (255, 70, 70)
    pygame.draw.rect(surf, border_col, box_rect, width=3)

    # draw icon and text inside box
    draw_x = box_x + box_pad_x
    if scaled_icon:
        surf.blit(scaled_icon, (draw_x, box_y + (box_h - icon_sz) // 2))
        draw_x += icon_sz + 12
    surf.blit(t_surf, (draw_x, box_y + (box_h - t_surf.get_height()) // 2))

    # background container and colored progress bar without rounding
    bg_bar = pygame.Rect(bx - 2, by - 2, width + 4, height + 4)
    pygame.draw.rect(surf, (15, 15, 20), bg_bar)
    fill_w = max(0, int(width * ratio))
    bar_color = (80, 220, 120) if ratio > 0.3 else (240, 70, 70)
    pygame.draw.rect(surf, bar_color, (bx, by, fill_w, height))
    pygame.draw.rect(surf, (255, 255, 255), bg_bar, width=2)

# --------------------
# shared arena spawn positions helper
# --------------------
def get_standard_spawn_positions(num_players, margin=140, min_dist=220.0, avoid_zones=None, bounds=screen_bounds):
    left = bounds["left"] + margin
    right = bounds["right"] - margin
    top = bounds["top"] + margin
    bottom = bounds["bottom"] - margin
    return generate_spread_positions(num_players, (left, right), (top, bottom), min_dist=min_dist, avoid_zones=avoid_zones)

# --------------------
# shared out of bounds safety check
# --------------------
def default_out_of_bounds(p_entry, bounds=screen_bounds, margin=80.0, respawn=(960.0, 540.0)):
    body = p_entry["body"]
    px = body.position.x
    py = body.position.y
    left = bounds["left"]
    top = bounds["top"]
    right = bounds["right"]
    bottom = bounds["bottom"]

    if px < (left - margin) or px > (right + margin) or py < (top - margin) or py > (bottom + margin):
        return True, respawn
    return False, None

# --------------------
# modular background loader and renderer
# --------------------
minigame_bg_cache = {}

def load_minigame_background(game_name, res_dir="resources"):
    if game_name in minigame_bg_cache:
        return minigame_bg_cache[game_name]
    import os
    import core
    bg_path = os.path.join(res_dir, "minigames", game_name, "background.png")
    if os.path.exists(bg_path):
        raw = pygame.image.load(bg_path)
        scaled = pygame.transform.scale(raw, (core.canvas_width, core.canvas_height))
        minigame_bg_cache[game_name] = scaled
        return scaled
    minigame_bg_cache[game_name] = None
    return None

def render_default_background(surf, bg_img, fallback_color=(28, 22, 34)):
    if bg_img:
        surf.blit(bg_img, (0, 0))
    else:
        surf.fill(fallback_color)

# --------------------
# entity drop shadow helper with pixelated stepping
# --------------------
pixel_shadow_cache = {}

def get_pixelated_ellipse_shadow(width, height, alpha=110, color=(10, 10, 15), pixel_step=4):
    w = max(4, int(width))
    h = max(4, int(height))
    # snap to pixel step grid for pixelated retro styling
    step = max(2, pixel_step)
    gw = max(2, w // step)
    gh = max(2, h // step)
    cache_key = (gw, gh, alpha, color, step)
    if cache_key in pixel_shadow_cache:
        return pixel_shadow_cache[cache_key]

    # draw low-res ellipse then scale up nearest neighbor
    low = pygame.Surface((gw, gh), pygame.SRCALPHA)
    pygame.draw.ellipse(low, (color[0], color[1], color[2], alpha), (0, 0, gw, gh))
    scaled = pygame.transform.scale(low, (gw * step, gh * step))
    pixel_shadow_cache[cache_key] = scaled
    return scaled

def draw_drop_shadow(surf, center_pos, width, height, alpha=110, color=(10, 10, 15), pixel_step=4):
    cx, cy = center_pos
    shadow = get_pixelated_ellipse_shadow(width, height, alpha=alpha, color=color, pixel_step=pixel_step)
    sw, sh = shadow.get_size()
    surf.blit(shadow, (int(cx - sw // 2), int(cy - sh // 2)))
