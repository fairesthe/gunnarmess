import math
import pygame
import core
import sound

# --------------------
# navigation and scene state
# --------------------
confirm_delete_active = False
title_nav_idx = 0
settings_nav_idx = 0
setup_nav_idx = -1
select_nav_idx = 0
settings_return_state = "title"
sway_timer = 0.0

# independent scroll offsets and targets for modes and messes columns
modes_scroll_y = 0.0
modes_target_scroll_y = 0.0
messes_scroll_y = 0.0
messes_target_scroll_y = 0.0
dragging_scrollbar_col = None
scrollbar_drag_offset = 0.0

# --------------------
# reusable ui helpers
# --------------------
def draw_button(surf, text, rect, mouse_pos, text_color=None, is_selected=False, input_mode="mouse"):
    # mouse hover only activates when in mouse mode
    mouse_hovered = (input_mode == "mouse") and rect.collidepoint(mouse_pos)
    active = mouse_hovered or (input_mode == "controller" and is_selected)

    color = core.btn_hover if active else core.btn_normal
    pygame.draw.rect(surf, color, rect)

    # outline only the active button so there is never a double hover
    if active:
        pygame.draw.rect(surf, core.btn_active, rect, width=4)

    label_color = text_color if text_color is not None else core.text_main
    txt_surf = core.font_btn.render(text, True, label_color)
    txt_rect = txt_surf.get_rect(center=rect.center)
    surf.blit(txt_surf, txt_rect)
    return mouse_hovered

