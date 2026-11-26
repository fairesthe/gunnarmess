import math
import random
import pygame
import pymunk
import core

# --------------------
# minigame metadata
# --------------------
name = "edge push"
description = "push everyone off the open right edge!"

# --------------------
# arena boundaries and geometry
# --------------------
# stage 1 = full arena (wait 10s)
# transition slower to stage 2 = 1/3 arena (wait 10s)
# transition slower to stage 3 = 1/10 arena
initial_right = 1600.0
stage2_right = 620.0
stage3_right = 280.0
transition_speed = 65.0
stage1_wait = 10.0
stage2_wait = 10.0

bounds = {
    "left": 140,
    "top": 120,
    "right": initial_right,
    "bottom": 960,
    "corner_cut": 90
}

arena_space = None
top_wall = None
bottom_wall = None
round_timer = 0.0
stage2_timer = 0.0

def setup_arena(space):
    global arena_space, top_wall, bottom_wall, round_timer, stage2_timer
    arena_space = space
    round_timer = 0.0
    stage2_timer = 0.0
    bounds["right"] = initial_right

    l = bounds["left"]
    t = bounds["top"]
    r = bounds["right"]
    b = bounds["bottom"]
    cut = bounds["corner_cut"]

    top_wall = pymunk.Segment(space.static_body, (l + cut, t), (r, t), 12)
    top_wall.elasticity = 0.92
    top_wall.friction = 0.32
    space.add(top_wall)

    bottom_wall = pymunk.Segment(space.static_body, (l + cut, b), (r, b), 12)
    bottom_wall.elasticity = 0.92
    bottom_wall.friction = 0.32
    space.add(bottom_wall)

    # walls on left, top-left bevel, and bottom-left bevel
    segments = [
        ((l, t + cut), (l + cut, t)),
        ((l, t + cut), (l, b - cut)),
        ((l, b - cut), (l + cut, b))
    ]

    for p1, p2 in segments:
        w = pymunk.Segment(space.static_body, p1, p2, 12)
        w.elasticity = 0.92
        w.friction = 0.32
        space.add(w)

# --------------------
# arena shrink update
# --------------------
def update(dt, player_bodies, food_particles=None, **kwargs):
    global round_timer, stage2_timer
    round_timer += dt

    # boundary shrink stages:
    # stage 1: full arena for stage1_wait (10 sec)
    # transition slower to stage 2 (1/3 of playfield)
    # stage 2: wait stage2_wait (10 sec)
    # transition slower to stage 3 (1/10 of playfield)
    old_right = bounds["right"]

    if round_timer < stage1_wait:
        pass
    elif bounds["right"] > stage2_right:
        bounds["right"] = max(stage2_right, bounds["right"] - transition_speed * dt)
    elif stage2_timer < stage2_wait:
        stage2_timer += dt
    elif bounds["right"] > stage3_right:
        bounds["right"] = max(stage3_right, bounds["right"] - transition_speed * dt)

    if bounds["right"] != old_right:
        r = bounds["right"]
        l = bounds["left"]
        t = bounds["top"]
        b = bounds["bottom"]
        cut = bounds["corner_cut"]

        if top_wall and bottom_wall and arena_space:
            top_wall.unsafe_set_endpoints((l + cut, t), (r, t))
            bottom_wall.unsafe_set_endpoints((l + cut, b), (r, b))
            arena_space.reindex_shapes_for_body(arena_space.static_body)

        # crumbling floor particles as the edge collapses into the void
        if food_particles is not None and random.random() < 0.40:
            cy = random.uniform(t + 20, b - 20)
            food_particles.append({
                "x": r,
                "y": cy,
                "vx": random.uniform(25, 95),
                "vy": random.uniform(-45, 45),
                "color": random.choice([(70, 75, 85), (235, 75, 75), (245, 195, 55)]),
                "radius": random.uniform(3.0, 7.5),
                "life": 0.45,
                "max_life": 0.45
            })

# --------------------
# falling check
# --------------------
def is_falling(p_entry):
    return p_entry["body"].position.x > bounds["right"]

# --------------------
# elimination condition
# --------------------
def check_elimination(p_entry):
    # player fell past the open right boundary drop off
    return p_entry["body"].position.x > bounds["right"] + 30

# --------------------
# player out of bounds safety check
# --------------------
def check_out_of_bounds(p_entry):
    body = p_entry["body"]
    px = body.position.x
    py = body.position.y
    l = bounds["left"]
    t = bounds["top"]
    b = bounds["bottom"]

    # if player somehow clipped out of top, left, or bottom walls, teleport back
    if px < (l - 50) or py < (t - 50) or py > (b + 50):
        return True, (800.0, 540.0)
    return False, None

# --------------------
# strategic bot dash hook for arena
# --------------------
def should_bot_dash(bot_entry, alive_players, mess_mod=None):
    body = bot_entry["body"]
    px = body.position.x
    py = body.position.y
    bdir = bot_entry.get("bot_dir", (1.0, 0.0))
    r = bounds["right"]

    # defensive dash: bot is dangerously close to moving open right edge and fleeing left
    if px > (r - 260) and bdir[0] < -0.3:
        return True

    # offensive dash: opponent is between bot and right edge, knock them off
    for other in alive_players:
        if other != bot_entry and other.get("alive", False):
            ox = other["body"].position.x
            oy = other["body"].position.y
            dist = math.hypot(ox - px, oy - py)
            if ox > px and 60 < dist < 240:
                dx = (ox - px) / dist
                dy = (oy - py) / dist
                if dx > 0.4 and (bdir[0] * dx + bdir[1] * dy) > 0.70:
                    return True

    return False

# --------------------
# modular ai target and flee hints
# --------------------
def get_ai_hazards():
    # right edge drop off is a dangerous hazard zone that moves inward
    return [
        {"type": "right_edge", "x": bounds["right"] - 220}
    ]

# --------------------
# arena background rendering
# --------------------
def render_background(surf):
    l = bounds["left"]
    t = bounds["top"]
    r = int(bounds["right"])
    b = bounds["bottom"]
    cut = bounds["corner_cut"]

    arena_poly = [
        (l + cut, t),
        (r, t),
        (r, b),
        (l + cut, b),
        (l, b - cut),
        (l, t + cut)
    ]

    # floor plate
    pygame.draw.polygon(surf, core.card_bg, arena_poly)

    # hazard striping on open right edge
    stripe_h = 32
    for sy in range(t, b, stripe_h * 2):
        stripe_rect = pygame.Rect(r - 24, sy, 24, stripe_h)
        pygame.draw.rect(surf, (235, 75, 75), stripe_rect)
    pygame.draw.line(surf, (245, 195, 55), (r, t), (r, b), 6)

    # solid bumper walls on left, top, bottom
    wall_poly = [
        (r, t),
        (l + cut, t),
        (l, t + cut),
        (l, b - cut),
        (l + cut, b),
        (r, b)
    ]
    pygame.draw.lines(surf, core.btn_active, False, wall_poly, 8)
    pygame.draw.lines(surf, core.card_border, False, wall_poly, 2)
