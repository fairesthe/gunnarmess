import os
import sys
import gc
import math
import random
import importlib
import pygame
import pymunk
import core
import profiler
from game import pause

# --------------------
# import split modular subpackages
# --------------------
from game.particles import (
    food_particles,
    skid_marks,
    trigger_screen_shake,
    get_shake_offset,
    update_particles,
    render_particles,
    clear_particles
)

from game.players import (
    player_bodies,
    falling_players,
    player_colors,
    splat_palette,
    rank_colors,
    spawn_players,
    process_player_input,
    player_kill as internal_player_kill,
    update_falling_players,
    update_players_animation,
    render_players
)

from game.hud import (
    render_points_hud,
    render_intro_banner,
    render_victory_zoom,
    render_dash_hud,
    render_mess_hud
)

from game.leaderboard import (
    render_leaderboard as internal_render_leaderboard
)

from game.pause import (
    is_paused,
    pause_nav_idx,
    toggle_pause,
    resume,
    render_pause_menu
)

# --------------------
# match flow state
# --------------------
current_minigame = None
prev_minigame = None
current_mess = None
current_round = 0
total_rounds = 10

stage = "intro"
banner_timer = 0.0
victory_timer = 0.0
leaderboard_timer = 0.0
winner_data = None

space = None
player_scores = {}
player_last_scored_round = {}
minigame_scores = {}
score_pop_anims = {}
resolved_characters = {}
leaderboard_card_y = {}

# --------------------
# dynamic minigame and mess discovery
# --------------------
cached_minigames = None
cached_messes = None

def get_available_minigames(force_reload=False):
    global cached_minigames
    if cached_minigames is not None and not force_reload:
        return cached_minigames

    modules = []
    root_dir = os.path.dirname(os.path.dirname(__file__))
    minigames_dir = os.path.join(root_dir, "minigames")
    if not os.path.exists(minigames_dir):
        return modules

    files = [f[:-3] for f in os.listdir(minigames_dir) if f.endswith(".py") and not f.startswith("__")]
    for mod_name in sorted(files):
        if mod_name == "common":
            continue
        try:
            m = importlib.import_module(f"minigames.{mod_name}")
            if force_reload:
                importlib.reload(m)
            if hasattr(m, "name"):
                modules.append(m)
        except Exception:
            pass
    cached_minigames = modules
    return modules

def get_available_messes(force_reload=False):
    global cached_messes
    if cached_messes is not None and not force_reload:
        return cached_messes

    modules = []
    root_dir = os.path.dirname(os.path.dirname(__file__))
    messes_dir = os.path.join(root_dir, "messes")
    if not os.path.exists(messes_dir):
        return modules

    files = [f[:-3] for f in os.listdir(messes_dir) if f.endswith(".py") and not f.startswith("__")]
    for mod_name in sorted(files):
        try:
            m = importlib.import_module(f"messes.{mod_name}")
            if force_reload:
                importlib.reload(m)
            if hasattr(m, "name"):
                modules.append(m)
        except Exception:
            pass
    cached_messes = modules
    return modules

# --------------------
# arena collision callback
# --------------------
def on_arena_collision(arbiter, space_obj, data):
    # ignore harmless collisions involving chain links
    s1, s2 = arbiter.shapes
    if getattr(s1, "is_chain_link", False) or getattr(s2, "is_chain_link", False):
        return

    impulse = arbiter.total_impulse.length
    if impulse < 100:
        return

    import sound
    if impulse > 400:
        sound.play("clang", volume=min(1.0, impulse / 1500.0))
    elif impulse > 180:
        sound.play("smack", volume=min(0.85, impulse / 800.0))

    if s1.body.body_type == pymunk.Body.DYNAMIC and s2.body.body_type == pymunk.Body.DYNAMIC:
        # avoid player shove recoil when colliding with the soccer ball
        is_soccer = current_minigame and getattr(current_minigame, "name", "") == "soccer"
        soccer_shape = getattr(current_minigame, "ball_data", {}).get("shape") if is_soccer else None
        if not (soccer_shape and (s1 == soccer_shape or s2 == soccer_shape)):
            n = arbiter.normal
            shove_mult = getattr(current_mess, "shove_mult", 1.0)
            shove_strength = min(250.0, impulse * 0.48) * shove_mult
            s1.body.apply_impulse_at_world_point(n * -shove_strength, s1.body.position)
            s2.body.apply_impulse_at_world_point(n * shove_strength, s2.body.position)

    pts = arbiter.contact_point_set.points
    if not pts:
        return

    contact_x = float(pts[0].point_a.x)
    contact_y = float(pts[0].point_a.y)

    is_soccer = current_minigame and getattr(current_minigame, "name", "") == "soccer"
    soccer_browns = [(138, 78, 36), (160, 95, 45), (115, 62, 28), (180, 110, 52), (90, 48, 22)]

    colliding_colors = []
    for p in player_bodies:
        if p["shape"] == s1 or p["shape"] == s2 or p["body"] == s1.body or p["body"] == s2.body:
            colliding_colors.append(p["color"])

    count = min(16, max(4, int(impulse * 0.02)))
    for _ in range(count):
        if is_soccer:
            color = random.choice(colliding_colors + soccer_browns)
        else:
            color = random.choice(colliding_colors) if colliding_colors else random.choice(splat_palette)
        ang = random.uniform(0, math.pi * 2)
        spd = random.uniform(60, 400)
        food_particles.append({
            "x": contact_x,
            "y": contact_y,
            "vx": math.cos(ang) * spd,
            "vy": math.sin(ang) * spd,
            "color": color,
            "radius": random.uniform(3.0, 7.0),
            "life": random.uniform(0.3, 0.65),
            "max_life": 0.65
        })

