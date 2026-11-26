import os
import math
import random
import pygame
import pymunk
import core
from minigames.common import (
    screen_bounds,
    create_screen_stage,
    create_circle_body,
    generate_spread_positions,
    spawn_square_particles
)

# --------------------
# minigame metadata
# --------------------
name = "soccer"
description = "kick the soccer ball into the goal!"
uses_points = True
target_score = 3

# --------------------
# brown soccer particles palette
# --------------------
brown_particles = [
    (138, 78, 36),
    (160, 95, 45),
    (115, 62, 28),
    (180, 110, 52),
    (90, 48, 22)
]

# --------------------
# modular assets
# --------------------
soccer_res_dir = os.path.join(core.res_dir, "minigames", "soccer")

background_img = None
bg_path = os.path.join(soccer_res_dir, "background.png")
if os.path.exists(bg_path):
    raw_bg = pygame.image.load(bg_path)
    background_img = pygame.transform.scale(raw_bg, (core.canvas_width, core.canvas_height))

ball_img = None
b_path = os.path.join(soccer_res_dir, "ball.png")
if os.path.exists(b_path):
    raw_ball = pygame.image.load(b_path)
    ball_surf = pygame.Surface(raw_ball.get_size(), pygame.SRCALPHA)
    ball_surf.blit(raw_ball, (0, 0))
    ball_img = pygame.transform.scale(ball_surf, (84, 84))

goal_img = None
g_path = os.path.join(soccer_res_dir, "goal.png")
if os.path.exists(g_path):
    raw_goal = pygame.image.load(g_path)
    goal_surf = pygame.Surface(raw_goal.get_size(), pygame.SRCALPHA)
    goal_surf.blit(raw_goal, (0, 0))
    # scale proportionally (59x29) 4.5x without stretching -> 265x130
    gw = int(raw_goal.get_width() * 4.5)
    gh = int(raw_goal.get_height() * 4.5)
    goal_img = pygame.transform.scale(goal_surf, (gw, gh))

# --------------------
# soccer bounds matching screen borders
# --------------------
bounds = screen_bounds

# --------------------
# soccer ball and goals state
# --------------------
ball_data = {
    "body": None,
    "shape": None,
    "last_kicker": None,
    "round_time": 0.0,
    "goal_banner_timer": 0.0,
    "goal_banner_max": 2.0,
    "scorer_tag": "",
    "scorer_color": (255, 230, 80),
    "kick_cooldown": 0.0
}

# --------------------
# arena setup
# --------------------
def setup_arena(space):
    ball_data["round_time"] = 0.0
    ball_data["last_kicker"] = None
    ball_data["goal_banner_timer"] = 0.0
    ball_data["kick_cooldown"] = 0.0

    # rectangular screen borders
    walls = create_screen_stage(space, elasticity=0.90, friction=0.25)

    # big soccer ball body
    ball_body, ball_shape = create_circle_body(space, (960, 540), 42, mass=1.8, elasticity=0.92, friction=0.0)
    ball_body.moment = float('inf')
    ball_data["body"] = ball_body
    ball_data["shape"] = ball_shape

    return walls

# --------------------
# dynamic spawn positions across screen
# --------------------
def get_spawn_positions(num_players, avoid_zones=None):
    return generate_spread_positions(num_players, (220, 1700), (180, 900), min_dist=240.0, avoid_zones=avoid_zones)

