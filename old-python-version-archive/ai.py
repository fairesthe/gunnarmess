import math
import random

# --------------------
# basic vector steering helpers
# --------------------
def seek(pos, target_pos):
    dx = target_pos[0] - pos[0]
    dy = target_pos[1] - pos[1]
    dist = math.hypot(dx, dy)
    if dist < 0.001:
        return (0.0, 0.0), 0.0
    return (dx / dist, dy / dist), dist

def flee(pos, danger_pos):
    dx = pos[0] - danger_pos[0]
    dy = pos[1] - danger_pos[1]
    dist = math.hypot(dx, dy)
    if dist < 0.001:
        return (0.0, 0.0), 0.0
    return (dx / dist, dy / dist), dist

# --------------------
# modular target and flee steering
# --------------------
def calculate_steering(bot_entry, alive_players, minigame_mod, mess_mod=None):
    body = bot_entry["body"]
    bx, by = body.position.x, body.position.y
    bpos = (bx, by)

    # maintain persistent wander angle and randomized turn bias to prevent clockwise circling
    if "wander_ang" not in bot_entry:
        bot_entry["wander_ang"] = random.uniform(0.0, math.pi * 2)
    if "turn_bias" not in bot_entry:
        bot_entry["turn_bias"] = random.choice([-1.0, 1.0])

    # occasionally flip turn bias so bots do not get stuck in one rotation direction
    if random.random() < 0.12:
        bot_entry["turn_bias"] = -bot_entry["turn_bias"]

    bot_entry["wander_ang"] += random.uniform(-0.6, 0.6) * bot_entry["turn_bias"]

    flee_x = 0.0
    flee_y = 0.0
    danger_level = 0.0

    # evaluate hazards from modular minigame and modular mess
    hazards = []
    if hasattr(minigame_mod, "get_ai_hazards"):
        hazards.extend(minigame_mod.get_ai_hazards())
    if hasattr(mess_mod, "get_ai_hazards"):
        hazards.extend(mess_mod.get_ai_hazards())

    for h in hazards:
        h_type = h.get("type", "point")
        if h_type == "point":
            hx, hy = h["pos"]
            rad = h.get("radius", 260)
            weight_mult = h.get("weight", 2.0)
            d_val = h.get("danger_level", None)
            f_dir, dist = flee(bpos, (hx, hy))
            if dist < rad and dist > 0.001:
                weight = (rad - dist) / rad
                flee_x += f_dir[0] * weight * weight_mult
                flee_y += f_dir[1] * weight * weight_mult
                danger_level = max(danger_level, d_val if d_val is not None else weight)

        elif h_type == "right_edge":
            limit_x = h.get("x", 1400)
            if bx > limit_x:
                weight = min(2.5, (bx - limit_x) / 100.0)
                flee_x -= 1.8 * weight
                # add vertical avoidance away from corners
                if by < 350:
                    flee_y += 0.8
                elif by > 750:
                    flee_y -= 0.8
                danger_level = max(danger_level, 1.2)

        elif h_type == "zone":
            rect = h.get("rect")
            if rect and rect.collidepoint(bx, by):
                escape_dir = h.get("escape_dir", (-1.0, 0.0))
                flee_x += escape_dir[0] * 2.0
                flee_y += escape_dir[1] * 2.0
                danger_level = max(danger_level, 1.5)

    # if in immediate danger flee with full priority
    if danger_level > 0.4:
        mag = math.hypot(flee_x, flee_y)
        if mag > 0.001:
            return (flee_x / mag, flee_y / mag)

    # evaluate target to seek
    seek_x = 0.0
    seek_y = 0.0

    target_pos = None
    if hasattr(minigame_mod, "get_ai_target"):
        target_pos = minigame_mod.get_ai_target(bot_entry, alive_players)

    # default target is an opponent with weighted randomness instead of strictly nearest
    if not target_pos:
        opponents = [other for other in alive_players if other != bot_entry and other.get("alive", False)]
        if opponents:
            # pick random opponent or occasionally roam randomly
            if random.random() < 0.20:
                target_pos = (random.uniform(320.0, 1600.0), random.uniform(220.0, 860.0))
            else:
                target_choice = random.choice(opponents)
                ob = target_choice["body"]
                # add slight offset so bots don't beeline in perfectly straight lines
                offset_x = random.uniform(-40.0, 40.0)
                offset_y = random.uniform(-40.0, 40.0)
                target_pos = (ob.position.x + offset_x, ob.position.y + offset_y)

    if target_pos:
        s_dir, _ = seek(bpos, target_pos)
        seek_x = s_dir[0]
        seek_y = s_dir[1]

    # blend seek with lingering flee nudge and natural jitter
    turn_sign = bot_entry.get("turn_bias", 1.0)
    jitter_x = random.uniform(-0.45, 0.45) + (math.cos(bot_entry.get("wander_ang", 0.0)) * 0.35)
    jitter_y = random.uniform(-0.45, 0.45) + (math.sin(bot_entry.get("wander_ang", 0.0)) * 0.35)

    # if bot is chasing directly away from its current heading, add a lateral dodge rather than slow clockwise circle
    dot_heading = (seek_x * math.cos(body.angle) + seek_y * math.sin(body.angle))
    if dot_heading < -0.3:
        # perpendicular lateral thrust avoids 180-degree deadzone circling
        perp_x = -seek_y * turn_sign * 0.75
        perp_y = seek_x * turn_sign * 0.75
        seek_x += perp_x
        seek_y += perp_y

    final_x = seek_x + flee_x * 0.4 + jitter_x
    final_y = seek_y + flee_y * 0.4 + jitter_y

    f_mag = math.hypot(final_x, final_y)
    if f_mag > 0.001:
        return (final_x / f_mag, final_y / f_mag)

    return (1.0, 0.0)

