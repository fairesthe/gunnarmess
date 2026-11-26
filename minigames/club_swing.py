import os
import math
import random
import pygame
import pymunk
import core
from minigames.common import (
    screen_bounds,
    create_walled_arena,
    generate_spread_positions,
    spawn_square_particles,
    spawn_arena_crates,
    update_crates_physics,
    render_arena_crates
)

# --------------------
# minigame metadata
# --------------------
name = "club swing"
description = "swing your spiked ball and chain into rivals!"

# --------------------
# modular assets
# --------------------
club_res_dir = os.path.join(core.res_dir, "minigames", "club_swing")
bg_img = None
spike_img = None
chain_img = None

bg_path = os.path.join(club_res_dir, "background.png")
if os.path.exists(bg_path):
    raw_bg = pygame.image.load(bg_path)
    bg_img = pygame.transform.scale(raw_bg, (core.canvas_width, core.canvas_height))

spike_path = os.path.join(club_res_dir, "spike.png")
if os.path.exists(spike_path):
    raw_spike = pygame.image.load(spike_path)
    s_surf = pygame.Surface(raw_spike.get_size(), pygame.SRCALPHA)
    s_surf.blit(raw_spike, (0, 0))
    # scale crisp 32x32 spike ball up to 74x74
    spike_img = pygame.transform.scale(s_surf, (74, 74))

chain_path = os.path.join(club_res_dir, "chain_link.png")
if os.path.exists(chain_path):
    raw_chain = pygame.image.load(chain_path)
    c_surf = pygame.Surface(raw_chain.get_size(), pygame.SRCALPHA)
    c_surf.blit(raw_chain, (0, 0))
    # scale 32x32 chain link to 24x24
    chain_img = pygame.transform.scale(c_surf, (24, 24))

bounds = screen_bounds

# --------------------
# round state
# --------------------
club_data = {
    "round_time": 0.0,
    "clubs": {},
    "dropped_clubs": [],
    "crates": [],
    "walls": [],
    "sparks": []
}

# --------------------
# arena setup
# --------------------
def setup_arena(space):
    club_data["round_time"] = 0.0
    club_data["clubs"].clear()
    club_data["dropped_clubs"].clear()
    club_data["sparks"].clear()

    # clean previous walls and crates
    for w in club_data.get("walls", []):
        try:
            space.remove(w)
        except Exception:
            pass

    for c in club_data.get("crates", []):
        try:
            space.remove(c["body"], c["shape"])
        except Exception:
            pass

    # octagonal arena walls
    club_data["walls"] = create_walled_arena(space, bounds, corner_cut=90, wall_thickness=12, elasticity=0.92, friction=0.20)

    # scatter a few pushable crates for tactical obstacle cover
    club_data["crates"] = spawn_arena_crates(space, count=6, res_dir=core.res_dir)

# --------------------
# spawn positions
# --------------------
def get_spawn_positions(num_players, avoid_zones=None):
    min_x, max_x = 420.0, 1500.0
    min_y, max_y = 260.0, 820.0
    return generate_spread_positions(num_players, (min_x, max_x), (min_y, max_y), min_dist=300.0, avoid_zones=avoid_zones)