# --------------------
# helper to get currently active goals based on round timer
# --------------------
def get_active_goals():
    # right goal always active from start
    # at 15s left goal added
    # at 30s top goal added
    # at 45s bottom goal added
    elapsed = ball_data["round_time"]
    slide_dur = 1.0
    goals = []

    # right goal: right edge
    # slide in progress: 1.0 (already on field)
    goals.append({
        "side": "right",
        "progress": 1.0,
        "rect": pygame.Rect(core.canvas_width - 130, 540 - 132, 130, 265),
        "hitbox": pygame.Rect(core.canvas_width - 120, 540 - 120, 120, 240)
    })

    if elapsed >= 15.0:
        prog = min(1.0, max(0.0, (elapsed - 15.0) / slide_dur))
        # left goal
        goals.append({
            "side": "left",
            "progress": prog,
            "rect": pygame.Rect(0, 540 - 132, 130, 265),
            "hitbox": pygame.Rect(0, 540 - 120, 120, 240)
        })

    if elapsed >= 30.0:
        prog = min(1.0, max(0.0, (elapsed - 30.0) / slide_dur))
        # top goal
        goals.append({
            "side": "top",
            "progress": prog,
            "rect": pygame.Rect(960 - 132, 0, 265, 130),
            "hitbox": pygame.Rect(960 - 120, 0, 240, 120)
        })

    if elapsed >= 45.0:
        prog = min(1.0, max(0.0, (elapsed - 45.0) / slide_dur))
        # bottom goal
        goals.append({
            "side": "bottom",
            "progress": prog,
            "rect": pygame.Rect(960 - 132, core.canvas_height - 130, 265, 130),
            "hitbox": pygame.Rect(960 - 120, core.canvas_height - 120, 240, 120)
        })

    return goals

# --------------------
# bot ai steering for soccer
# --------------------
def get_ai_target(bot_entry, alive_players):
    ball_body = ball_data.get("body")
    if not ball_body:
        return (960, 540)

    bx = ball_body.position.x
    by = ball_body.position.y
    px = bot_entry["body"].position.x
    py = bot_entry["body"].position.y

    active_goals = get_active_goals()
    if not active_goals:
        return (bx, by)

    # find nearest active goal to drive ball towards
    best_goal = min(active_goals, key=lambda g: math.hypot(g["hitbox"].centerx - bx, g["hitbox"].centery - by))
    gx = best_goal["hitbox"].centerx
    gy = best_goal["hitbox"].centery

    dx = gx - bx
    dy = gy - by
    d = max(1.0, math.hypot(dx, dy))
    dir_x = dx / d
    dir_y = dy / d

    # target position behind the ball relative to goal direction
    behind_x = bx - dir_x * 85.0
    behind_y = by - dir_y * 85.0

    return (behind_x, behind_y)

def should_bot_dash(bot_entry, alive_players, mess_mod=None):
    ball_body = ball_data.get("body")
    if not ball_body:
        return False

    bx, by = ball_body.position.x, ball_body.position.y
    px, py = bot_entry["body"].position.x, bot_entry["body"].position.y
    dist = math.hypot(bx - px, by - py)

    if dist < 220:
        return True
    return False

# --------------------
# player out of bounds safety check
# --------------------
def check_out_of_bounds(p_entry):
    body = p_entry["body"]
    px = body.position.x
    py = body.position.y
    if px < -40 or px > (core.canvas_width + 40) or py < -40 or py > (core.canvas_height + 40):
        return True, (960.0, 540.0)
    return False, None

