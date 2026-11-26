import math
import random
import pygame

# --------------------
# global particle lists and shake state
# --------------------
food_particles = []
skid_marks = []

# pre-allocated particle pools to avoid heap churn
food_pool = []
skid_pool = []
max_pool_size = 300

shake_timer = 0.0
shake_magnitude = 0.0
shake_duration = 0.0

# --------------------
# screen shake controls
# --------------------
def trigger_screen_shake(magnitude=18.0, duration=0.32):
    global shake_timer, shake_magnitude, shake_duration
    shake_magnitude = max(shake_magnitude, magnitude)
    shake_duration = max(shake_duration, duration)
    shake_timer = shake_duration

def get_shake_offset(dt):
    global shake_timer, shake_magnitude
    if shake_timer <= 0.0:
        shake_magnitude = 0.0
        return 0, 0

    shake_timer -= dt
    ratio = max(0.0, shake_timer / max(0.001, shake_duration))
    curr_mag = shake_magnitude * (ratio ** 1.5)
    ox = int(random.uniform(-curr_mag, curr_mag))
    oy = int(random.uniform(-curr_mag, curr_mag))
    return ox, oy

def clear_particles():
    global shake_timer, shake_magnitude, shake_duration
    if len(food_pool) < max_pool_size:
        food_pool.extend(food_particles[:max_pool_size - len(food_pool)])
    if len(skid_pool) < max_pool_size:
        skid_pool.extend(skid_marks[:max_pool_size - len(skid_pool)])
    food_particles.clear()
    skid_marks.clear()
    shake_timer = 0.0
    shake_magnitude = 0.0
    shake_duration = 0.0

# --------------------
# particle update
# --------------------
def update_particles(dt):
    alive_skids = []
    for s in skid_marks:
        s["life"] -= dt
        if s["life"] > 0:
            alive_skids.append(s)
        elif len(skid_pool) < max_pool_size:
            skid_pool.append(s)
    skid_marks[:] = alive_skids

    alive_food = []
    decay = 0.90 ** (dt * 60)
    for p in food_particles:
        p["x"] += p["vx"] * dt
        p["y"] += p["vy"] * dt
        p["vx"] *= decay
        p["vy"] *= decay
        p["life"] -= dt
        if p["life"] > 0:
            alive_food.append(p)
        elif len(food_pool) < max_pool_size:
            food_pool.append(p)
    food_particles[:] = alive_food

# --------------------
# particle rendering
# --------------------
def render_particles(surf):
    for s in skid_marks:
        alpha = int(140 * (s["life"] / s["max_life"]))
        if alpha > 0:
            sz = max(2, int(s["radius"] * 2))
            skid_surf = pygame.Surface((sz, sz), pygame.SRCALPHA)
            col = (s["color"][0], s["color"][1], s["color"][2], alpha)
            skid_surf.fill(col)
            surf.blit(skid_surf, (int(s["x"] - sz // 2), int(s["y"] - sz // 2)))

    for p in food_particles:
        ratio = p["life"] / p["max_life"]
        cur_sz = max(2, int(p["radius"] * 2 * ratio))
        rect = pygame.Rect(int(p["x"] - cur_sz // 2), int(p["y"] - cur_sz // 2), cur_sz, cur_sz)
        pygame.draw.rect(surf, p["color"], rect)