# --------------------
# attach club and chain to player body
# --------------------
def ensure_player_club(space, p_entry):
    slot = p_entry["slot_idx"]
    if slot in club_data["clubs"]:
        return

    p_body = p_entry["body"]
    px, py = p_body.position.x, p_body.position.y

    ball_radius = 36.0
    ball_mass = 2.4
    moment = pymunk.moment_for_circle(ball_mass, 0, ball_radius)
    ball_body = pymunk.Body(ball_mass, moment)

    # chain segments count and spacing (shorter total length with closer links)
    num_links = 6
    segment_dist = 20.0
    chain_radius = 8.0
    link_mass = 0.22

    offset_ang = random.uniform(0, math.pi * 2)
    dir_x = math.cos(offset_ang)
    dir_y = math.sin(offset_ang)

    chain_links = []
    prev_body = p_body

    # create physical chain links that can fold, roll, and compress
    for i in range(num_links):
        lx = px + dir_x * (segment_dist * (i + 1))
        ly = py + dir_y * (segment_dist * (i + 1))

        l_moment = pymunk.moment_for_circle(link_mass, 0, chain_radius)
        l_body = pymunk.Body(link_mass, l_moment)
        l_body.position = (lx, ly)

        l_shape = pymunk.Circle(l_body, chain_radius)
        l_shape.elasticity = 0.40
        l_shape.friction = 0.60
        # mark shape as chain link so collision sound callbacks ignore it
        l_shape.is_chain_link = True
        # filter out collision between chain and player
        l_shape.filter = pymunk.ShapeFilter(group=100 + slot)

        # slide joint allows chain to compress to 0 distance and roll freely
        joint = pymunk.SlideJoint(prev_body, l_body, (0, 0), (0, 0), 0.0, segment_dist)
        space.add(l_body, l_shape, joint)

        chain_links.append({
            "body": l_body,
            "shape": l_shape,
            "joint": joint
        })
        prev_body = l_body

    # position spiked ball at end of chain
    ball_x = px + dir_x * (segment_dist * (num_links + 1))
    ball_y = py + dir_y * (segment_dist * (num_links + 1))
    ball_body.position = (ball_x, ball_y)

    ball_shape = pymunk.Circle(ball_body, ball_radius)
    ball_shape.elasticity = 0.90
    ball_shape.friction = 0.25
    ball_shape.filter = pymunk.ShapeFilter(group=100 + slot)

    # connect final chain link to spiked ball
    end_joint = pymunk.SlideJoint(prev_body, ball_body, (0, 0), (0, 0), 0.0, segment_dist + 4.0)
    space.add(ball_body, ball_shape, end_joint)

    club_data["clubs"][slot] = {
        "body": ball_body,
        "shape": ball_shape,
        "end_joint": end_joint,
        "chain_links": chain_links,
        "radius": ball_radius,
        "owner_slot": slot,
        "owner_tag": p_entry.get("tag", f"P{slot + 1}"),
        "p_entry": p_entry,
        "spin_angle": 0.0
    }