# --------------------
# minigame update
# --------------------
def update(dt, player_bodies, player_kill=None, award_point=None, food_particles=None, **kwargs):
    ball_body = ball_data.get("body")
    if not ball_body:
        return

    ball_data["round_time"] += dt

    if ball_data["goal_banner_timer"] > 0:
        ball_data["goal_banner_timer"] = max(0.0, ball_data["goal_banner_timer"] - dt)

    if ball_data["kick_cooldown"] > 0:
        ball_data["kick_cooldown"] = max(0.0, ball_data["kick_cooldown"] - dt)

    ball_body.velocity *= (0.985 ** (dt * 60))
    ball_body.angle += (ball_body.velocity.x * 0.0035 + ball_body.velocity.y * 0.002) * (dt * 60)
    ball_body.angular_velocity = 0.0

    spd = math.hypot(ball_body.velocity.x, ball_body.velocity.y)
    max_spd = 1650.0
    if spd > max_spd:
        scale = max_spd / spd
        ball_body.velocity = (ball_body.velocity.x * scale, ball_body.velocity.y * scale)

    bx = ball_body.position.x
    by = ball_body.position.y

    # boundary safety recovery
    if bx < 10 or bx > (core.canvas_width - 10) or by < 10 or by > (core.canvas_height - 10):
        ball_body.position = (960, 540)
        ball_body.velocity = (0, 0)
        bx, by = 960, 540

    # kick detection against alive players
    for p in player_bodies:
        if not p.get("alive"):
            continue
        pbody = p["body"]
        dist = math.hypot(bx - pbody.position.x, by - pbody.position.y)
        touch_dist = p["radius"] + 42 + 4

        if dist < touch_dist:
            ball_data["last_kicker"] = p["slot_idx"]
            if ball_data["kick_cooldown"] <= 0:
                ball_data["kick_cooldown"] = 0.12
                dx = bx - pbody.position.x
                dy = by - pbody.position.y
                d = math.hypot(dx, dy)
                if d < 0.001:
                    nx, ny = 1.0, 0.0
                else:
                    nx, ny = dx / d, dy / d

                pspeed = math.hypot(pbody.velocity.x, pbody.velocity.y)
                kick_strength = max(780.0, pspeed * 2.2 + 520.0)
                ball_body.apply_impulse_at_world_point((nx * kick_strength, ny * kick_strength), ball_body.position)

                import sound
                sound.play("smack", volume=0.85)

                if food_particles is not None:
                    kick_colors = brown_particles + [p["color"]]
                    spawn_square_particles(food_particles, (bx, by), kick_colors, count=10, speed_range=(90, 280), life=0.35)

    # check ball entering any active goal hitbox
    active_goals = get_active_goals()
    scored = False

    for g in active_goals:
        hb = g["hitbox"]
        if hb.collidepoint(bx, by):
            scored = True
            break

    if scored:
        scorer_slot = ball_data["last_kicker"]
        if scorer_slot is None:
            alive = [p for p in player_bodies if p.get("alive")]
            if alive:
                nearest_p = min(alive, key=lambda p: math.hypot(p["body"].position.x - bx, p["body"].position.y - by))
                scorer_slot = nearest_p["slot_idx"]

        scorer_player = next((p for p in player_bodies if p["slot_idx"] == scorer_slot), None)
        if scorer_player:
            ball_data["scorer_tag"] = scorer_player.get("tag", "P1")
            ball_data["scorer_color"] = scorer_player.get("color", (255, 230, 80))

        import sound
        sound.play("goal_buzzer", volume=0.90)

        if callable(award_point) and scorer_slot is not None:
            award_point(scorer_slot)

        ball_data["goal_banner_timer"] = ball_data["goal_banner_max"]

        if food_particles is not None:
            goal_colors = brown_particles + [ball_data["scorer_color"]]
            spawn_square_particles(food_particles, (bx, by), goal_colors, count=55, speed_range=(140, 650), life=0.85)

        # respawn ball at screen center after goal
        ball_body.position = (960, 540)
        ball_body.velocity = (0, 0)
        ball_body.angular_velocity = 0.0
        ball_data["last_kicker"] = None

# --------------------
# win condition
# --------------------
def check_winner(minigame_scores, player_bodies):
    for slot, pts in minigame_scores.items():
        if pts >= target_score:
            return slot

    alive = [p for p in player_bodies if p.get("alive")]
    if len(alive) == 1 and len(player_bodies) > 1:
        return alive[0]["slot_idx"]

    return None

# --------------------
# pitch background rendering
# --------------------
def render_background(surf):
    if background_img:
        surf.blit(background_img, (0, 0))
    else:
        surf.fill((36, 128, 54))

    # render all currently active goals sliding in along screen borders
    active_goals = get_active_goals()
    for g in active_goals:
        side = g["side"]
        gr = g["rect"]
        prog = g.get("progress", 1.0)
        # ease out slide ratio
        ratio = 1.0 - (1.0 - prog) * (1.0 - prog)

        if goal_img:
            gw = goal_img.get_width()
            gh = goal_img.get_height()

            if side == "right":
                rot_g = pygame.transform.rotate(goal_img, 90)
                # slides in from right
                final_x = core.canvas_width
                start_x = core.canvas_width + rot_g.get_width()
                cur_x = int(start_x + (final_x - start_x) * ratio)
                surf.blit(rot_g, rot_g.get_rect(midright=(cur_x, 540)))
            elif side == "left":
                rot_g = pygame.transform.rotate(goal_img, -90)
                # slides in from left
                final_x = 0
                start_x = -rot_g.get_width()
                cur_x = int(start_x + (final_x - start_x) * ratio)
                surf.blit(rot_g, rot_g.get_rect(midleft=(cur_x, 540)))
            elif side == "top":
                rot_g = pygame.transform.flip(goal_img, False, True)
                # slides in from top
                final_y = 0
                start_y = -rot_g.get_height()
                cur_y = int(start_y + (final_y - start_y) * ratio)
                surf.blit(rot_g, rot_g.get_rect(midtop=(960, cur_y)))
            elif side == "bottom":
                rot_g = goal_img
                # slides in from bottom
                final_y = core.canvas_height
                start_y = core.canvas_height + rot_g.get_height()
                cur_y = int(start_y + (final_y - start_y) * ratio)
                surf.blit(rot_g, rot_g.get_rect(midbottom=(960, cur_y)))
        else:
            pygame.draw.rect(surf, (240, 240, 245), gr)
            pygame.draw.rect(surf, (40, 40, 50), gr, 4)

