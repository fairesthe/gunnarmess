import math
import random
import pygame
import pymunk
import core
import ai

# --------------------
# player color palettes
# --------------------
player_colors = [
    (75, 160, 255),
    (255, 95, 95),
    (80, 225, 120),
    (255, 205, 75)
]

splat_palette = [
    (235, 60, 60),
    (245, 195, 55),
    (230, 90, 160),
    (240, 240, 245),
    (90, 200, 110)
]

rank_colors = [
    (255, 215, 60),
    (200, 210, 220),
    (205, 135, 75),
    (140, 150, 165)
]

# --------------------
# active player physics bodies list
# --------------------
player_bodies = []
falling_players = []

# --------------------
# spawn physics players
# --------------------
def spawn_players(space, active_players, resolved_characters, current_mess, spawn_positions, current_minigame=None):
    player_bodies.clear()
    falling_players.clear()

    playable = [i for i, c in enumerate(core.get_roster()) if c["id"] not in ("random", "mystery")]

    # support zoomed out / scale adjustment from minigame or mess
    m_scale = getattr(current_minigame, "player_scale", 1.0) if current_minigame else 1.0
    mess_scale = getattr(current_mess, "player_scale", 1.0) if current_mess else 1.0
    render_scale = 0.88 * m_scale * mess_scale

    base_r = getattr(current_minigame, "base_radius", None) if current_minigame else None
    if base_r is None:
        base_r = getattr(current_mess, "base_radius", 36)
    base_radius = int(base_r * (m_scale if getattr(current_minigame, "base_radius", None) is None else 1.0))
    base_mass = getattr(current_mess, "base_mass", 6.0)

    bot_counter = 0

    for i, p in enumerate(active_players):
        spawn_x, spawn_y = spawn_positions[i % len(spawn_positions)]
        body_radius = base_radius
        mass = base_mass
        body = pymunk.Body(mass, float('inf'))
        body.position = (spawn_x, spawn_y)
        body.angle = random.uniform(0, math.pi * 2)

        shape = pymunk.Circle(body, body_radius)
        shape.elasticity = getattr(current_minigame, "player_elasticity", 0.74)
        shape.friction = getattr(current_minigame, "player_friction", getattr(current_mess, "player_friction", 0.22))
        space.add(body, shape)

        if i not in resolved_characters:
            c_idx = p.get("char_idx", 0)
            c_info = core.get_character(c_idx)
            if (not c_info) or c_info.get("id") in ("random", "mystery"):
                c_idx = random.choice(playable) if playable else 0
            resolved_characters[i] = c_idx

        chosen_char_idx = resolved_characters[i]
        sprite_color = core.get_character_color(chosen_char_idx)

        dev_type = p.get("type", "keyboard")
        if dev_type == "bot":
            bot_counter += 1
            tag_str = f"BOT {bot_counter}"
        else:
            tag_str = f"P{i + 1}"

        player_bodies.append({
            "player_info": p,
            "char_idx": chosen_char_idx,
            "body": body,
            "shape": shape,
            "radius": body_radius,
            "scale": render_scale,
            "color": player_colors[i % len(player_colors)],
            "sprite_color": sprite_color,
            "slot_idx": i,
            "tag": tag_str,
            "alive": True,
            "squish_timer": 0.0,
            "squish_x": 1.0,
            "squish_y": 1.0,
            "ghost_trail": [],
            "trail_timer": 0.0,
            "dash_cooldown_timer": 0.0,
            "dash_ghost_timer": 0.0,
            "prev_dash_pressed": False,
            "bot_timer": 0.0,
            "bot_dir": (0.0, 0.0)
        })