# --------------------
# dynamic spawn positions generator
# --------------------
def generate_spawn_positions(num_players):
    avoid_zones = []
    if current_mess and hasattr(current_mess, "get_spawn_avoid_zones"):
        avoid_zones = current_mess.get_spawn_avoid_zones()

    if hasattr(current_minigame, "get_spawn_positions"):
        try:
            return current_minigame.get_spawn_positions(num_players, avoid_zones=avoid_zones)
        except TypeError:
            raw_spawns = current_minigame.get_spawn_positions(num_players)
            if not avoid_zones:
                return raw_spawns
            # filter and adjust raw spawns if too close to avoid zones
            safe_spawns = []
            for sx, sy in raw_spawns:
                for z in avoid_zones:
                    norm = ((sx - z["x"]) / z["radius_x"]) ** 2 + ((sy - z["y"]) / z["radius_y"]) ** 2
                    if norm <= 1.0:
                        # push spawn away from center
                        dx = sx - z["x"]
                        dy = sy - z["y"]
                        dist = max(1.0, math.hypot(dx, dy))
                        sx = z["x"] + (dx / dist) * (z["radius_x"] + 80.0)
                        sy = z["y"] + (dy / dist) * (z["radius_y"] + 80.0)
                safe_spawns.append((sx, sy))
            return safe_spawns

    min_x, max_x = 360, 1260
    min_y, max_y = 260, 820
    from minigames.common import generate_spread_positions
    return generate_spread_positions(num_players, (min_x, max_x), (min_y, max_y), min_dist=220.0, avoid_zones=avoid_zones)

# --------------------
# modular player kill
# --------------------
def player_kill(p_entry, how=None, *args, **kwargs):
    kill_how = how or kwargs.get("reason") or (args[0] if args else None)
    if not kill_how:
        g_name = getattr(current_minigame, "name", "")
        if g_name == "sliced":
            kill_how = "by a saw"
        elif g_name == "giant food mess":
            kill_how = "by a saw"
        elif g_name == "bomb blower":
            kill_how = "by a hole"
        elif g_name == "the big ketchup laser":
            kill_how = "by the ketchup laser"
        elif g_name == "hot potato":
            kill_how = "by the hot potato"
        elif g_name == "club swing":
            kill_how = "by a Spiked Ball"
        elif g_name == "edge push":
            kill_how = "by falling off the edge"
    internal_player_kill(p_entry, space, trigger_screen_shake, food_particles, how=kill_how, *args, **kwargs)

kill_player = player_kill

# --------------------
# modular points system
# --------------------
def award_point(slot_idx, amount=1):
    minigame_scores[slot_idx] = minigame_scores.get(slot_idx, 0) + amount
    score_pop_anims[slot_idx] = 1.0

def get_points(slot_idx):
    return minigame_scores.get(slot_idx, 0)