# --------------------
# minigame update
# --------------------
def update(dt, player_bodies, player_kill=None, award_point=None, food_particles=None, **kwargs):
    club_data["round_time"] += dt
    space = None
    if player_bodies:
        space = player_bodies[0]["body"].space

    if space:
        # ensure each alive player has their club attached
        for p in player_bodies:
            if p.get("alive"):
                ensure_player_club(space, p)

    # update crates
    update_crates_physics(club_data.get("crates", []), dt)

    # when a player dies, detach their first chain joint from the dead player body
    # and leave the entire ball and chain as a free physics object in the arena
    alive_slots = {p["slot_idx"] for p in player_bodies if p.get("alive")}
    removed_slots = []
    for slot, club in list(club_data["clubs"].items()):
        if slot not in alive_slots:
            removed_slots.append(slot)
            chain_links = club.get("chain_links", [])
            if chain_links and space:
                # detach joint connecting player to first link before player body is removed
                first_joint = chain_links[0].get("joint")
                if first_joint:
                    try:
                        space.remove(first_joint)
                    except Exception:
                        pass
                chain_links[0]["joint"] = None
            elif club.get("end_joint") and space and not chain_links:
                try:
                    space.remove(club["end_joint"])
                except Exception:
                    pass
                club["end_joint"] = None

            # reset shape filters so dropped chains and balls collide naturally with everyone
            club["shape"].filter = pymunk.ShapeFilter()
            # clamp ball velocity upon drop to prevent impulse explosions
            b_vx, b_vy = club["body"].velocity.x, club["body"].velocity.y
            b_spd = math.hypot(b_vx, b_vy)
            if b_spd > 450.0:
                club["body"].velocity = (b_vx / b_spd * 450.0, b_vy / b_spd * 450.0)

            for link in chain_links:
                link["shape"].filter = pymunk.ShapeFilter()
                lvx, lvy = link["body"].velocity.x, link["body"].velocity.y
                lspd = math.hypot(lvx, lvy)
                if lspd > 400.0:
                    link["body"].velocity = (lvx / lspd * 400.0, lvy / lspd * 400.0)

            # move into dropped clubs pool so it stays in the arena
            # keep owner slot and tag intact so kills from orphaned balls retain credit
            club_data["dropped_clubs"].append(club)

    for slot in removed_slots:
        del club_data["clubs"][slot]

    # natural friction damping for dropped chains and spike balls
    for club in club_data["dropped_clubs"]:
        cb = club["body"]
        cb.velocity *= (0.97 ** (dt * 60))
        cb.angular_velocity *= (0.95 ** (dt * 60))
        for link in club.get("chain_links", []):
            link["body"].velocity *= (0.96 ** (dt * 60))

    # rotate spike balls
    for club in list(club_data["clubs"].values()) + club_data["dropped_clubs"]:
        b_spd = math.hypot(club["body"].velocity.x, club["body"].velocity.y)
        club["spin_angle"] += dt * (120.0 + min(600.0, b_spd * 1.5))

    # update spark effects
    alive_sparks = []
    for sp in club_data["sparks"]:
        sp["life"] -= dt
        if sp["life"] > 0:
            sp["x"] += sp["vx"] * dt
            sp["y"] += sp["vy"] * dt
            alive_sparks.append(sp)
    club_data["sparks"] = alive_sparks

    # check spiked ball lethal collisions (both swinging clubs and dropped live spiked balls)
    import sound
    all_active_balls = list(club_data["clubs"].values()) + club_data["dropped_clubs"]

    for club in all_active_balls:
        slot = club.get("owner_slot")
        owner_tag = club.get("owner_tag")
        bb = club["body"]
        bx, by = bb.position.x, bb.position.y
        b_speed = math.hypot(bb.velocity.x, bb.velocity.y)
        b_rad = club["radius"]
        is_dropped = (club in club_data["dropped_clubs"])

        # dropped balls require a minimum lethal speed or direct impact
        if is_dropped and b_speed < 110.0:
            continue

        for victim in player_bodies:
            if not victim.get("alive"):
                continue
            # player cannot kill themselves with their own attached ball
            if not is_dropped and slot is not None and victim["slot_idx"] == slot:
                continue

            vb = victim["body"]
            vx, vy = vb.position.x, vb.position.y
            dist = math.hypot(vx - bx, vy - by)
            lethal_dist = b_rad + victim["radius"]

            if dist < lethal_dist:
                # impact kill
                sound.play("smack", volume=0.85)
                sound.play("explosion", volume=0.70)

                # spawn sparks and blood splat
                col = victim.get("sprite_color", (255, 60, 60))
                spawn_square_particles(food_particles, (vx, vy), col, count=28, speed_range=(120, 480), life=0.55)

                if callable(player_kill):
                    # identify owner tag for kill toast (checking current player entry or saved owner_tag)
                    owner_player = next((p for p in player_bodies if p.get("slot_idx") == slot), None)
                    resolved_tag = owner_player.get("tag") if owner_player else owner_tag
                    if resolved_tag:
                        how_msg = f"by {resolved_tag}'s spike ball"
                    else:
                        how_msg = "by a spike ball"
                    player_kill(victim, how=how_msg)
                else:
                    victim["alive"] = False

                if slot is not None and callable(award_point):
                    award_point(slot, 1)