# --------------------
# player input and physics thrust
# --------------------
def process_player_input(p_entry, keys_pressed, joysticks, dt, current_minigame, current_mess, skid_marks):
    if not p_entry["alive"]:
        return

    body = p_entry["body"]
    p_info = p_entry["player_info"]
    dev_type = p_info.get("type", "keyboard")
    dev_id = p_info.get("id")

    thrust_x = 0.0
    thrust_y = 0.0

    force_mult = getattr(current_mess, "force_mult", 1.0)
    if current_minigame and hasattr(current_minigame, "force_mult"):
        force_mult *= float(current_minigame.force_mult)

    human_force = 2950.0 * force_mult
    bot_force = 2500.0 * force_mult
    force_mag = human_force

    if dev_type == "keyboard":
        if keys_pressed[pygame.K_w] or keys_pressed[pygame.K_UP]:
            thrust_y -= 1.0
        if keys_pressed[pygame.K_s] or keys_pressed[pygame.K_DOWN]:
            thrust_y += 1.0
        if keys_pressed[pygame.K_a] or keys_pressed[pygame.K_LEFT]:
            thrust_x -= 1.0
        if keys_pressed[pygame.K_d] or keys_pressed[pygame.K_RIGHT]:
            thrust_x += 1.0

        length = math.hypot(thrust_x, thrust_y)
        if length > 0.001:
            thrust_x /= length
            thrust_y /= length

    elif dev_type == "controller":
        joy = joysticks.get(dev_id)
        if joy:
            num_axes = joy.get_numaxes()
            ax = joy.get_axis(0) if num_axes > 0 else 0.0
            ay = joy.get_axis(1) if num_axes > 1 else 0.0
            deadzone = 0.18
            if abs(ax) > deadzone or abs(ay) > deadzone:
                thrust_x = ax
                thrust_y = ay

            if joy.get_numhats() > 0:
                hat = joy.get_hat(0)
                if hat[0] != 0:
                    thrust_x = float(hat[0])
                if hat[1] != 0:
                    thrust_y = float(-hat[1])

            mag = math.hypot(thrust_x, thrust_y)
            if mag > 1.0:
                thrust_x /= mag
                thrust_y /= mag

    elif dev_type == "bot":
        alive_players = [p for p in player_bodies if p.get("alive", False)]
        thrust_x, thrust_y = ai.update_bot_ai(p_entry, alive_players, current_minigame, dt, current_mess)
        force_mag = bot_force

    # counter steering boost gives responsive control
    if abs(thrust_x) > 0.01 or abs(thrust_y) > 0.01:
        vel_mag = math.hypot(body.velocity.x, body.velocity.y)
        if vel_mag > 20:
            norm_vx = body.velocity.x / vel_mag
            norm_vy = body.velocity.y / vel_mag
            dot = norm_vx * thrust_x + norm_vy * thrust_y
            counter_boost = getattr(current_mess, "counter_boost", 1.30)
            if dot < 0.0:
                force_mag *= counter_boost

        fx = thrust_x * force_mag
        fy = thrust_y * force_mag
        body.apply_force_at_world_point((fx, fy), body.position)

        target_ang = math.atan2(thrust_y, thrust_x)
        diff = (target_ang - body.angle + math.pi) % (math.pi * 2) - math.pi
        body.angular_velocity = diff * 18.0
    else:
        body.angular_velocity = 0.0

    # natural traction deceleration when player lets go of controls
    if abs(thrust_x) <= 0.01 and abs(thrust_y) <= 0.01:
        traction = getattr(current_minigame, "traction", getattr(current_mess, "traction", 0.88))
        body.velocity *= (traction ** (dt * 60))

    # dash trigger
    dash_pressed = False
    if dev_type == "keyboard":
        dash_pressed = bool(keys_pressed[pygame.K_SPACE])
    elif dev_type == "controller":
        joy = joysticks.get(dev_id)
        if joy:
            for btn_idx in (0, 1, 5):
                if btn_idx < joy.get_numbuttons() and joy.get_button(btn_idx):
                    dash_pressed = True
                    break
    elif dev_type == "bot":
        # strategic bot dash hook
        alive_players = [p for p in player_bodies if p.get("alive", False)]
        if ai.should_bot_dash(p_entry, alive_players, current_minigame, current_mess):
            dash_pressed = True

    cooldown_max = getattr(current_mess, "dash_cooldown", 5.0)
    dash_power = getattr(current_mess, "dash_power", 5200.0)
    p_entry["dash_cooldown_max"] = cooldown_max

    if p_entry.get("dash_cooldown_timer", 0.0) > 0:
        p_entry["dash_cooldown_timer"] = max(0.0, p_entry["dash_cooldown_timer"] - dt)

    prev_dash = p_entry.get("prev_dash_pressed", False)
    p_entry["prev_dash_pressed"] = dash_pressed

    if dash_pressed and not prev_dash and p_entry.get("dash_cooldown_timer", 0.0) <= 0:
        p_entry["dash_cooldown_timer"] = cooldown_max
        p_entry["dash_ghost_timer"] = 0.44

        import sound
        sound.play("whoosh", volume=1.0)

        if abs(thrust_x) > 0.01 or abs(thrust_y) > 0.01:
            dx, dy = thrust_x, thrust_y
        else:
            speed = math.hypot(body.velocity.x, body.velocity.y)
            if speed > 20:
                dx, dy = body.velocity.x / speed, body.velocity.y / speed
            else:
                dx, dy = math.cos(body.angle), math.sin(body.angle)

        body.apply_impulse_at_world_point((dx * dash_power, dy * dash_power), body.position)

    # skid marks
    speed = math.hypot(body.velocity.x, body.velocity.y)
    if speed > 160 and random.random() < 0.35:
        trail_color = p_entry["color"]
        skid_marks.append({
            "x": body.position.x - body.velocity.x * 0.04,
            "y": body.position.y - body.velocity.y * 0.04,
            "color": (trail_color[0], trail_color[1], trail_color[2]),
            "radius": random.uniform(4.0, 8.5),
            "life": 1.0,
            "max_life": 1.0
        })