# --------------------
# match flow and minigame setup
# --------------------
def start_minigame(mod):
    global current_minigame, stage, banner_timer, victory_timer, leaderboard_timer, winner_data
    global space, current_mess, current_round

    current_round += 1
    clear_particles()
    core.clear_toasts(preserve_sticky=True)

    # run garbage collection during round transitions instead of mid-action
    gc.collect()

    # ensure lingering sounds like sizzle stop across round transitions
    try:
        import sound
        sound.stop_sizzle()
        sound.stop("sizzle")
    except Exception:
        pass

    # pick random mess from modular pool (first round defaults to normal if enabled to help new players)
    messes_pool = [m for m in get_available_messes() if core.is_mess_enabled(getattr(m, "name", m.__name__))]
    if current_round <= 1 and core.is_mess_enabled("Normal"):
        normal_mess = next((m for m in get_available_messes() if getattr(m, "name", "").lower() == "normal"), None)
        current_mess = normal_mess
    elif messes_pool:
        weights = [float(getattr(m, "weight", 1.0)) for m in messes_pool]
        current_mess = random.choices(messes_pool, weights=weights)[0]
    else:
        current_mess = None

    current_minigame = mod
    stage = "intro"
    banner_timer = 0.0
    victory_timer = 0.0
    leaderboard_timer = 0.0
    winner_data = None

    # track fps for this minigame session
    g_name = getattr(mod, "name", "minigame")
    profiler.start_minigame_profile(g_name)

    space = pymunk.Space()
    space.gravity = (0, 0)
    space.damping = getattr(current_mess, "damping", 0.78)
    space.on_collision(None, None, post_solve=on_arena_collision)

    active_players = core.get_players()
    if not active_players:
        core.add_player("keyboard", "keyboard")
        core.add_bot()
        active_players = core.get_players()

    # reset modular minigame scores
    minigame_scores.clear()
    score_pop_anims.clear()
    for i in range(len(active_players)):
        minigame_scores[i] = 0
        score_pop_anims[i] = 0.0

    if current_mess and hasattr(current_mess, "init_round"):
        current_mess.init_round(space, active_players)

    if hasattr(mod, "setup_arena"):
        mod.setup_arena(space)

    spawns = generate_spawn_positions(len(active_players))
    spawn_players(space, active_players, resolved_characters, current_mess, spawns, current_minigame=mod)

def start_next_random_minigame():
    global prev_minigame
    pool = [m for m in get_available_minigames() if core.is_minigame_enabled(getattr(m, "name", m.__name__))]
    if not pool:
        pool = get_available_minigames()
    if not pool:
        import minigames.arena as fallback_arena
        pool = [fallback_arena]

    # filter out previous minigame so the same game is never queued twice in a row
    choices = [m for m in pool if getattr(m, "name", "") != getattr(prev_minigame, "name", "")]
    if not choices:
        choices = pool

    chosen = random.choice(choices)
    prev_minigame = chosen
    start_minigame(chosen)

def init_sandbox():
    global player_scores, player_last_scored_round, is_paused, resolved_characters, leaderboard_card_y, current_round, prev_minigame
    core.clear_toasts()
    player_scores.clear()
    player_last_scored_round.clear()
    resolved_characters.clear()
    leaderboard_card_y.clear()
    current_round = 0
    prev_minigame = None

    playable = [i for i, c in enumerate(core.get_roster()) if c["id"] not in ("random", "mystery")]
    for i, p in enumerate(core.get_players()):
        player_scores[i] = 0
        player_last_scored_round[i] = 0
        c_idx = p.get("char_idx", 0)
        c_info = core.get_character(c_idx)
        if (not c_info) or c_info.get("id") in ("random", "mystery"):
            c_idx = random.choice(playable) if playable else 0
        resolved_characters[i] = c_idx

    start_next_random_minigame()

