import sys
import math
import ctypes
import traceback
import warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)
import pygame
import pygame._sdl2.video as sdl2_video

import core
import menus
import game
import profiler

# --------------------
# windows taskbar identity
# --------------------
try:
    app_id = "gunnarmess.game.v1"
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
except Exception:
    pass

# --------------------
# initialize subsystems
# --------------------
pygame.init()
pygame.joystick.init()
import sound
sound.init_audio()

joysticks = {}
for i in range(pygame.joystick.get_count()):
    joy = pygame.joystick.Joystick(i)
    joy.init()
    joysticks[joy.get_instance_id()] = joy

if core.icon_app:
    pygame.display.set_icon(core.icon_app)

# initialize save file and load display state
core.ensure_save()
initial_save = core.load_save()
is_fullscreen = initial_save.get("fullscreen", False)
saved_w = initial_save.get("win_width", core.default_win_width)
saved_h = initial_save.get("win_height", core.default_win_height)
saved_h = max(270, saved_h)
saved_w = max(int(saved_h * 16 / 9), saved_w)

screen = pygame.display.set_mode((saved_w, saved_h), pygame.RESIZABLE, vsync=0)
sdl_window = sdl2_video.Window.from_display_module()

# warm up game module cache in background so entering checklist is instant
game.get_available_minigames()
game.get_available_messes()

# preallocated scaled viewport surface for zero allocation scaling
scaled_canvas_buf = None
scaled_canvas_size = (0, 0)

if is_fullscreen:
    sdl_window.set_fullscreen(desktop=True)
    screen = pygame.display.get_surface()

pygame.display.set_caption("gunnar mess")
clock = pygame.time.Clock()
canvas = pygame.Surface((core.canvas_width, core.canvas_height))

state = "splash"
prev_state = None
profiler.start_scene_profile("splash")
splash_duration = 3.0
splash_timer = splash_duration
splash_skipping = False
splash_alpha = 0.0
title_toast_shown = False
controls_timer = 5.0
spinner_angle = 0.0

# --------------------
# 16:9 aspect ratio and viewport scaling
# --------------------
def get_refresh_rate():
    try:
        rate = pygame.display.get_current_refresh_rate()
        if rate and rate > 0:
            return rate
    except Exception:
        pass
    return 60

def get_viewport(win_w, win_h):
    scale = min(win_w / core.canvas_width, win_h / core.canvas_height)
    target_w = int(core.canvas_width * scale)
    target_h = int(core.canvas_height * scale)
    offset_x = (win_w - target_w) // 2
    offset_y = (win_h - target_h) // 2
    return scale, target_w, target_h, offset_x, offset_y

def window_to_canvas(pos, win_w, win_h):
    scale, target_w, target_h, offset_x, offset_y = get_viewport(win_w, win_h)
    if scale <= 0:
        return (0, 0), False
    cx = int((pos[0] - offset_x) / scale)
    cy = int((pos[1] - offset_y) / scale)
    inside = (0 <= cx < core.canvas_width and 0 <= cy < core.canvas_height)
    return (cx, cy), inside

# --------------------
# display toggles
# --------------------
def toggle_fullscreen():
    global screen, is_fullscreen, win_w, win_h
    is_fullscreen = not is_fullscreen
    save_data = core.load_save()
    save_data["fullscreen"] = is_fullscreen
    if is_fullscreen:
        sdl_window.set_fullscreen(desktop=True)
    else:
        saved_w = save_data.get("win_width", core.default_win_width)
        saved_h = save_data.get("win_height", core.default_win_height)
        saved_h = max(270, saved_h)
        saved_w = max(int(saved_h * 16 / 9), saved_w)
        sdl_window.set_windowed()
        sdl_window.size = (saved_w, saved_h)

    screen = pygame.display.get_surface()
    win_w, win_h = screen.get_size()
    if core.icon_app:
        pygame.display.set_icon(core.icon_app)

    core.write_save(save_data)

# --------------------
# main game loop
# --------------------
running = True
stick_moved = False
stick_horiz = {}
resize_save_timer = 0.0

# hot switching input tracking
input_mode = "controller"
mouse_anchor = (0, 0)
mouse_distance_threshold = 12