# --------------------
# modular player kill
# --------------------
def player_kill(p_entry, space, trigger_screen_shake_func, food_particles, how=None, *args, **kwargs):
    if not p_entry or not p_entry.get("alive"):
        return
    p_entry["alive"] = False
    # disapply scaling animation upon elimination
    p_entry["squish_x"] = 1.0
    p_entry["squish_y"] = 1.0
    p_entry["squish_timer"] = 0.0

    # toast notification for player elimination
    tag_str = p_entry.get("tag", f"P{p_entry.get('slot_idx', 0) + 1}")
    kill_how = how or kwargs.get("reason") or (args[0] if args else None)
    if kill_how:
        clean_how = kill_how if kill_how.lower().startswith("by ") else f"by {kill_how}"
        msg = f"{tag_str} was killed {clean_how}"
    else:
        msg = f"{tag_str} was eliminated"

    # player accent color and death icon
    player_color = p_entry.get("color", p_entry.get("sprite_color", (235, 60, 60)))
    core.show_toast(msg, duration=3.0, accent_color=player_color, icon="resources/death.png", category="death")

    if callable(trigger_screen_shake_func):
        trigger_screen_shake_func(22.0, 0.38)

    body = p_entry["body"]
    px = body.position.x
    py = body.position.y
    splat_color = p_entry.get("sprite_color", p_entry.get("color", (240, 50, 50)))

    # explode into a bunch of square particles
    if food_particles is not None:
        for _ in range(48):
            ang = random.uniform(0, math.pi * 2)
            spd = random.uniform(100, 650)
            food_particles.append({
                "x": px,
                "y": py,
                "vx": math.cos(ang) * spd + body.velocity.x * 0.25,
                "vy": math.sin(ang) * spd + body.velocity.y * 0.25,
                "color": splat_color,
                "radius": random.uniform(4.0, 11.0),
                "life": random.uniform(0.45, 0.95),
                "max_life": 0.95
            })

    falling_players.append({
        "char_idx": p_entry.get("char_idx", 0),
        "color": p_entry.get("color", splat_color),
        "x": px,
        "y": py,
        "vx": body.velocity.x * 0.5 + random.uniform(-60, 60),
        "vy": body.velocity.y * 0.5 + random.uniform(-60, 60),
        "scale": p_entry.get("scale", 1.0),
        "angle": body.angle,
        "life": 0.6
    })

    if space and p_entry.get("shape") and p_entry["shape"] in space.shapes:
        space.remove(p_entry["shape"], p_entry["body"])

# --------------------
# outlined and tinted sprite cache
# --------------------
_outlined_sprite_cache = {}
_ghost_sprite_cache = {}

def get_tinted_ghost_sprite(base_img, color):
    cache_key = (id(base_img), color)
    cached = _ghost_sprite_cache.get(cache_key)
    if cached is not None:
        return cached

    mask = pygame.mask.from_surface(base_img)
    ghost = mask.to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))
    _ghost_sprite_cache[cache_key] = ghost
    return ghost