# --------------------
# physics update
# --------------------
def update_physics(dt, joysticks):
    import profiler
    profiler.start_section("game_physics")
    keys = pygame.key.get_pressed()

    profiler.start_section("physics_input")
    for p_entry in player_bodies:
        process_player_input(p_entry, keys, joysticks, dt, current_minigame, current_mess, skid_marks)
    profiler.end_section("physics_input")

    profiler.start_section("pymunk_step")
    step_dt = min(dt, 0.05)
    space.step(step_dt)
    profiler.end_section("pymunk_step")

    if current_mess and hasattr(current_mess, "update"):
        profiler.start_section("mess_update")
        current_mess.update(dt, player_bodies, player_kill=player_kill)
        profiler.end_section("mess_update")

    profiler.start_section("bounds_and_elimination")
    for p_entry in player_bodies:
        if p_entry["alive"]:
            is_eliminated = False
            if hasattr(current_minigame, "check_elimination"):
                is_eliminated = current_minigame.check_elimination(p_entry)
            if is_eliminated:
                player_kill(p_entry, how="by falling off the edge")
            else:
                # safety check: teleport players back into arena if they get out
                body = p_entry["body"]
                px, py = body.position.x, body.position.y
                is_out = False
                teleport_pos = None

                if hasattr(current_minigame, "check_out_of_bounds"):
                    is_out, teleport_pos = current_minigame.check_out_of_bounds(p_entry)
                else:
                    if px < -40 or px > 1960 or py < -40 or py > 1120:
                        is_out = True
                        teleport_pos = (960.0, 540.0)

                if is_out:
                    tx, ty = teleport_pos if teleport_pos else (960.0, 540.0)
                    body.position = (tx, ty)
                    body.velocity = (0.0, 0.0)
                    body.angular_velocity = 0.0
    profiler.end_section("bounds_and_elimination")

    if hasattr(current_minigame, "update"):
        profiler.start_section("minigame_update")
        current_minigame.update(dt, player_bodies, player_kill=player_kill, award_point=award_point, food_particles=food_particles)
        profiler.end_section("minigame_update")

    profiler.start_section("player_particles_anim")
    update_falling_players(dt)
    update_players_animation(dt, current_mess, current_minigame)
    update_particles(dt)
    profiler.end_section("player_particles_anim")
    profiler.end_section("game_physics")