# --------------------
# bot timer and direction update
# --------------------
def update_bot_ai(bot_entry, alive_players, minigame_mod, dt, mess_mod=None):
    bot_entry["bot_timer"] -= dt
    if bot_entry["bot_timer"] <= 0.0:
        bot_entry["bot_timer"] = random.uniform(0.12, 0.24)
        bot_entry["bot_dir"] = calculate_steering(bot_entry, alive_players, minigame_mod, mess_mod)
    return bot_entry.get("bot_dir", (0.0, 0.0))

# --------------------
# modular bot dash evaluation
# --------------------
def should_bot_dash(bot_entry, alive_players, minigame_mod, mess_mod=None):
    if bot_entry.get("dash_cooldown_timer", 0.0) > 0.0:
        return False

    # 1. check minigame specific hook
    if hasattr(minigame_mod, "should_bot_dash"):
        res = minigame_mod.should_bot_dash(bot_entry, alive_players, mess_mod)
        if res is not None:
            return bool(res)

    # 2. check mess specific hook
    if hasattr(mess_mod, "should_bot_dash"):
        res = mess_mod.should_bot_dash(bot_entry, alive_players, minigame_mod)
        if res is not None:
            return bool(res)

    # 3. general fallback: emergency hazard escape or tactical ram
    body = bot_entry["body"]
    bx, by = body.position.x, body.position.y
    bdir = bot_entry.get("bot_dir", (0.0, 0.0))

    hazards = []
    if hasattr(minigame_mod, "get_ai_hazards"):
        hazards.extend(minigame_mod.get_ai_hazards())
    if hasattr(mess_mod, "get_ai_hazards"):
        hazards.extend(mess_mod.get_ai_hazards())

    for h in hazards:
        if h.get("type") == "point":
            hx, hy = h["pos"]
            dist = math.hypot(bx - hx, by - hy)
            if dist < 230:
                return True

    for other in alive_players:
        if other != bot_entry and other.get("alive", False):
            ox, oy = other["body"].position.x, other["body"].position.y
            dist = math.hypot(ox - bx, oy - by)
            if 80 < dist < 240:
                dx, dy = (ox - bx) / dist, (oy - by) / dist
                if (bdir[0] * dx + bdir[1] * dy) > 0.75:
                    return True

    return False