# --------------------
# bot ai steering & dash hook
# --------------------
def get_ai_target(bot_entry, alive_players):
    body = bot_entry["body"]
    bx, by = body.position.x, body.position.y
    slot = bot_entry["slot_idx"]

    # dodge nearby enemy spike balls
    for other_slot, club in club_data["clubs"].items():
        if other_slot != slot:
            cb = club["body"]
            dist = math.hypot(bx - cb.position.x, by - cb.position.y)
            if dist < 180.0 and dist > 0.001:
                dx = (bx - cb.position.x) / dist
                dy = (by - cb.position.y) / dist
                return (bx + dx * 260.0, by + dy * 260.0)

    # find opponent to swing ball into
    rivals = [p for p in alive_players if p != bot_entry and p.get("alive")]
    if not rivals:
        return (960.0, 540.0)

    nearest = min(rivals, key=lambda p: math.hypot(p["body"].position.x - bx, p["body"].position.y - by))
    nx, ny = nearest["body"].position.x, nearest["body"].position.y

    # state machine for club swinging tactics: circle, charge, or retreat
    bot_timer = bot_entry.get("club_ai_timer", 0.0)
    bot_mode = bot_entry.get("club_ai_mode", "circle")
    bot_timer -= 0.016

    if bot_timer <= 0.0:
        # roll random tactic with randomized duration to break deadlocks
        modes = ["circle", "charge", "feint", "retreat"]
        weights = [0.40, 0.35, 0.15, 0.10]
        bot_mode = random.choices(modes, weights=weights)[0]
        bot_timer = random.uniform(0.6, 1.4)
        bot_entry["club_ai_mode"] = bot_mode
        bot_entry["club_ai_timer"] = bot_timer
        if random.random() < 0.4:
            bot_entry["bot_turn_dir"] = -bot_entry.get("bot_turn_dir", 1.0)

    turn_dir = bot_entry.get("bot_turn_dir", 1.0)
    dx = nx - bx
    dy = ny - by
    dist = max(1.0, math.hypot(dx, dy))
    dir_x = dx / dist
    dir_y = dy / dist
    perp_x = -dir_y * turn_dir
    perp_y = dir_x * turn_dir

    if bot_mode == "charge":
        # aggressively charge straight at opponent to whip ball forward
        return (nx + dir_x * 120.0, ny + dir_y * 120.0)
    elif bot_mode == "retreat":
        # back up to lure enemy into ball path
        return (bx - dir_x * 240.0 + perp_x * 100.0, by - dir_y * 240.0 + perp_y * 100.0)
    elif bot_mode == "feint":
        # sudden sharp cut sideways
        return (bx + perp_x * 320.0 - dir_x * 80.0, by + perp_y * 320.0 - dir_y * 80.0)
    else:
        # dynamic spiral orbit
        ideal_dist = 220.0
        radial = (dist - ideal_dist) / max(1.0, ideal_dist)
        target_x = bx + dir_x * radial * 200.0 + perp_x * 240.0
        target_y = by + dir_y * radial * 200.0 + perp_y * 240.0
        return (target_x, target_y)

def should_bot_dash(bot_entry, alive_players, mess_mod=None):
    slot = bot_entry["slot_idx"]
    club = club_data["clubs"].get(slot)
    if not club:
        return False

    # dash to whip ball when moving fast towards an enemy
    cb = club["body"]
    for other in alive_players:
        if other != bot_entry and other.get("alive"):
            ox, oy = other["body"].position.x, other["body"].position.y
            dist = math.hypot(ox - cb.position.x, oy - cb.position.y)
            if 60.0 < dist < 190.0:
                return True
    return False

# --------------------
# rendering
# --------------------
def render_background(surf):
    if bg_img:
        surf.blit(bg_img, (0, 0))
    else:
        surf.fill((16, 16, 20))
        # fallback octagon if no background image
        l = bounds["left"]
        t = bounds["top"]
        r = bounds["right"]
        b = bounds["bottom"]
        cut = bounds["corner_cut"]
        arena_pts = [
            (l + cut, t), (r - cut, t),
            (r, t + cut), (r, b - cut),
            (r - cut, b), (l + cut, b),
            (l, b - cut), (l, t + cut)
        ]
        pygame.draw.polygon(surf, (28, 30, 36), arena_pts)
        pygame.draw.polygon(surf, (65, 70, 85), arena_pts, width=5)

    # render crates
    render_arena_crates(surf, club_data.get("crates", []))