def get_outlined_sprite(base_img, color, black_thickness=2, color_thickness=2):
    cache_key = (id(base_img), color, black_thickness, color_thickness)
    cached = _outlined_sprite_cache.get(cache_key)
    if cached is not None:
        return cached

    w, h = base_img.get_size()
    total_t = black_thickness + color_thickness
    mask = pygame.mask.from_surface(base_img)
    color_mask = mask.to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))
    black_mask = mask.to_surface(setcolor=(0, 0, 0, 255), unsetcolor=(0, 0, 0, 0))

    out_surf = pygame.Surface((w + total_t * 2, h + total_t * 2), pygame.SRCALPHA)

    # outer player color outline
    for dx in range(-total_t, total_t + 1):
        for dy in range(-total_t, total_t + 1):
            if dx * dx + dy * dy <= total_t * total_t + 1:
                out_surf.blit(color_mask, (total_t + dx, total_t + dy))

    # inner black outline before player color outline
    for dx in range(-black_thickness, black_thickness + 1):
        for dy in range(-black_thickness, black_thickness + 1):
            if dx * dx + dy * dy <= black_thickness * black_thickness + 1:
                out_surf.blit(black_mask, (total_t + dx, total_t + dy))

    # base sprite in center
    out_surf.blit(base_img, (total_t, total_t))
    _outlined_sprite_cache[cache_key] = out_surf
    return out_surf

# --------------------
# update and render players
# --------------------
def update_players_animation(dt, current_mess=None, current_minigame=None):
    use_ghosts = getattr(current_mess, "has_ghost_trails", False)

    for p_entry in player_bodies:
        # update and clean up ghost trails
        trail = p_entry.get("ghost_trail", [])
        for tr in trail:
            tr["life"] -= dt
        p_entry["ghost_trail"] = [tr for tr in trail if tr["life"] > 0]

        if not p_entry.get("alive"):
            continue

        body = p_entry["body"]
        speed = math.hypot(body.velocity.x, body.velocity.y)

        # check if player is currently falling off an edge
        is_falling = False
        if current_minigame and hasattr(current_minigame, "is_falling"):
            is_falling = current_minigame.is_falling(p_entry)

        # spawn ghost trail for speed boost mess or active dash
        dashing = p_entry.get("dash_ghost_timer", 0.0) > 0
        if dashing:
            p_entry["dash_ghost_timer"] = max(0.0, p_entry["dash_ghost_timer"] - dt)

        if (use_ghosts or dashing) and speed > 60.0:
            p_entry["trail_timer"] = p_entry.get("trail_timer", 0.0) + dt
            interval = 0.025 if dashing else 0.035
            if p_entry["trail_timer"] >= interval:
                p_entry["trail_timer"] = 0.0
                p_entry["ghost_trail"].append({
                    "x": body.position.x,
                    "y": body.position.y,
                    "squish_x": p_entry.get("squish_x", 1.0),
                    "squish_y": p_entry.get("squish_y", 1.0),
                    "life": 0.28,
                    "max_life": 0.28
                })

        if speed > 20.0 and not is_falling:
            # squish up and down based on velocity
            rate = 9.0 + speed * 0.02
            p_entry["squish_timer"] = p_entry.get("squish_timer", 0.0) + dt * rate
            bounce = math.sin(p_entry["squish_timer"])
            p_entry["squish_y"] = 1.0 + bounce * 0.18
            p_entry["squish_x"] = 1.0 - bounce * 0.11
        else:
            p_entry["squish_timer"] = 0.0
            cur_sy = p_entry.get("squish_y", 1.0)
            cur_sx = p_entry.get("squish_x", 1.0)
            p_entry["squish_y"] = cur_sy + (1.0 - cur_sy) * min(1.0, dt * 14.0)
            p_entry["squish_x"] = cur_sx + (1.0 - cur_sx) * min(1.0, dt * 14.0)

def update_falling_players(dt):
    for fp in falling_players:
        fp["x"] += fp["vx"] * dt
        fp["y"] += fp["vy"] * dt
        fp["angle"] += 6.0 * dt
        fp["scale"] = max(0.05, fp["scale"] - dt * 1.2)
        fp["life"] -= dt
    falling_players[:] = [fp for fp in falling_players if fp["life"] > 0]

