import pygame
import core
import menus

# --------------------
# pause menu state
# --------------------
is_paused = False
pause_nav_idx = 0

def toggle_pause():
    global is_paused, pause_nav_idx
    is_paused = not is_paused
    pause_nav_idx = 0
    import sound
    if is_paused:
        sound.pause_all(pause_music=False)
    else:
        sound.resume_all()

def resume():
    global is_paused
    is_paused = False
    import sound
    sound.resume_all()

# --------------------
# pause menu rendering and interaction
# --------------------
def render_pause_menu(surf, mouse_pos, clicked, nav):
    global is_paused, pause_nav_idx

    dim_overlay = pygame.Surface((core.canvas_width, core.canvas_height), pygame.SRCALPHA)
    dim_overlay.fill((0, 0, 0, 215))
    surf.blit(dim_overlay, (0, 0))

    center_x = core.canvas_width // 2
    center_y = core.canvas_height // 2

    card_w = 520
    card_h = 440
    card_rect = pygame.Rect(center_x - card_w // 2, center_y - card_h // 2, card_w, card_h)

    pygame.draw.rect(surf, core.card_bg, card_rect)
    pygame.draw.rect(surf, core.card_border, card_rect, width=4)

    title_surf = core.font_title.render("paused", True, core.text_main)
    surf.blit(title_surf, title_surf.get_rect(center=(center_x, card_rect.top + 72)))

    btn_w = 420
    btn_h = 76
    btn_gap = 20
    first_btn_y = card_rect.top + 144

    resume_btn = pygame.Rect(center_x - btn_w // 2, first_btn_y, btn_w, btn_h)
    settings_btn = pygame.Rect(center_x - btn_w // 2, first_btn_y + btn_h + btn_gap, btn_w, btn_h)
    menu_btn = pygame.Rect(center_x - btn_w // 2, first_btn_y + 2 * (btn_h + btn_gap), btn_w, btn_h)
    buttons = [resume_btn, settings_btn, menu_btn]

    input_mode = nav.get("input_mode", "controller")

    if input_mode == "controller":
        if pause_nav_idx == -1:
            pause_nav_idx = 0
        if nav.get("up"):
            pause_nav_idx = (pause_nav_idx - 1) % len(buttons)
        elif nav.get("down"):
            pause_nav_idx = (pause_nav_idx + 1) % len(buttons)
    else:
        pause_nav_idx = -1
        for i, b in enumerate(buttons):
            if b.collidepoint(mouse_pos):
                pause_nav_idx = i

    resume_hovered = menus.draw_button(surf, "resume", resume_btn, mouse_pos, is_selected=(pause_nav_idx == 0), input_mode=input_mode)
    settings_hovered = menus.draw_button(surf, "settings", settings_btn, mouse_pos, is_selected=(pause_nav_idx == 1), input_mode=input_mode)
    menu_hovered = menus.draw_button(surf, "back to menu", menu_btn, mouse_pos, is_selected=(pause_nav_idx == 2), input_mode=input_mode)

    select_pressed = nav.get("select", False)
    resume_act = (clicked and resume_hovered) or (select_pressed and pause_nav_idx == 0)
    settings_act = (clicked and settings_hovered) or (select_pressed and pause_nav_idx == 1)
    menu_act = (clicked and menu_hovered) or (select_pressed and pause_nav_idx == 2)

    import sound
    if resume_act:
        sound.play("ui_select")
        is_paused = False
        sound.resume_all()
        return "game"
    elif settings_act:
        sound.play("ui_select")
        menus.settings_return_state = "game"
        return "settings"
    elif menu_act:
        sound.play("ui_select")
        is_paused = False
        sound.stop_sfx()
        sound.ensure_bgm()
        return "title"

    return "game"