try:
    while running:
        profiler.start_frame()

        target_fps = get_refresh_rate()
        dt = clock.tick(target_fps) / 1000.0
        dt = min(dt, 0.1)

        # debounce window resize saving to avoid disk i/o while dragging
        if resize_save_timer > 0:
            resize_save_timer -= dt
            if resize_save_timer <= 0:
                cur_w, cur_h = screen.get_size()
                save_data = core.load_save()
                save_data["win_width"] = cur_w
                save_data["win_height"] = cur_h
                core.write_save(save_data)

        pending_resize = None
        clicked = False
        nav = {
            "up": False,
            "down": False,
            "left": False,
            "right": False,
            "select": False,
            "input_mode": input_mode,
        }

        win_w, win_h = screen.get_size()

        profiler.start_section("events")
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            # music track advancement when song completes
            if sound.handle_music_event(event):
                continue

            # skippable splash screen with any key or controller button
            if state == "splash":
                if event.type in (pygame.KEYDOWN, pygame.JOYBUTTONDOWN, pygame.MOUSEBUTTONDOWN):
                    splash_skipping = True
                continue

            elif event.type == pygame.VIDEORESIZE:
                if not is_fullscreen:
                    pending_resize = (event.w, event.h)

            # pause only when application focus is lost to another window
            elif event.type == pygame.WINDOWFOCUSLOST:
                if state == "game":
                    game.is_paused = True
                    game.pause_nav_idx = 0

            # switch back to mouse only when moved past distance threshold
            elif event.type == pygame.MOUSEMOTION:
                dx = event.pos[0] - mouse_anchor[0]
                dy = event.pos[1] - mouse_anchor[1]
                if (dx * dx + dy * dy) >= (mouse_distance_threshold * mouse_distance_threshold):
                    input_mode = "mouse"
                    nav["input_mode"] = "mouse"

            # gamepad hotplugging
            elif event.type == pygame.JOYDEVICEADDED:
                joy = pygame.joystick.Joystick(event.device_index)
                joy.init()
                joysticks[joy.get_instance_id()] = joy
            elif event.type == pygame.JOYDEVICEREMOVED:
                if event.instance_id in joysticks:
                    del joysticks[event.instance_id]
                core.remove_player_by_device("controller", event.instance_id)

            # controller stick navigation and character selection
            elif event.type == pygame.JOYAXISMOTION:
                if event.axis == 0:
                    if state == "player_setup":
                        is_held = stick_horiz.get(event.instance_id, False)
                        if event.value < -0.6 and not is_held:
                            core.cycle_character("controller", event.instance_id, -1)
                            stick_horiz[event.instance_id] = True
                        elif event.value > 0.6 and not is_held:
                            core.cycle_character("controller", event.instance_id, 1)
                            stick_horiz[event.instance_id] = True
                        elif abs(event.value) < 0.2:
                            stick_horiz[event.instance_id] = False
                    elif state == "settings":
                        is_held = stick_horiz.get(event.instance_id, False)
                        has_human_p1 = any(p.get("type") != "bot" for p in core.get_players())
                        if not has_human_p1 or core.is_player_one("controller", event.instance_id):
                            if event.value < -0.6 and not is_held:
                                input_mode = "controller"
                                nav["input_mode"] = "controller"
                                nav["left"] = True
                                stick_horiz[event.instance_id] = True
                            elif event.value > 0.6 and not is_held:
                                input_mode = "controller"
                                nav["input_mode"] = "controller"
                                nav["right"] = True
                                stick_horiz[event.instance_id] = True
                            elif abs(event.value) < 0.2:
                                stick_horiz[event.instance_id] = False

                elif event.axis == 1:
                    if not core.get_players():
                        joined = core.add_player("controller", event.instance_id)
                        if joined:
                            core.show_toast(f"P{len(core.get_players())} joined (controller)", icon=core.icon_controller)

                    has_human_p1 = any(p.get("type") != "bot" for p in core.get_players())
                    if not has_human_p1 or core.is_player_one("controller", event.instance_id):
                        if event.value < -0.6 and not stick_moved:
                            input_mode = "controller"
                            mouse_anchor = raw_mouse_pos
                            nav["input_mode"] = "controller"
                            nav["up"] = True
                            stick_moved = True
                        elif event.value > 0.6 and not stick_moved:
                            input_mode = "controller"
                            mouse_anchor = raw_mouse_pos
                            nav["input_mode"] = "controller"
                            nav["down"] = True
                            stick_moved = True
                        elif abs(event.value) < 0.2:
                            stick_moved = False

            # controller dpad navigation and character selection
            elif event.type == pygame.JOYHATMOTION:
                if event.value[0] != 0:
                    if state == "player_setup":
                        delta = -1 if event.value[0] == -1 else 1
                        core.cycle_character("controller", event.instance_id, delta)
                    elif state == "settings":
                        has_human_p1 = any(p.get("type") != "bot" for p in core.get_players())
                        if not has_human_p1 or core.is_player_one("controller", event.instance_id):
                            input_mode = "controller"
                            nav["input_mode"] = "controller"
                            if event.value[0] == -1:
                                nav["left"] = True
                            elif event.value[0] == 1:
                                nav["right"] = True

                if not core.get_players():
                    joined = core.add_player("controller", event.instance_id)
                    if joined:
                        core.show_toast(f"P{len(core.get_players())} joined (controller)", icon=core.icon_controller)

                has_human_p1 = any(p.get("type") != "bot" for p in core.get_players())
                if not has_human_p1 or core.is_player_one("controller", event.instance_id):
                    if event.value[1] != 0:
                        input_mode = "controller"
                        mouse_anchor = raw_mouse_pos
                        nav["input_mode"] = "controller"
                    if event.value[1] == 1:
                        nav["up"] = True
                    elif event.value[1] == -1:
                        nav["down"] = True

            # controller buttons
            elif event.type == pygame.JOYBUTTONDOWN:
                joined = core.add_player("controller", event.instance_id)
                if joined:
                    core.show_toast(f"P{len(core.get_players())} joined (controller)", icon=core.icon_controller)

                has_human_p1 = any(p.get("type") != "bot" for p in core.get_players())
                is_p1 = core.is_player_one("controller", event.instance_id)
                can_act = is_p1 or (not has_human_p1)

                if can_act:
                    input_mode = "controller"
                    mouse_anchor = raw_mouse_pos
                    nav["input_mode"] = "controller"
                    if event.button == 7:
                        if state == "game":
                            game.toggle_pause()
                        else:
                            nav["select"] = True
                    elif event.button == 0:
                        nav["select"] = True
                    elif event.button == 1:
                        if state == "game" and game.is_paused:
                            game.resume()
                        elif state == "settings":
                            state = menus.settings_return_state
                        elif state == "select_checklist":
                            state = "player_setup"
                        elif state == "player_setup":
                            state = "title"
                    elif event.button == 6 and state == "game":
                        game.toggle_pause()

            # keyboard navigation, fullscreen shortcuts, and join
            elif event.type == pygame.KEYDOWN:
                is_alt_enter = event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and (event.mod & pygame.KMOD_ALT)
                if event.key == pygame.K_F11 or is_alt_enter:
                    toggle_fullscreen()

                elif event.key == pygame.K_ESCAPE:
                    has_human_p1 = any(p.get("type") != "bot" for p in core.get_players())
                    if not has_human_p1 or core.is_player_one("keyboard", "keyboard"):
                        if state == "game":
                            game.toggle_pause()
                        elif state == "settings":
                            state = menus.settings_return_state
                        elif state == "select_checklist":
                            state = "player_setup"
                        elif state == "player_setup":
                            state = "title"
                        elif state == "title":
                            running = False
                else:
                    joined = core.add_player("keyboard", "keyboard")
                    if joined:
                        core.show_toast(f"P{len(core.get_players())} joined (keyboard)", icon=core.icon_keyboard)

                    if state == "player_setup":
                        if event.key in (pygame.K_LEFT, pygame.K_a):
                            core.cycle_character("keyboard", "keyboard", -1)
                        elif event.key in (pygame.K_RIGHT, pygame.K_d):
                            core.cycle_character("keyboard", "keyboard", 1)

                    has_human_p1 = any(p.get("type") != "bot" for p in core.get_players())
                    if not has_human_p1 or core.is_player_one("keyboard", "keyboard"):
                        if event.key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s, pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d, pygame.K_RETURN, pygame.K_SPACE):
                            input_mode = "controller"
                            mouse_anchor = raw_mouse_pos
                            nav["input_mode"] = "controller"

                        if event.key in (pygame.K_UP, pygame.K_w):
                            nav["up"] = True
                        elif event.key in (pygame.K_DOWN, pygame.K_s):
                            nav["down"] = True
                        elif event.key in (pygame.K_LEFT, pygame.K_a):
                            nav["left"] = True
                        elif event.key in (pygame.K_RIGHT, pygame.K_d):
                            nav["right"] = True
                        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            nav["select"] = True

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                click_canvas, click_inside = window_to_canvas(event.pos, win_w, win_h)
                if click_inside:
                    input_mode = "mouse"
                    mouse_anchor = event.pos
                    nav["input_mode"] = "mouse"
                    clicked = True

            elif event.type == pygame.MOUSEWHEEL:
                nav["scroll_y"] = event.y
        profiler.end_section("events")

        # handle resizable window updates with auto-push out
        if pending_resize and not is_fullscreen:
            req_w, req_h = pending_resize
            new_h = max(270, req_h)
            min_w = int(new_h * 16 / 9)
            new_w = max(min_w, req_w)

            cur_w, cur_h = screen.get_size()
            if cur_w != new_w or cur_h != new_h:
                screen = pygame.display.set_mode((new_w, new_h), pygame.RESIZABLE)
                resize_save_timer = 0.35

        # always refresh window size for input mapping and viewport
        win_w, win_h = screen.get_size()
        raw_mouse_pos = pygame.mouse.get_pos()
        canvas_mouse, inside_canvas = window_to_canvas(raw_mouse_pos, win_w, win_h)
        mouse_pos = canvas_mouse if inside_canvas else (-999, -999)

        canvas.fill(core.bg_dark)

        # sync music mode between menus and active gameplay
        if state in ("splash", "title", "player_setup", "select_checklist"):
            sound.set_music_mode("menu")
        elif state == "settings":
            # preserve in-game music if opening settings from the pause menu
            if menus.settings_return_state == "game":
                sound.set_music_mode("game")
            else:
                sound.set_music_mode("menu")
        elif state in ("controls_loading", "game"):
            sound.set_music_mode("game")

        # route active scene
        profiler.start_section(f"scene_{state}")
        if state == "splash":
            if splash_skipping:
                # rapid fade out when skipped
                splash_alpha = max(0.0, splash_alpha - (dt * 600.0))
                if splash_alpha <= 0.0:
                    state = "title"
            else:
                splash_timer -= dt
                progress = max(0.0, min(1.0, 1.0 - (splash_timer / splash_duration)))
                # slow sine fade in and fade out from black
                splash_alpha = 255.0 * math.sin(progress * math.pi)
                if splash_timer <= 0:
                    state = "title"

            alpha = int(max(0.0, min(255.0, splash_alpha)))
            canvas.fill((0, 0, 0))
            if core.splash_img and alpha > 0:
                core.splash_img.set_alpha(alpha)
                canvas.blit(core.splash_img, (0, 0))

        elif state == "title":
            if not title_toast_shown:
                sound.show_current_track_toast()
                title_toast_shown = True

            next_state = menus.render_title_screen(canvas, mouse_pos, clicked, nav, dt)
            if next_state == "quit":
                running = False
            else:
                state = next_state

        elif state == "settings":
            state = menus.render_settings_screen(canvas, mouse_pos, clicked, nav, is_fullscreen, toggle_fullscreen, dt)

        elif state == "player_setup":
            next_state = menus.render_player_setup_screen(canvas, mouse_pos, clicked, nav, dt)
            if next_state == "game":
                state = "controls_loading"
                controls_timer = 5.0
                spinner_angle = 0.0
            else:
                state = next_state

        elif state == "select_checklist":
            state = menus.render_select_checklist_screen(canvas, mouse_pos, clicked, nav, dt)

        elif state == "controls_loading":
            controls_timer -= dt
            spinner_angle += dt * 360.0

            if core.control_chart_img:
                canvas.blit(core.control_chart_img, (0, 0))
            else:
                canvas.fill((0, 0, 0))

            # animated loading spinner in bottom right
            spinner_cx = core.canvas_width - 80
            spinner_cy = core.canvas_height - 80
            if core.spinner_img:
                rot_spinner = pygame.transform.rotate(core.spinner_img, -spinner_angle)
                canvas.blit(rot_spinner, rot_spinner.get_rect(center=(spinner_cx, spinner_cy)))
            else:
                spinner_rad = 28
                num_dots = 8
                for i in range(num_dots):
                    ang = math.radians(spinner_angle + i * (360.0 / num_dots))
                    dx = math.cos(ang) * spinner_rad
                    dy = math.sin(ang) * spinner_rad
                    alpha_factor = (i + 1) / num_dots
                    dot_col = (int(255 * alpha_factor), int(255 * alpha_factor), int(255 * alpha_factor))
                    dot_r = 3 + int(2 * alpha_factor)
                    pygame.draw.circle(canvas, dot_col, (int(spinner_cx + dx), int(spinner_cy + dy)), dot_r)

            if controls_timer <= 0 or (clicked or nav.get("select")):
                game.init_sandbox()
                state = "game"

        elif state == "game":
            profiler.record_minigame_frame(dt)
            state = game.update_and_render(canvas, mouse_pos, clicked, nav, dt, joysticks)
        profiler.end_section(f"scene_{state}")

        # overlay active toasts across any scene
        core.draw_toasts(canvas, dt)

        # letterbox and scale fixed 16:9 canvas to display
        profiler.start_section("screen_scale")
        scale, target_w, target_h, offset_x, offset_y = get_viewport(win_w, win_h)
        screen.fill((0, 0, 0))
        if target_w == core.canvas_width and target_h == core.canvas_height and offset_x == 0 and offset_y == 0:
            screen.blit(canvas, (0, 0))
        elif target_w == core.canvas_width and target_h == core.canvas_height:
            screen.blit(canvas, (offset_x, offset_y))
        elif target_w > 0 and target_h > 0:
            if scaled_canvas_buf is None or scaled_canvas_size != (target_w, target_h):
                scaled_canvas_buf = pygame.Surface((target_w, target_h))
                scaled_canvas_size = (target_w, target_h)
            pygame.transform.scale(canvas, (target_w, target_h), scaled_canvas_buf)
            screen.blit(scaled_canvas_buf, (offset_x, offset_y))

        # optional average fps counter overlay
        if core.load_save().get("show_fps", False):
            fps_val = int(clock.get_fps())
            fps_txt = f"{fps_val} FPS"
            fps_surf = core.font_tiny.render(fps_txt, False, (255, 255, 255))
            pad_x = 8
            pad_y = 4
            badge_w = fps_surf.get_width() + pad_x * 2
            badge_h = fps_surf.get_height() + pad_y * 2
            bx = 16
            by = 16
            pygame.draw.rect(screen, (0, 0, 0), (bx, by, badge_w, badge_h))
            pygame.draw.rect(screen, (40, 40, 40), (bx, by, badge_w, badge_h), width=1)
            screen.blit(fps_surf, (bx + pad_x, by + pad_y))

        profiler.end_section("screen_scale")

        profiler.start_section("display_flip")
        pygame.display.flip()
        profiler.end_section("display_flip")

        if state != prev_state:
            profiler.end_scene_profile()
            profiler.start_scene_profile(state)
        profiler.record_scene_frame(dt)
        prev_state = state
        current_game_name = getattr(game.current_minigame, "name", None)
        current_mess_name = getattr(game.current_mess, "name", None)
        ctx = f"state={state}"
        if current_game_name:
            ctx += f", minigame={current_game_name}"
        if current_mess_name:
            ctx += f", mess={current_mess_name}"
        profiler.end_frame(ctx)

except Exception:
    traceback.print_exc()
    sys.stderr.flush()
    sys.stdout.flush()
    raise
finally:
    try:
        import sound
        sound.stop_all()
    except Exception:
        pass
    pygame.quit()
    sys.exit()