# --------------------
# foreground entities and goal celebration
# --------------------
def render_foreground(surf):
    ball_body = ball_data.get("body")
    if not ball_body:
        return

    bx = int(ball_body.position.x)
    by = int(ball_body.position.y)

    # ball shadow
    shadow_surf = pygame.Surface((84, 38), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow_surf, (10, 14, 18, 110), (0, 0, 84, 38))
    surf.blit(shadow_surf, (bx - 42, by + 24))

    # crisp soccer ball sprite with physical rotation
    import game
    cur_mess = getattr(game, "current_mess", None)
    b_scale = 1.0
    if cur_mess and hasattr(cur_mess, "get_object_scale"):
        b_scale = cur_mess.get_object_scale(ball_body)

    if ball_img:
        ang = -math.degrees(ball_body.angle)
        scaled_ball = ball_img
        if b_scale != 1.0:
            bw = max(4, int(ball_img.get_width() * b_scale))
            bh = max(4, int(ball_img.get_height() * b_scale))
            scaled_ball = pygame.transform.scale(ball_img, (bw, bh))
        rot_ball = pygame.transform.rotate(scaled_ball, ang)
        surf.blit(rot_ball, rot_ball.get_rect(center=(bx, by)))
    else:
        rad = max(2, int(42 * b_scale))
        pygame.draw.circle(surf, (245, 245, 245), (bx, by), rad)
        pygame.draw.circle(surf, (20, 20, 20), (bx, by), rad, width=max(1, int(4 * b_scale)))

    # sliding goal celebration banner across the screen without rounded corners
    if ball_data["goal_banner_timer"] > 0:
        total_time = ball_data["goal_banner_max"]
        elapsed = total_time - ball_data["goal_banner_timer"]
        progress = elapsed / total_time

        banner_w = 640
        banner_h = 110
        start_x = -banner_w // 2
        end_x = core.canvas_width + banner_w // 2

        if progress < 0.25:
            ratio = progress / 0.25
            cur_x = start_x + (core.canvas_width * 0.45 - start_x) * (ratio ** 2)
        elif progress < 0.75:
            ratio = (progress - 0.25) / 0.50
            cur_x = core.canvas_width * 0.45 + (core.canvas_width * 0.55 - core.canvas_width * 0.45) * ratio
        else:
            ratio = (progress - 0.75) / 0.25
            cur_x = core.canvas_width * 0.55 + (end_x - core.canvas_width * 0.55) * (ratio ** 2)

        banner_surf = pygame.Surface((banner_w, banner_h), pygame.SRCALPHA)
        banner_surf.fill((14, 18, 24, 225))
        pygame.draw.rect(banner_surf, ball_data["scorer_color"], (0, 0, banner_w, banner_h), width=5)

        txt_str = f"GOOOAAL! {ball_data['scorer_tag']}"
        txt = core.font_title.render(txt_str, True, (255, 240, 50))
        txt_rect = txt.get_rect(center=(banner_w // 2, banner_h // 2))
        banner_surf.blit(txt, txt_rect)

        surf.blit(banner_surf, banner_surf.get_rect(center=(int(cur_x), 320)))