def render_foreground(surf):
    import game
    cur_mess = getattr(game, "current_mess", None)

    all_clubs = list(club_data["clubs"].values()) + club_data.get("dropped_clubs", [])

    # render chains and spiked balls
    for club in all_clubs:
        b_body = club["body"]
        bx, by = int(b_body.position.x), int(b_body.position.y)

        p_entry = club.get("p_entry")
        is_attached = p_entry and p_entry.get("alive") and (club.get("owner_slot") is not None)

        chain_links = club.get("chain_links", [])
        if chain_links:
            # if still attached, connect to player; otherwise start from first link
            if is_attached:
                p_body = p_entry["body"]
                px, py = int(p_body.position.x), int(p_body.position.y)
                nodes = [(px, py)] + [(int(l["body"].position.x), int(l["body"].position.y)) for l in chain_links] + [(bx, by)]
            else:
                nodes = [(int(l["body"].position.x), int(l["body"].position.y)) for l in chain_links] + [(bx, by)]

            for i in range(len(nodes) - 1):
                p1 = nodes[i]
                p2 = nodes[i + 1]
                mid_x = (p1[0] + p2[0]) // 2
                mid_y = (p1[1] + p2[1]) // 2

                # ground shadow under link
                shadow_surf = pygame.Surface((18, 10), pygame.SRCALPHA)
                pygame.draw.ellipse(shadow_surf, (0, 0, 0, 70), (0, 0, 18, 10))
                surf.blit(shadow_surf, (mid_x - 9, mid_y + 2))

                ang = math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))
                if chain_img:
                    rot_link = pygame.transform.rotate(chain_img, -ang)
                    surf.blit(rot_link, rot_link.get_rect(center=(mid_x, mid_y)))
                else:
                    pygame.draw.circle(surf, (150, 155, 165), (mid_x, mid_y), 5)
                    pygame.draw.circle(surf, (60, 60, 70), (mid_x, mid_y), 5, width=2)
        elif is_attached:
            p_body = p_entry["body"]
            px, py = int(p_body.position.x), int(p_body.position.y)
            dx = bx - px
            dy = by - py
            dist = math.hypot(dx, dy)
            num_links = max(3, int(dist // 22))
            for i in range(1, num_links):
                ratio = i / num_links
                lx = px + dx * ratio
                ly = py + dy * ratio
                if chain_img:
                    ang = math.degrees(math.atan2(dy, dx))
                    rot_link = pygame.transform.rotate(chain_img, -ang)
                    surf.blit(rot_link, rot_link.get_rect(center=(int(lx), int(ly))))
                else:
                    pygame.draw.circle(surf, (150, 155, 165), (int(lx), int(ly)), 5)
                    pygame.draw.circle(surf, (60, 60, 70), (int(lx), int(ly)), 5, width=2)

        # ball ground drop shadow
        b_rad = int(club["radius"])
        shadow_surf = pygame.Surface((b_rad * 2 + 16, 26), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow_surf, (0, 0, 0, 110), (0, 0, b_rad * 2 + 16, 26))
        surf.blit(shadow_surf, (bx - b_rad - 8, by + b_rad - 6))

        # portal scale support
        p_scale = 1.0
        if cur_mess and hasattr(cur_mess, "get_object_scale"):
            p_scale = cur_mess.get_object_scale(b_body)

        # render spiked ball sprite
        if spike_img:
            scaled_spike = spike_img
            if p_scale != 1.0:
                sw = max(4, int(spike_img.get_width() * p_scale))
                sh = max(4, int(spike_img.get_height() * p_scale))
                scaled_spike = pygame.transform.scale(spike_img, (sw, sh))

            rot_spike = pygame.transform.rotate(scaled_spike, club["spin_angle"])
            surf.blit(rot_spike, rot_spike.get_rect(center=(bx, by)))
        else:
            cur_r = max(2, int(b_rad * p_scale))
            pygame.draw.circle(surf, (75, 80, 90), (bx, by), cur_r)
            pygame.draw.circle(surf, (20, 20, 25), (bx, by), cur_r, width=3)