# --------------------
# main game update and render coordinator
# --------------------
def update_and_render(surf, mouse_pos, clicked, nav, dt, joysticks):
    global stage, winner_data, current_minigame, banner_timer, victory_timer, leaderboard_timer

    if current_minigame is None:
        init_sandbox()

    scene_surf = pygame.Surface((core.canvas_width, core.canvas_height))
    scene_surf.fill(core.bg_dark)

    if hasattr(current_minigame, "render_background"):
        profiler.start_section("minigame_render_bg")
        current_minigame.render_background(scene_surf)
        profiler.end_section("minigame_render_bg")

    if current_mess and hasattr(current_mess, "render_background_overlay"):
        current_mess.render_background_overlay(scene_surf)

    profiler.start_section("render_players")
    render_particles(scene_surf)
    render_players(scene_surf, current_mess, dt, current_minigame)
    render_dash_hud(scene_surf, dt, player_bodies, current_mess)
    profiler.end_section("render_players")

    if hasattr(current_minigame, "render_foreground"):
        profiler.start_section("minigame_render_fg")
        current_minigame.render_foreground(scene_surf)
        profiler.end_section("minigame_render_fg")

    # render mess entities like blooch always in the front foreground layer
    if current_mess and hasattr(current_mess, "render_entities"):
        current_mess.render_entities(scene_surf)

    # pause handling
    import game.pause as pause_mod
    if pause_mod.is_paused:
        profiler.start_scene_profile("pause_menu")
        profiler.record_scene_frame(dt)
        if stage == "leaderboard":
            # preserve leaderboard backdrop
            internal_render_leaderboard(
                surf, mouse_pos, clicked, nav, 0.0,
                player_scores, resolved_characters, leaderboard_card_y,
                leaderboard_timer, current_round, winner_data,
                start_next_random_minigame, player_colors, rank_colors,
                player_last_scored_round=player_last_scored_round
            )
        elif stage == "victory":
            # preserve zoomed in victory camera
            render_victory_zoom(surf, scene_surf, 0.0, victory_timer, winner_data, get_shake_offset)
            render_points_hud(surf, 0.0, minigame_scores, score_pop_anims, current_minigame, resolved_characters, player_colors)
        elif stage == "intro":
            surf.blit(scene_surf, (0, 0))
            render_points_hud(surf, 0.0, minigame_scores, score_pop_anims, current_minigame, resolved_characters, player_colors)
            render_mess_hud(surf, 0.0, current_mess, intro_timer=banner_timer)
            render_intro_banner(surf, 0.0, banner_timer, current_minigame, current_mess)
        else:
            # playing arena view with hud
            surf.blit(scene_surf, (0, 0))
            render_points_hud(surf, 0.0, minigame_scores, score_pop_anims, current_minigame, resolved_characters, player_colors)
            render_mess_hud(surf, 0.0, current_mess)

        res = render_pause_menu(surf, mouse_pos, clicked, nav)
        if res != "game" or not pause_mod.is_paused:
            profiler.end_scene_profile()
        if res == "title":
            import sound
            sound.stop("sizzle")
            sound.stop_sizzle()
            current_minigame = None
            return "title"
        elif res == "settings":
            import sound
            sound.stop("sizzle")
            sound.stop_sizzle()
            return "settings"
        return "game"

    if stage == "leaderboard":
        import sound
        sound.stop("sizzle")
        sound.stop_sizzle()
        leaderboard_timer += dt
        res = internal_render_leaderboard(
            surf, mouse_pos, clicked, nav, dt,
            player_scores, resolved_characters, leaderboard_card_y,
            leaderboard_timer, current_round, winner_data,
            start_next_random_minigame, player_colors, rank_colors,
            player_last_scored_round=player_last_scored_round
        )
        if res == "title":
            sound.stop("sizzle")
            sound.stop_sizzle()
            current_minigame = None
            return "title"
        return "game"

    if stage == "intro":
        banner_timer += dt
        surf.blit(scene_surf, (0, 0))
        render_points_hud(surf, dt, minigame_scores, score_pop_anims, current_minigame, resolved_characters, player_colors)
        render_mess_hud(surf, dt, current_mess, intro_timer=banner_timer)
        banner_res = render_intro_banner(surf, dt, banner_timer, current_minigame, current_mess)
        if banner_res == "playing":
            import sound
            sound.play("ready", volume=0.75)
            stage = "playing"

    elif stage == "playing":
        update_physics(dt, joysticks)
        ox, oy = get_shake_offset(dt)
        if ox != 0 or oy != 0:
            surf.fill(core.bg_dark)
        surf.blit(scene_surf, (ox, oy))
        profiler.start_section("render_points_hud")
        render_points_hud(surf, dt, minigame_scores, score_pop_anims, current_minigame, resolved_characters, player_colors)
        profiler.end_section("render_points_hud")
        profiler.start_section("render_mess_hud")
        render_mess_hud(surf, dt, current_mess)
        profiler.end_section("render_mess_hud")

        winner_slot = None
        if hasattr(current_minigame, "check_winner"):
            winner_slot = current_minigame.check_winner(minigame_scores, player_bodies)
        else:
            alive = [p for p in player_bodies if p["alive"]]
            if len(alive) == 1 and len(player_bodies) > 1:
                winner_slot = alive[0]["slot_idx"]
            elif len(alive) == 0 and len(player_bodies) > 0:
                winner_slot = "draw"

        if winner_slot is not None:
            import sound
            sound.stop("sizzle")
            sound.stop_sizzle()

            active_players = core.get_players()
            prev_sorted = sorted(
                range(len(active_players)),
                key=lambda s: (player_scores.get(s, 0), player_last_scored_round.get(s, 0)),
                reverse=True
            )
            for old_rank, s_idx in enumerate(prev_sorted):
                leaderboard_card_y[s_idx] = float(176 + old_rank * (92 + 16))

            if winner_slot != "draw":
                player_scores[winner_slot] = player_scores.get(winner_slot, 0) + 1
                player_last_scored_round[winner_slot] = current_round
                winner_data = next((p for p in player_bodies if p["slot_idx"] == winner_slot), None)
            else:
                # no one wins tie - no score changes
                winner_data = None

            profiler.end_minigame_profile()
            profiler.start_scene_profile(f"{getattr(current_minigame, 'name', 'minigame')} (victory slowdown)")
            victory_timer = 0.0
            stage = "victory"

    elif stage == "victory":
        victory_timer += dt
        # slow down time during victory zoom (0.2x speed)
        slow_dt = dt * 0.20
        update_physics(slow_dt, joysticks)
        render_victory_zoom(surf, scene_surf, slow_dt, victory_timer, winner_data, get_shake_offset)
        render_points_hud(surf, dt, minigame_scores, score_pop_anims, current_minigame, resolved_characters, player_colors)
        render_mess_hud(surf, dt, current_mess)
        if victory_timer >= 2.6:
            profiler.end_scene_profile()
            core.clear_death_toasts()
            leaderboard_timer = 0.0
            stage = "leaderboard"

    return "game"

# --------------------
# dynamic module properties for pause state compatibility
# --------------------
class _GameModule(sys.modules[__name__].__class__):
    @property
    def is_paused(self):
        return pause.is_paused

    @is_paused.setter
    def is_paused(self, val):
        pause.is_paused = val

    @property
    def pause_nav_idx(self):
        return pause.pause_nav_idx

    @pause_nav_idx.setter
    def pause_nav_idx(self, val):
        pause.pause_nav_idx = val

sys.modules[__name__].__class__ = _GameModule