def render_players(surf, current_mess=None, dt=0.0, current_minigame=None):
    if dt > 0.0:
        update_players_animation(dt, current_mess, current_minigame)

    for fp in falling_players:
        c_info = core.get_character(fp["char_idx"])
        if c_info and c_info.get("image"):
            base_img = c_info["image"]
            scaled_w = max(4, int(base_img.get_width() * fp["scale"]))
            scaled_h = max(4, int(base_img.get_height() * fp["scale"]))
            s_img = pygame.transform.scale(base_img, (scaled_w, scaled_h))
            outlined_img = get_outlined_sprite(s_img, fp["color"], black_thickness=2, color_thickness=2)
            rot_img = pygame.transform.rotate(outlined_img, -math.degrees(fp["angle"]))
            surf.blit(rot_img, rot_img.get_rect(center=(int(fp["x"]), int(fp["y"]))))

    for p_entry in player_bodies:
        # render speed boost ghost trails
        char_idx = p_entry.get("char_idx", 0)
        c_info = core.get_character(char_idx)
        color = p_entry["color"]
        scale = p_entry.get("scale", 1.0)

        for tr in p_entry.get("ghost_trail", []):
            ratio = max(0.0, tr["life"] / tr["max_life"])
            alpha = int(140 * ratio)
            if alpha > 0 and c_info:
                g_img = c_info.get("image")
                if g_img:
                    tinted_ghost = get_tinted_ghost_sprite(g_img, color).copy()
                    tinted_ghost.set_alpha(alpha)
                    gw, gh = tinted_ghost.get_size()
                    tr_sx = tr.get("squish_x", 1.0)
                    tr_sy = tr.get("squish_y", 1.0)
                    tw = max(8, int(gw * scale * tr_sx))
                    th = max(8, int(gh * scale * tr_sy))
                    if tw != gw or th != gh:
                        tinted_ghost = pygame.transform.scale(tinted_ghost, (tw, th))
                    surf.blit(tinted_ghost, tinted_ghost.get_rect(center=(int(tr["x"]), int(tr["y"]))))

        if not p_entry["alive"]:
            continue

        body = p_entry["body"]
        pos_x = int(body.position.x)
        pos_y = int(body.position.y)
        radius = p_entry["radius"]
        slot_idx = p_entry["slot_idx"]

        # pixelated ground ellipse drop shadow below the player
        from minigames.common import draw_drop_shadow
        shadow_w = int(radius * 2.3)
        shadow_h = int(radius * 0.95)
        shadow_y = pos_y + int(radius * 0.62)
        draw_drop_shadow(surf, (pos_x, shadow_y), shadow_w, shadow_h, alpha=120, pixel_step=4)

        # hitboxes are invisible

        # single sprite squishing up and down for movement animation
        if c_info:
            base_img = c_info.get("image")
            if base_img:
                outlined_img = get_outlined_sprite(base_img, color, black_thickness=2, color_thickness=2)
                ow, oh = outlined_img.get_size()
                sy = p_entry.get("squish_y", 1.0)
                sx = p_entry.get("squish_x", 1.0)
                portal_scale = 1.0
                if current_mess and hasattr(current_mess, "get_object_scale"):
                    portal_scale = current_mess.get_object_scale(body)
                final_w = max(4, int(ow * scale * sx * portal_scale))
                final_h = max(4, int(oh * scale * sy * portal_scale))
                squished_img = pygame.transform.scale(outlined_img, (final_w, final_h))
                img_rect = squished_img.get_rect(center=(pos_x, pos_y))
                surf.blit(squished_img, img_rect)

        # overhead tag
        tag_str = p_entry.get("tag", f"P{slot_idx + 1}")
        tag_surf = core.font_small.render(tag_str, True, color)
        tag_w = max(76, tag_surf.get_width() + 20)
        tag_bg = pygame.Rect(pos_x - tag_w // 2, pos_y - radius - 36, tag_w, 28)
        pygame.draw.rect(surf, (0, 0, 0, 200), tag_bg)
        pygame.draw.rect(surf, color, tag_bg, width=2)
        surf.blit(tag_surf, tag_surf.get_rect(center=tag_bg.center))