def draw_icon_button(surf, text, icon, rect, mouse_pos, is_selected=False, input_mode="mouse"):
    mouse_hovered = (input_mode == "mouse") and rect.collidepoint(mouse_pos)
    active = mouse_hovered or (input_mode == "controller" and is_selected)

    color = core.btn_hover if active else core.btn_normal
    pygame.draw.rect(surf, color, rect)
    if active:
        pygame.draw.rect(surf, core.btn_active, rect, width=4)

    content_w = 0
    if icon:
        content_w += icon.get_width() + 12
    txt_surf = core.font_small.render(text, True, core.text_main)
    content_w += txt_surf.get_width()

    start_x = rect.centerx - content_w // 2
    if icon:
        surf.blit(icon, (start_x, rect.centery - icon.get_height() // 2))
        start_x += icon.get_width() + 12

    surf.blit(txt_surf, (start_x, rect.centery - txt_surf.get_height() // 2))
    return mouse_hovered

def draw_transparent_text(surf, text, font, pos, alpha=130):
    txt_surf = font.render(text, True, core.text_main)
    txt_surf.set_alpha(alpha)
    txt_rect = txt_surf.get_rect(center=pos)
    surf.blit(txt_surf, txt_rect)

def draw_player_slot(surf, label, rect, player_data, mouse_pos, input_mode="mouse", sway_angle=0.0):
    label_pos = (rect.centerx, rect.top - 36)
    draw_transparent_text(surf, label, core.font_btn, label_pos, alpha=140)

    # solid card background with no hover highlight
    pygame.draw.rect(surf, core.card_bg, rect)
    pygame.draw.rect(surf, core.card_border, rect, width=4)

    if player_data:
        # red x kick button
        x_rect = pygame.Rect(rect.right - 52, rect.top + 16, 36, 36)
        x_hovered = (input_mode == "mouse") and x_rect.collidepoint(mouse_pos)
        x_color = (255, 95, 95) if x_hovered else core.danger_red
        pygame.draw.rect(surf, x_color, x_rect)

        pygame.draw.line(surf, (255, 255, 255), (x_rect.left + 8, x_rect.top + 8), (x_rect.right - 9, x_rect.bottom - 9), 4)
        pygame.draw.line(surf, (255, 255, 255), (x_rect.left + 8, x_rect.bottom - 9), (x_rect.right - 9, x_rect.top + 8), 4)

        # device graphic in top left corner
        dev_type = player_data.get("type", "unknown")
        if dev_type == "keyboard" and core.mini_icon_keyboard:
            surf.blit(core.mini_icon_keyboard, (rect.left + 16, rect.top + 16))
        elif dev_type == "controller" and core.mini_icon_controller:
            surf.blit(core.mini_icon_controller, (rect.left + 16, rect.top + 16))
        elif dev_type == "bot" and core.mini_icon_cpu:
            surf.blit(core.mini_icon_cpu, (rect.left + 16, rect.top + 16))
        else:
            bot_tag = core.font_small.render("BOT", True, core.text_muted)
            surf.blit(bot_tag, (rect.left + 16, rect.top + 16))

        # character portrait with rotational idle sway
        char_idx = player_data.get("char_idx", 0)
        char_info = core.get_character(char_idx)
        portrait_center = (rect.centerx, rect.top + 126)
        frame_rect = pygame.Rect(rect.centerx - 62, rect.top + 64, 124, 124)

        if char_info and char_info.get("image"):
            base_img = char_info["image"]
            if abs(sway_angle) > 0.05:
                rot_img = pygame.transform.rotate(base_img, sway_angle)
                surf.blit(rot_img, rot_img.get_rect(center=portrait_center))
            else:
                surf.blit(base_img, base_img.get_rect(center=portrait_center))
        else:
            pygame.draw.rect(surf, core.btn_normal, frame_rect)

        pygame.draw.rect(surf, core.card_border, frame_rect, width=2)

        # character name and arrows
        char_name = char_info["name"] if char_info else "none"
        name_surf = core.font_small.render(char_name, True, core.text_main)
        name_rect = name_surf.get_rect(center=(rect.centerx, rect.top + 230))
        surf.blit(name_surf, name_rect)

        left_arrow = core.font_small.render("<", True, core.text_muted)
        right_arrow = core.font_small.render(">", True, core.text_muted)
        surf.blit(left_arrow, (rect.left + 16, rect.top + 210))
        surf.blit(right_arrow, (rect.right - 36, rect.top + 210))

        # green ready text or cpu status
        if dev_type == "bot":
            status_text = "cpu"
            status_color = core.text_muted
        else:
            status_text = "READY"
            status_color = core.ready_green

        status_surf = core.font_small.render(status_text, True, status_color)
        status_rect = status_surf.get_rect(center=(rect.centerx, rect.bottom - 40))
        surf.blit(status_surf, status_rect)
    else:
        empty_surf = core.font_small.render("open", True, core.text_muted)
        empty_rect = empty_surf.get_rect(center=rect.center)
        surf.blit(empty_surf, empty_rect)

# --------------------
# title screen scene
# --------------------
def render_title_screen(screen, mouse_pos, clicked, nav, dt=0.0):
    global title_nav_idx, sway_timer
    sway_timer += dt
    current_w, current_h = screen.get_size()
    center_x = current_w // 2

    # rotational sway for title
    sway_angle = math.sin(sway_timer * 2.2) * 3.5
    title_center = (center_x, current_h // 3 - 30)

    if core.title_img:
        rot_title = pygame.transform.rotate(core.title_img, sway_angle)
        title_rect = rot_title.get_rect(center=title_center)
        screen.blit(rot_title, title_rect)
    else:
        title_surf = core.font_title.render("gunnar mess", True, core.text_main)
        rot_title = pygame.transform.rotate(title_surf, sway_angle)
        title_rect = rot_title.get_rect(center=title_center)
        screen.blit(rot_title, title_rect)

    play_btn = pygame.Rect(center_x - 220, current_h // 3 + 160, 440, 100)
    settings_btn = pygame.Rect(center_x - 220, current_h // 3 + 300, 440, 100)
    quit_btn = pygame.Rect(center_x - 220, current_h // 3 + 440, 440, 100)
    buttons = [play_btn, settings_btn, quit_btn]

    input_mode = nav.get("input_mode", "controller")

    # controller mode changes button focus
    if input_mode == "controller":
        if title_nav_idx == -1:
            title_nav_idx = 0
        if nav.get("up"):
            title_nav_idx = (title_nav_idx - 1) % len(buttons)
        elif nav.get("down"):
            title_nav_idx = (title_nav_idx + 1) % len(buttons)
    else:
        # in mouse mode outline vanishes if cursor is not over any button
        title_nav_idx = -1
        for i, b in enumerate(buttons):
            if b.collidepoint(mouse_pos):
                title_nav_idx = i

    play_hovered = draw_button(screen, "play", play_btn, mouse_pos, is_selected=(title_nav_idx == 0), input_mode=input_mode)
    settings_hovered = draw_button(screen, "settings", settings_btn, mouse_pos, is_selected=(title_nav_idx == 1), input_mode=input_mode)
    quit_hovered = draw_button(screen, "quit", quit_btn, mouse_pos, is_selected=(title_nav_idx == 2), input_mode=input_mode)

    select_pressed = nav.get("select", False)

    if (clicked and play_hovered) or (select_pressed and title_nav_idx == 0):
        sound.play("ui_select")
        return "player_setup"
    if (clicked and settings_hovered) or (select_pressed and title_nav_idx == 1):
        sound.play("ui_select")
        settings_return_state = "title"
        return "settings"
    if (clicked and quit_hovered) or (select_pressed and title_nav_idx == 2):
        sound.play("ui_select")
        return "quit"

    return "title"

# --------------------
# settings scene
# --------------------
dragging_slider = None

def draw_slider(screen, label, rect, value_pct, mouse_pos, is_selected=False, input_mode="controller"):
    # background box
    pygame.draw.rect(screen, core.card_bg, rect)
    border_color = core.btn_active if is_selected else core.card_border
    border_width = 4 if is_selected else 2
    pygame.draw.rect(screen, border_color, rect, width=border_width)

    # label on left
    txt_surf = core.font_btn.render(label, True, core.text_main)
    screen.blit(txt_surf, (rect.left + 28, rect.centery - txt_surf.get_height() // 2))

    # slider track area on right
    track_w = 200
    track_h = 10
    track_x = rect.right - track_w - 90
    track_y = rect.centery - track_h // 2
    track_rect = pygame.Rect(track_x, track_y, track_w, track_h)

    pygame.draw.rect(screen, (32, 32, 32), track_rect)
    fill_w = int(track_w * (value_pct / 100.0))
    if fill_w > 0:
        fill_rect = pygame.Rect(track_x, track_y, fill_w, track_h)
        pygame.draw.rect(screen, core.ready_green, fill_rect)

    # thumb indicator
    thumb_x = track_x + fill_w
    thumb_rect = pygame.Rect(thumb_x - 6, rect.centery - 16, 12, 32)
    pygame.draw.rect(screen, core.text_main, thumb_rect)

    # percentage number text
    pct_text = f"{int(value_pct)}%"
    pct_surf = core.font_small.render(pct_text, True, core.text_muted)
    screen.blit(pct_surf, (rect.right - 72, rect.centery - pct_surf.get_height() // 2))

    hovered = rect.collidepoint(mouse_pos)
    return hovered, track_rect

def render_settings_screen(screen, mouse_pos, clicked, nav, is_fullscreen, toggle_fs_cb, dt=0.0):
    global confirm_delete_active, settings_nav_idx, dragging_slider
    current_w, current_h = screen.get_size()
    center_x = current_w // 2

    title_surf = core.font_title.render("settings", True, core.text_main)
    title_rect = title_surf.get_rect(center=(center_x, 150))
    screen.blit(title_surf, title_rect)

    save_data = core.load_save()
    sfx_pct = save_data.get("sfx_volume", 100)
    music_pct = save_data.get("music_volume", 70)

    btn_w = 560
    btn_h = 74
    start_y = 210 if settings_return_state == "game" else 250
    gap = 18

    sfx_btn = pygame.Rect(center_x - btn_w // 2, start_y, btn_w, btn_h)
    music_btn = pygame.Rect(center_x - btn_w // 2, start_y + btn_h + gap, btn_w, btn_h)
    fs_btn = pygame.Rect(center_x - btn_w // 2, start_y + 2 * (btn_h + gap), btn_w, btn_h)
    fps_btn = pygame.Rect(center_x - btn_w // 2, start_y + 3 * (btn_h + gap), btn_w, btn_h)

    curr_idx = 4
    skip_btn = None
    buttons = [sfx_btn, music_btn, fs_btn, fps_btn]

    # skip song button only appears when paused in-game
    if settings_return_state == "game":
        skip_btn = pygame.Rect(center_x - btn_w // 2, start_y + curr_idx * (btn_h + gap), btn_w, btn_h)
        buttons.append(skip_btn)
        curr_idx += 1

    del_btn = pygame.Rect(center_x - btn_w // 2, start_y + curr_idx * (btn_h + gap), btn_w, btn_h)
    buttons.append(del_btn)
    curr_idx += 1

    back_btn = pygame.Rect(center_x - btn_w // 2, start_y + curr_idx * (btn_h + gap), btn_w, btn_h)
    buttons.append(back_btn)
    input_mode = nav.get("input_mode", "controller")

    if input_mode == "controller":
        if settings_nav_idx == -1:
            settings_nav_idx = 0
        if nav.get("up"):
            confirm_delete_active = False
            settings_nav_idx = (settings_nav_idx - 1) % len(buttons)
        elif nav.get("down"):
            confirm_delete_active = False
            settings_nav_idx = (settings_nav_idx + 1) % len(buttons)
    else:
        # clear outline if mouse is not hovering a button
        settings_nav_idx = -1
        for i, b in enumerate(buttons):
            if b.collidepoint(mouse_pos):
                settings_nav_idx = i

    # handle slider horizontal adjustments with controller or arrows
    new_sfx = sfx_pct
    new_music = music_pct

    if input_mode == "controller":
        if settings_nav_idx == 0:
            if nav.get("left"):
                new_sfx = max(0, sfx_pct - 5)
                sound.play("ui_click")
            elif nav.get("right"):
                new_sfx = min(100, sfx_pct + 5)
                sound.play("ui_click")
        elif settings_nav_idx == 1:
            if nav.get("left"):
                new_music = max(0, music_pct - 5)
                sound.play("ui_click")
            elif nav.get("right"):
                new_music = min(100, music_pct + 5)
                sound.play("ui_click")

    # draw sliders
    sfx_hovered, sfx_track = draw_slider(screen, "sfx", sfx_btn, sfx_pct, mouse_pos, is_selected=(settings_nav_idx == 0), input_mode=input_mode)
    music_hovered, music_track = draw_slider(screen, "music", music_btn, music_pct, mouse_pos, is_selected=(settings_nav_idx == 1), input_mode=input_mode)

    # mouse slider interaction
    mouse_buttons = pygame.mouse.get_pressed()
    if mouse_buttons[0]:
        if dragging_slider == "sfx" or (clicked and sfx_hovered):
            dragging_slider = "sfx"
            rel_x = max(0, min(sfx_track.width, mouse_pos[0] - sfx_track.x))
            new_sfx = int((rel_x / sfx_track.width) * 100)
        elif dragging_slider == "music" or (clicked and music_hovered):
            dragging_slider = "music"
            rel_x = max(0, min(music_track.width, mouse_pos[0] - music_track.x))
            new_music = int((rel_x / music_track.width) * 100)
    else:
        dragging_slider = None

    # update and save sfx volume
    if new_sfx != sfx_pct:
        save_data["sfx_volume"] = new_sfx
        core.write_save(save_data)
        sound.set_sfx_volume(new_sfx / 100.0)

    # update and save music volume
    if new_music != music_pct:
        save_data["music_volume"] = new_music
        core.write_save(save_data)
        sound.set_music_volume(new_music / 100.0)

    # draw remaining buttons
    fs_label = "fullscreen: on" if is_fullscreen else "fullscreen: off"
    if confirm_delete_active:
        del_label = "ARE YOU SURE?"
        del_color = core.danger_red
    else:
        del_label = "delete save"
        del_color = core.text_main

    fs_hovered = draw_button(screen, fs_label, fs_btn, mouse_pos, is_selected=(settings_nav_idx == 2), input_mode=input_mode)

    show_fps = save_data.get("show_fps", False)
    fps_label = "fps counter: on" if show_fps else "fps counter: off"
    fps_hovered = draw_button(screen, fps_label, fps_btn, mouse_pos, is_selected=(settings_nav_idx == 3), input_mode=input_mode)

    skip_hovered = False
    del_idx = 4
    if skip_btn:
        skip_hovered = draw_button(screen, "skip song", skip_btn, mouse_pos, is_selected=(settings_nav_idx == 4), input_mode=input_mode)
        del_idx = 5

    back_idx = del_idx + 1
    del_hovered = draw_button(screen, del_label, del_btn, mouse_pos, text_color=del_color, is_selected=(settings_nav_idx == del_idx), input_mode=input_mode)
    back_hovered = draw_button(screen, "back", back_btn, mouse_pos, is_selected=(settings_nav_idx == back_idx), input_mode=input_mode)

    select_pressed = nav.get("select", False)
    fs_act = (clicked and fs_hovered) or (select_pressed and settings_nav_idx == 2)
    fps_act = (clicked and fps_hovered) or (select_pressed and settings_nav_idx == 3)
    skip_act = skip_btn and ((clicked and skip_hovered) or (select_pressed and settings_nav_idx == 4))
    del_act = (clicked and del_hovered) or (select_pressed and settings_nav_idx == del_idx)
    back_act = (clicked and back_hovered) or (select_pressed and settings_nav_idx == back_idx)

    if fs_act:
        sound.play("ui_click")
        confirm_delete_active = False
        toggle_fs_cb()
    elif fps_act:
        sound.play("ui_click")
        confirm_delete_active = False
        save_data["show_fps"] = not show_fps
        core.write_save(save_data)
    elif skip_act:
        sound.play("ui_click")
        sound.next_ingame_track()
    elif del_act:
        if not confirm_delete_active:
            sound.play("ui_click")
            confirm_delete_active = True
        else:
            sound.play("ui_select")
            core.delete_save()
            confirm_delete_active = False
            core.show_toast("save file deleted")
    elif back_act:
        sound.play("ui_select")
        confirm_delete_active = False
        return settings_return_state
    elif clicked:
        confirm_delete_active = False

    return "settings"

# --------------------
# player setup scene
# --------------------
def render_player_setup_screen(screen, mouse_pos, clicked, nav, dt=0.0):
    global setup_nav_idx, sway_timer
    sway_timer += dt
    current_w, current_h = screen.get_size()
    center_x = current_w // 2

    title_surf = core.font_title.render("player setup", True, core.text_main)
    title_rect = title_surf.get_rect(center=(center_x, 140))
    screen.blit(title_surf, title_rect)

    box_w = 280
    box_h = 340
    gap = 40
    total_w = 4 * box_w + 3 * gap
    start_x = center_x - total_w // 2
    box_y = current_h // 2 - box_h // 2 - 50

    players = core.get_players()
    player_labels = ["P1", "P2", "P3", "P4"]

    remove_idx = None
    cycle_idx_delta = None
    input_mode = nav.get("input_mode", "controller")

    for idx, label in enumerate(player_labels):
        box_rect = pygame.Rect(start_x + idx * (box_w + gap), box_y, box_w, box_h)
        player_data = players[idx] if idx < len(players) else None

        if player_data and input_mode == "mouse":
            x_rect = pygame.Rect(box_rect.right - 52, box_rect.top + 16, 36, 36)
            left_arrow_rect = pygame.Rect(box_rect.left + 8, box_rect.top + 200, 48, 56)
            right_arrow_rect = pygame.Rect(box_rect.right - 56, box_rect.top + 200, 48, 56)

            if clicked:
                if x_rect.collidepoint(mouse_pos):
                    remove_idx = idx
                elif left_arrow_rect.collidepoint(mouse_pos):
                    cycle_idx_delta = (idx, -1)
                elif right_arrow_rect.collidepoint(mouse_pos):
                    cycle_idx_delta = (idx, 1)

        sway_angle = math.sin(sway_timer * 2.8 + idx * 1.1) * 5.0 if player_data else 0.0
        draw_player_slot(screen, label, box_rect, player_data, mouse_pos, input_mode=input_mode, sway_angle=sway_angle)

    if remove_idx is not None:
        sound.play("ui_click")
        core.remove_player_at(remove_idx)
    elif cycle_idx_delta is not None:
        sound.play("ui_click")
        core.cycle_character_by_index(cycle_idx_delta[0], cycle_idx_delta[1])

    # row under boxes with join hint and setup buttons
    hint_surf = core.font_small.render("hit a button to join!", True, core.text_muted)
    hint_w, hint_h = hint_surf.get_size()
    bot_btn_w = 208
    bot_btn_h = 56
    rounds_btn_w = 240
    rounds_btn_h = 56
    select_btn_w = 220
    select_btn_h = 56
    row_gap = 20

    row_y = box_y + box_h + 18
    screen.blit(hint_surf, (center_x - hint_w // 2, row_y))

    btns_y = row_y + hint_h + 14
    rounds_btn_text = f"{core.total_rounds} rounds"

    if len(players) < 4:
        total_sub_w = rounds_btn_w + row_gap + select_btn_w + row_gap + bot_btn_w
        left_sub_x = center_x - total_sub_w // 2
        rounds_btn = pygame.Rect(left_sub_x, btns_y, rounds_btn_w, rounds_btn_h)
        select_btn = pygame.Rect(left_sub_x + rounds_btn_w + row_gap, btns_y, select_btn_w, select_btn_h)
        bot_btn = pygame.Rect(left_sub_x + rounds_btn_w + row_gap + select_btn_w + row_gap, btns_y, bot_btn_w, bot_btn_h)
    else:
        total_sub_w = rounds_btn_w + row_gap + select_btn_w
        left_sub_x = center_x - total_sub_w // 2
        rounds_btn = pygame.Rect(left_sub_x, btns_y, rounds_btn_w, rounds_btn_h)
        select_btn = pygame.Rect(left_sub_x + rounds_btn_w + row_gap, btns_y, select_btn_w, select_btn_h)
        bot_btn = None

    # big play button underneath options row
    can_play = len(players) >= 2
    play_btn = pygame.Rect(center_x - 260, btns_y + rounds_btn_h + 24, 520, 96)
    back_btn = pygame.Rect(center_x - 180, current_h - 96, 360, 72)

    setup_actions = []
    setup_actions.append(("rounds", rounds_btn))
    setup_actions.append(("select", select_btn))
    if bot_btn:
        setup_actions.append(("bot", bot_btn))
    if can_play:
        setup_actions.append(("play", play_btn))
    setup_actions.append(("back", back_btn))

    if input_mode == "controller":
        if nav.get("down"):
            if setup_nav_idx == -1:
                setup_nav_idx = 0
            else:
                setup_nav_idx = (setup_nav_idx + 1) % len(setup_actions)
        elif nav.get("up"):
            if setup_nav_idx == -1:
                setup_nav_idx = len(setup_actions) - 1
            else:
                setup_nav_idx = (setup_nav_idx - 1) % len(setup_actions)
    else:
        setup_nav_idx = -1
        for i, (action, btn_rect) in enumerate(setup_actions):
            if btn_rect.collidepoint(mouse_pos):
                setup_nav_idx = i

    is_rounds_sel = False
    is_select_sel = False
    is_bot_sel = False
    is_play_sel = False
    is_back_sel = False
    for i, (action, btn_rect) in enumerate(setup_actions):
        if setup_nav_idx == i:
            if action == "rounds":
                is_rounds_sel = True
            elif action == "select":
                is_select_sel = True
            elif action == "bot":
                is_bot_sel = True
            elif action == "play":
                is_play_sel = True
            elif action == "back":
                is_back_sel = True

    # draw rounds toggle button
    rounds_hovered = draw_button(screen, rounds_btn_text, rounds_btn, mouse_pos, is_selected=is_rounds_sel, input_mode=input_mode)

    # draw select button
    select_hovered = draw_button(screen, "select...", select_btn, mouse_pos, is_selected=is_select_sel, input_mode=input_mode)

    # draw add bot button with bot icon on left
    bot_hovered = False
    if bot_btn:
        bot_hovered = draw_icon_button(screen, "add bot", core.bot_btn_icon, bot_btn, mouse_pos, is_selected=is_bot_sel, input_mode=input_mode)

    # draw big play button (greyed out if under 2 players)
    if can_play:
        play_hovered = draw_button(screen, "PLAY", play_btn, mouse_pos, text_color=core.ready_green, is_selected=is_play_sel, input_mode=input_mode)
    else:
        # dimmed oled non-interactive appearance
        pygame.draw.rect(screen, core.card_bg, play_btn)
        pygame.draw.rect(screen, core.card_border, play_btn, width=4)
        play_txt = core.font_btn.render("PLAY", True, core.text_muted)
        screen.blit(play_txt, play_txt.get_rect(center=play_btn.center))
        play_hovered = False

    # draw back button
    back_hovered = draw_button(screen, "back", back_btn, mouse_pos, is_selected=is_back_sel, input_mode=input_mode)

    select_pressed = nav.get("select", False)

    # handle round options cycle
    rounds_act = (clicked and rounds_hovered) or (select_pressed and is_rounds_sel)
    if rounds_act:
        sound.play("ui_click")
        core.cycle_rounds()

    # handle select button
    select_act = (clicked and select_hovered) or (select_pressed and is_select_sel)
    if select_act:
        sound.play("ui_select")
        setup_nav_idx = -1
        return "select_checklist"

    # handle add bot
    if bot_btn:
        bot_act = (clicked and bot_hovered) or (select_pressed and is_bot_sel)
        if bot_act:
            sound.play("ui_click")
            core.add_bot()

    # handle play
    if can_play:
        play_act = (clicked and play_hovered) or (select_pressed and is_play_sel)
        if play_act:
            sound.play("ready")
            setup_nav_idx = -1
            return "game"

    # handle back
    back_act = (clicked and back_hovered) or (select_pressed and is_back_sel)
    if back_act:
        sound.play("ui_select")
        setup_nav_idx = -1
        return "title"

    return "player_setup"

# --------------------
# mode and mess select checklist screen
# --------------------
def render_select_checklist_screen(screen, mouse_pos, clicked, nav, dt=0.0):
    global select_nav_idx, modes_scroll_y, modes_target_scroll_y, messes_scroll_y, messes_target_scroll_y
    global dragging_scrollbar_col, scrollbar_drag_offset
    current_w, current_h = screen.get_size()
    center_x = current_w // 2

    # title
    title_surf = core.font_title.render("select modes and messes", True, core.text_main)
    screen.blit(title_surf, title_surf.get_rect(center=(center_x, 80)))

    # discover modes and messes dynamically
    from game import get_available_minigames, get_available_messes
    minigames = get_available_minigames()
    messes = get_available_messes()

    input_mode = nav.get("input_mode", "controller")
    select_pressed = nav.get("select", False)

    # two columns layout
    col_w = 780
    gap = 80
    left_x = center_x - col_w - gap // 2
    right_x = center_x + gap // 2
    start_y = 170

    # column headers as interactive buttons
    header_h = 52
    modes_header_btn = pygame.Rect(left_x, start_y, col_w, header_h)
    messes_header_btn = pygame.Rect(right_x, start_y, col_w, header_h)

    # list viewport geometry
    view_top = start_y + header_h + 16
    view_bottom = current_h - 110
    view_h = view_bottom - view_top

    row_h = 56
    row_gap = 14
    modes_content_h = len(minigames) * (row_h + row_gap)
    messes_content_h = len(messes) * (row_h + row_gap)
    modes_max_scroll = max(0.0, float(modes_content_h - view_h))
    messes_max_scroll = max(0.0, float(messes_content_h - view_h))

    # scroll wheel routing by mouse x position (left column vs right column)
    scroll_wheel = nav.get("scroll_y", 0)
    if scroll_wheel != 0:
        wheel_step = scroll_wheel * 64.0
        if mouse_pos[0] < center_x:
            modes_target_scroll_y = max(0.0, min(modes_max_scroll, modes_target_scroll_y - wheel_step))
        else:
            messes_target_scroll_y = max(0.0, min(messes_max_scroll, messes_target_scroll_y - wheel_step))

    # scrollbar geometry: thicker 22px bar flush to the right edge of each column
    sb_w = 22
    modes_sb_x = left_x + col_w - sb_w
    messes_sb_x = right_x + col_w - sb_w
    sb_y = view_top
    sb_h = view_h

    modes_track = pygame.Rect(modes_sb_x, sb_y, sb_w, sb_h)
    messes_track = pygame.Rect(messes_sb_x, sb_y, sb_w, sb_h)

    # modes thumb calculations
    if modes_content_h > 0:
        modes_thumb_h = max(44, int((view_h / max(view_h, modes_content_h)) * sb_h))
    else:
        modes_thumb_h = sb_h
    modes_travel = sb_h - modes_thumb_h

    # messes thumb calculations
    if messes_content_h > 0:
        messes_thumb_h = max(44, int((view_h / max(view_h, messes_content_h)) * sb_h))
    else:
        messes_thumb_h = sb_h
    messes_travel = sb_h - messes_thumb_h

    # mouse dragging for scrollbars
    mouse_buttons = pygame.mouse.get_pressed()
    if mouse_buttons[0]:
        if dragging_scrollbar_col is None:
            # check click on modes scrollbar if scrollable
            if modes_max_scroll > 0:
                cur_thumb_y = sb_y + int((modes_scroll_y / modes_max_scroll) * modes_travel)
                m_thumb = pygame.Rect(modes_sb_x, cur_thumb_y, sb_w, modes_thumb_h)
                if clicked and m_thumb.collidepoint(mouse_pos):
                    dragging_scrollbar_col = "modes"
                    scrollbar_drag_offset = mouse_pos[1] - m_thumb.top
                elif clicked and modes_track.collidepoint(mouse_pos):
                    dragging_scrollbar_col = "modes"
                    scrollbar_drag_offset = modes_thumb_h // 2
                    target_top = mouse_pos[1] - scrollbar_drag_offset
                    if modes_travel > 0:
                        ratio = max(0.0, min(1.0, (target_top - sb_y) / float(modes_travel)))
                        modes_target_scroll_y = ratio * modes_max_scroll
                        modes_scroll_y = modes_target_scroll_y

            # check click on messes scrollbar if scrollable
            if messes_max_scroll > 0 and dragging_scrollbar_col is None:
                cur_thumb_y = sb_y + int((messes_scroll_y / messes_max_scroll) * messes_travel)
                ms_thumb = pygame.Rect(messes_sb_x, cur_thumb_y, sb_w, messes_thumb_h)
                if clicked and ms_thumb.collidepoint(mouse_pos):
                    dragging_scrollbar_col = "messes"
                    scrollbar_drag_offset = mouse_pos[1] - ms_thumb.top
                elif clicked and messes_track.collidepoint(mouse_pos):
                    dragging_scrollbar_col = "messes"
                    scrollbar_drag_offset = messes_thumb_h // 2
                    target_top = mouse_pos[1] - scrollbar_drag_offset
                    if messes_travel > 0:
                        ratio = max(0.0, min(1.0, (target_top - sb_y) / float(messes_travel)))
                        messes_target_scroll_y = ratio * messes_max_scroll
                        messes_scroll_y = messes_target_scroll_y
        else:
            # active dragging
            if dragging_scrollbar_col == "modes" and modes_travel > 0:
                target_top = mouse_pos[1] - scrollbar_drag_offset
                ratio = max(0.0, min(1.0, (target_top - sb_y) / float(modes_travel)))
                modes_target_scroll_y = ratio * modes_max_scroll
                modes_scroll_y = modes_target_scroll_y
            elif dragging_scrollbar_col == "messes" and messes_travel > 0:
                target_top = mouse_pos[1] - scrollbar_drag_offset
                ratio = max(0.0, min(1.0, (target_top - sb_y) / float(messes_travel)))
                messes_target_scroll_y = ratio * messes_max_scroll
                messes_scroll_y = messes_target_scroll_y
    else:
        dragging_scrollbar_col = None

    # smooth lerp scrolling
    smooth_factor = 1.0 - math.exp(-18.0 * max(0.001, dt))
    modes_scroll_y += (modes_target_scroll_y - modes_scroll_y) * smooth_factor
    messes_scroll_y += (messes_target_scroll_y - messes_scroll_y) * smooth_factor

    # snap when very close
    if abs(modes_target_scroll_y - modes_scroll_y) < 0.2:
        modes_scroll_y = modes_target_scroll_y
    if abs(messes_target_scroll_y - messes_scroll_y) < 0.2:
        messes_scroll_y = messes_target_scroll_y

    # rows shrink slightly if a scrollbar is visible to leave comfortable margin
    modes_item_w = col_w - (sb_w + 10 if modes_max_scroll > 0 else 0)
    messes_item_w = col_w - (sb_w + 10 if messes_max_scroll > 0 else 0)

    interactive_elements = []

    # headers placed first
    interactive_elements.append(("header_modes", "modes", modes_header_btn))
    interactive_elements.append(("header_messes", "messes", messes_header_btn))

    # minigames checklist items on left column
    for i, mg in enumerate(minigames):
        mg_name = getattr(mg, "name", mg.__name__)
        item_y = view_top + i * (row_h + row_gap) - int(modes_scroll_y)
        item_rect = pygame.Rect(left_x, item_y, modes_item_w, row_h)
        interactive_elements.append(("minigame", mg_name, item_rect))

    # messes checklist items on right column
    for j, ms in enumerate(messes):
        ms_name = getattr(ms, "name", ms.__name__)
        item_y = view_top + j * (row_h + row_gap) - int(messes_scroll_y)
        item_rect = pygame.Rect(right_x, item_y, messes_item_w, row_h)
        interactive_elements.append(("mess", ms_name, item_rect))

    # bottom back button
    back_btn = pygame.Rect(center_x - 180, current_h - 96, 360, 72)
    interactive_elements.append(("back", "back", back_btn))

    num_items = len(interactive_elements)

    # controller navigation with column-specific auto-scroll into view
    if input_mode == "controller":
        if nav.get("down"):
            select_nav_idx = (select_nav_idx + 1) % num_items
        elif nav.get("up"):
            select_nav_idx = (select_nav_idx - 1) % num_items
        elif nav.get("left"):
            curr_elem = interactive_elements[select_nav_idx]
            if curr_elem[0] == "header_messes":
                select_nav_idx = 0
            elif curr_elem[0] == "mess":
                mess_idx = select_nav_idx - (2 + len(minigames))
                target = 2 + min(len(minigames) - 1, max(0, mess_idx))
                select_nav_idx = target
        elif nav.get("right"):
            curr_elem = interactive_elements[select_nav_idx]
            if curr_elem[0] == "header_modes":
                select_nav_idx = 1
            elif curr_elem[0] == "minigame":
                mg_idx = select_nav_idx - 2
                target = 2 + len(minigames) + min(len(messes) - 1, max(0, mg_idx))
                select_nav_idx = target

        # scroll selected item into view
        if 2 <= select_nav_idx < num_items - 1:
            curr_elem = interactive_elements[select_nav_idx]
            sel_rect = curr_elem[2]
            if curr_elem[0] == "minigame":
                if sel_rect.top < view_top:
                    modes_target_scroll_y = max(0.0, modes_target_scroll_y - (view_top - sel_rect.top))
                elif sel_rect.bottom > view_bottom:
                    modes_target_scroll_y = min(modes_max_scroll, modes_target_scroll_y + (sel_rect.bottom - view_bottom))
            elif curr_elem[0] == "mess":
                if sel_rect.top < view_top:
                    messes_target_scroll_y = max(0.0, messes_target_scroll_y - (view_top - sel_rect.top))
                elif sel_rect.bottom > view_bottom:
                    messes_target_scroll_y = min(messes_max_scroll, messes_target_scroll_y + (sel_rect.bottom - view_bottom))
    else:
        select_nav_idx = -1
        for idx, (kind, name, r) in enumerate(interactive_elements):
            if kind in ("header_modes", "header_messes", "back"):
                if r.collidepoint(mouse_pos):
                    select_nav_idx = idx
                    break
            else:
                if view_top <= mouse_pos[1] <= view_bottom and r.collidepoint(mouse_pos):
                    select_nav_idx = idx
                    break

    # render list items with clipping per column
    toggled_item = None
    modes_clip_rect = pygame.Rect(left_x - 10, view_top, col_w + 20, view_h)
    messes_clip_rect = pygame.Rect(right_x - 10, view_top, col_w + 20, view_h)

    for idx, (kind, name, r) in enumerate(interactive_elements):
        is_sel = (select_nav_idx == idx)
        is_hov = (input_mode == "mouse") and (r.collidepoint(mouse_pos) if kind in ("header_modes", "header_messes", "back") else (view_top <= mouse_pos[1] <= view_bottom and r.collidepoint(mouse_pos)))
        is_active = is_hov or (input_mode == "controller" and is_sel)

        if kind == "back":
            back_hov = draw_button(screen, "done", r, mouse_pos, is_selected=is_sel, input_mode=input_mode)
            if (clicked and back_hov) or (select_pressed and is_sel):
                sound.play("ui_select")
                select_nav_idx = 0
                return "player_setup"
            continue

        if kind in ("header_modes", "header_messes"):
            # header toggle-all button appearance
            bg_col = core.btn_hover if is_active else core.card_bg
            pygame.draw.rect(screen, bg_col, r)
            border_col = core.btn_active if is_active else core.card_border
            pygame.draw.rect(screen, border_col, r, width=3)

            is_modes = (kind == "header_modes")
            all_list = [getattr(m, "name", m.__name__) for m in (minigames if is_modes else messes)]
            all_checked = not any(
                (name in core.disabled_minigames if is_modes else name in core.disabled_messes)
                for name in all_list
            )

            # header label
            title_text = "modes" if is_modes else "messes"
            accent_col = core.ready_green if is_modes else (255, 205, 60)
            txt_surf = core.font_medium.render(title_text, True, accent_col)
            screen.blit(txt_surf, (r.left + 20, r.centery - txt_surf.get_height() // 2))

            # toggle status pill text on right
            status_text = "uncheck all" if all_checked else "check all"
            status_surf = core.font_tiny.render(status_text, True, core.text_muted if not is_active else core.text_main)
            screen.blit(status_surf, (r.right - status_surf.get_width() - 20, r.centery - status_surf.get_height() // 2))

            if (clicked and is_hov) or (select_pressed and is_sel):
                toggled_item = (kind, all_list)
            continue

        # only render items that are within or overlap the viewport
        if r.bottom < view_top or r.top > view_bottom:
            continue

        # render item with screen clipping for its specific column
        screen.set_clip(modes_clip_rect if kind == "minigame" else messes_clip_rect)

        # checklist row background
        bg_col = core.btn_hover if is_active else core.card_bg
        pygame.draw.rect(screen, bg_col, r)
        border_col = core.btn_active if is_active else core.card_border
        pygame.draw.rect(screen, border_col, r, width=3)

        # check status
        is_checked = core.is_minigame_enabled(name) if kind == "minigame" else core.is_mess_enabled(name)

        # checkbox box
        cb_size = 32
        cb_rect = pygame.Rect(r.left + 16, r.centery - cb_size // 2, cb_size, cb_size)
        pygame.draw.rect(screen, (24, 24, 28), cb_rect)
        pygame.draw.rect(screen, core.btn_active if is_checked else core.text_muted, cb_rect, width=3)

        # checkmark indicator
        if is_checked:
            inner_rect = pygame.Rect(cb_rect.left + 6, cb_rect.top + 6, cb_size - 12, cb_size - 12)
            pygame.draw.rect(screen, core.ready_green, inner_rect)

        # label text
        txt_col = core.text_main if is_checked else core.text_muted
        label_surf = core.font_small.render(name.lower(), True, txt_col)
        screen.blit(label_surf, (r.left + 64, r.centery - label_surf.get_height() // 2))

        screen.set_clip(None)

        # check click or controller select toggle
        if (clicked and is_hov) or (select_pressed and is_sel):
            toggled_item = (kind, name)

    # render modes scrollbar only if modes content exceeds viewport
    if modes_max_scroll > 0:
        # dark grey background without rounding
        pygame.draw.rect(screen, (34, 36, 42), modes_track)
        # solid white rectangle thumb without rounding
        cur_thumb_y = sb_y + int((modes_scroll_y / modes_max_scroll) * modes_travel)
        modes_thumb_rect = pygame.Rect(modes_sb_x, cur_thumb_y, sb_w, modes_thumb_h)
        pygame.draw.rect(screen, (255, 255, 255), modes_thumb_rect)

    # render messes scrollbar only if messes content exceeds viewport
    if messes_max_scroll > 0:
        # dark grey background without rounding
        pygame.draw.rect(screen, (34, 36, 42), messes_track)
        # solid white rectangle thumb without rounding
        cur_thumb_y = sb_y + int((messes_scroll_y / messes_max_scroll) * messes_travel)
        messes_thumb_rect = pygame.Rect(messes_sb_x, cur_thumb_y, sb_w, messes_thumb_h)
        pygame.draw.rect(screen, (255, 255, 255), messes_thumb_rect)

    if toggled_item:
        sound.play("ui_click")
        t_kind, t_val = toggled_item
        if t_kind == "header_modes":
            core.toggle_all_minigames(t_val)
        elif t_kind == "header_messes":
            core.toggle_all_messes(t_val)
        elif t_kind == "minigame":
            core.toggle_minigame_enabled(t_val)
        else:
            core.toggle_mess_enabled(t_val)

    return "select_checklist"

# --------------------
# game / minigame placeholder scene
# --------------------
def render_game_screen(screen, mouse_pos, clicked, nav, dt=0.0):
    global sway_timer
    sway_timer += dt
    current_w, current_h = screen.get_size()
    center_x = current_w // 2

    title_surf = core.font_title.render("gunnar mess in play", True, core.text_main)
    screen.blit(title_surf, title_surf.get_rect(center=(center_x, 160)))

    # draw joined players with character portraits swaying
    players = core.get_players()
    if players:
        spacing = 220
        total_w = (len(players) - 1) * spacing
        start_px = center_x - total_w // 2
        char_y = current_h // 2 - 80

        for i, p in enumerate(players):
            c_info = core.get_character(p.get("char_idx", 0))
            sway_angle = math.sin(sway_timer * 2.8 + i * 1.1) * 5.0
            c_center = (start_px + i * spacing, char_y + 62)
            c_frame = pygame.Rect(start_px + i * spacing - 62, char_y, 124, 124)
            pygame.draw.rect(screen, core.card_border, c_frame, width=2)

            if c_info and c_info.get("image"):
                rot_img = pygame.transform.rotate(c_info["image"], sway_angle)
                rot_rect = rot_img.get_rect(center=c_center)
                screen.blit(rot_img, rot_rect)

            p_tag = core.font_small.render(f"P{i+1}", True, core.text_muted)
            screen.blit(p_tag, p_tag.get_rect(center=(start_px + i * spacing, char_y + 150)))

    back_btn = pygame.Rect(center_x - 220, current_h - 140, 440, 84)
    input_mode = nav.get("input_mode", "controller")
    back_hovered = draw_button(screen, "back to setup", back_btn, mouse_pos, is_selected=True, input_mode=input_mode)

    if (clicked and back_hovered) or nav.get("select"):
        return "player_setup"

    return "game"
