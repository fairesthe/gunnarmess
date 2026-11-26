import os
import math
import pygame
import core

# pulse animation timer for leading score cards and mess banner
hud_leader_timer = 0.0
mess_pulse_timer = 0.0

# --------------------
# top points hud
# --------------------
def render_points_hud(surf, dt, minigame_scores, score_pop_anims, current_minigame, resolved_characters, player_colors):
    global hud_leader_timer
    if not current_minigame or not getattr(current_minigame, "uses_points", False):
        return

    active_players = core.get_players()
    if not active_players:
        return

    hud_leader_timer += dt

    # find who is currently leading in points
    max_pts = max((minigame_scores.get(i, 0) for i in range(len(active_players))), default=0)
    has_leader = max_pts > 0

    n = len(active_players)
    card_w = 210
    card_h = 68
    gap = 18
    total_w = n * card_w + (n - 1) * gap
    start_x = (core.canvas_width - total_w) // 2
    hud_y = 20

    # smooth white flash sine wave between 0.0 and 1.0
    flash_sine = 0.5 + 0.5 * math.sin(hud_leader_timer * 9.0)

    for i in range(n):
        score_pop_anims[i] = max(0.0, score_pop_anims.get(i, 0.0) - dt * 2.5)
        pop = score_pop_anims.get(i, 0.0)

        cx = start_x + i * (card_w + gap)
        p_color = player_colors[i % len(player_colors)]

        pts = minigame_scores.get(i, 0)
        is_leading = has_leader and (pts == max_pts)

        # scale up and down is reserved strictly for the first place player
        total_scale = 1.0 + (0.08 * (0.5 + 0.5 * math.sin(hud_leader_timer * 5.0)) if is_leading else 0.0)
        cw = int(card_w * total_scale)
        ch = int(card_h * total_scale)
        card_rect = pygame.Rect(cx - (cw - card_w) // 2, hud_y - (ch - card_h) // 2, cw, ch)

        # flash between white and the player's accent color
        if pop > 0 or is_leading:
            # combine pop flash with leader rhythmic white flash
            blend = min(1.0, pop * 0.85 + (flash_sine * 0.7 if is_leading else 0.0))
            border_r = int(p_color[0] + (255 - p_color[0]) * blend)
            border_g = int(p_color[1] + (255 - p_color[1]) * blend)
            border_b = int(p_color[2] + (255 - p_color[2]) * blend)
            border_col = (border_r, border_g, border_b)
            border_w = 5 if (pop > 0 or is_leading) else 3
            bg_col = (28, 28, 34, 240) if is_leading else (18, 18, 22, 230)
        else:
            border_col = p_color
            border_w = 3
            bg_col = (10, 10, 10, 230)

        card_surf = pygame.Surface((cw, ch), pygame.SRCALPHA)
        card_surf.fill(bg_col)
        pygame.draw.rect(card_surf, border_col, (0, 0, cw, ch), width=border_w)
        surf.blit(card_surf, card_rect.topleft)

        # large resolved character icon or color square
        icon_size = 46
        c_idx = resolved_characters.get(i, 0)
        c_info = core.get_character(c_idx)
        icon_x = card_rect.left + 12
        icon_y = card_rect.centery - icon_size // 2

        if c_info and c_info.get("image"):
            scaled_icon = pygame.transform.scale(c_info["image"], (icon_size, icon_size))
            surf.blit(scaled_icon, (icon_x, icon_y))
            pygame.draw.rect(surf, border_col, (icon_x, icon_y, icon_size, icon_size), width=2)
        else:
            pygame.draw.rect(surf, p_color, (icon_x, icon_y, icon_size, icon_size))

        # player tag
        p_info = active_players[i]
        tag_str = "BOT" if p_info.get("type") == "bot" else f"P{i + 1}"
        tag_txt = core.font_small.render(tag_str, True, core.text_muted if not is_leading else (240, 240, 250))
        surf.blit(tag_txt, (icon_x + icon_size + 10, card_rect.centery - tag_txt.get_height() // 2))

        # points count text using font_medium so it never overlaps tags or edges
        pts_col = (255, 255, 255) if (pop > 0.1 or is_leading) else (245, 245, 245)
        pts_txt = core.font_medium.render(str(pts), True, pts_col)
        pts_x = card_rect.right - 14 - pts_txt.get_width()
        surf.blit(pts_txt, (pts_x, card_rect.centery - pts_txt.get_height() // 2))

    # show target goal banner
    target = getattr(current_minigame, "target_score", None)
    if target:
        sub_txt = core.font_small.render(f"FIRST TO {target} GOALS", True, core.text_muted)
        pill_w = sub_txt.get_width() + 32
        pill_h = sub_txt.get_height() + 10
        pill_rect = pygame.Rect(core.canvas_width // 2 - pill_w // 2, hud_y + card_h + 8, pill_w, pill_h)
        pill_surf = pygame.Surface((pill_w, pill_h), pygame.SRCALPHA)
        pill_surf.fill((16, 20, 26, 210))
        pygame.draw.rect(pill_surf, core.card_border, (0, 0, pill_w, pill_h), width=2)
        surf.blit(pill_surf, pill_rect.topleft)
        surf.blit(sub_txt, sub_txt.get_rect(center=pill_rect.center))

# --------------------
# render intro banner
# --------------------
def render_intro_banner(surf, dt, banner_timer, current_minigame, current_mess):
    banner_w = 1140
    banner_h = 220
    center_x = core.canvas_width // 2
    banner_y = core.canvas_height // 2 - banner_h // 2

    if banner_timer < 0.45:
        ratio = banner_timer / 0.45
        ease = 1.0 - (1.0 - ratio) ** 3
        start_x = -banner_w // 2
        dest_x = center_x - 120
        banner_x = start_x + (dest_x - start_x) * ease
    elif banner_timer < 1.95:
        ratio = (banner_timer - 0.45) / 1.5
        banner_x = (center_x - 120) + 240 * ratio
    elif banner_timer < 2.45:
        ratio = (banner_timer - 1.95) / 0.5
        ease = ratio ** 3
        start_x = center_x + 120
        dest_x = core.canvas_width + banner_w // 2
        banner_x = start_x + (dest_x - start_x) * ease
    else:
        return "playing"

    banner_rect = pygame.Rect(int(banner_x - banner_w // 2), banner_y, banner_w, banner_h)
    shadow_rect = banner_rect.move(0, 10)
    shadow_surf = pygame.Surface((banner_w, banner_h), pygame.SRCALPHA)
    shadow_surf.fill((10, 12, 16, 170))
    surf.blit(shadow_surf, shadow_rect)

    pygame.draw.rect(surf, core.card_bg, banner_rect)
    pygame.draw.rect(surf, core.btn_active, banner_rect, width=6)
    pygame.draw.rect(surf, core.card_border, banner_rect, width=2)

    game_title = getattr(current_minigame, "name", "minigame").upper()
    game_desc = getattr(current_minigame, "description", "")

    title_surf = core.font_title.render(game_title, True, core.text_main)
    desc_surf = core.font_small.render(game_desc, True, core.text_muted)

    surf.blit(title_surf, title_surf.get_rect(center=(banner_rect.centerx, banner_rect.top + 70)))
    surf.blit(desc_surf, desc_surf.get_rect(center=(banner_rect.centerx, banner_rect.top + 144)))

    return "intro"

# preallocated victory zoom buffer avoids reallocating 1080p surfaces every frame
victory_zoom_buf = None

# --------------------
# render victory zoom in
# --------------------
def render_victory_zoom(surf, scene_surf, dt, victory_timer, winner_data, get_shake_offset_func):
    global victory_zoom_buf
    zoom_ratio = min(1.0, victory_timer / 1.0)
    ease = 1.0 - (1.0 - zoom_ratio) ** 2
    # deeper zoom in to focus dramatically on the winner
    zoom = 1.0 + 1.25 * ease

    win_x = core.canvas_width // 2
    win_y = core.canvas_height // 2
    if winner_data and "body" in winner_data:
        win_x = int(winner_data["body"].position.x)
        win_y = int(winner_data["body"].position.y)

    crop_w = int(core.canvas_width / zoom)
    crop_h = int(core.canvas_height / zoom)
    crop_x = max(0, min(core.canvas_width - crop_w, win_x - crop_w // 2))
    crop_y = max(0, min(core.canvas_height - crop_h, win_y - crop_h // 2))

    if victory_zoom_buf is None:
        victory_zoom_buf = pygame.Surface((core.canvas_width, core.canvas_height))

    sub = scene_surf.subsurface((crop_x, crop_y, crop_w, crop_h))
    pygame.transform.scale(sub, (core.canvas_width, core.canvas_height), victory_zoom_buf)
    ox, oy = get_shake_offset_func(dt)
    if ox != 0 or oy != 0:
        surf.fill(core.bg_dark)
    surf.blit(victory_zoom_buf, (ox, oy))

    center_x = core.canvas_width // 2
    badge_w = 640
    badge_h = 130
    badge_rect = pygame.Rect(center_x - badge_w // 2, 80, badge_w, badge_h)

    pygame.draw.rect(surf, core.card_bg, badge_rect)
    winner_color = winner_data["color"] if winner_data else core.btn_active
    pygame.draw.rect(surf, winner_color, badge_rect, width=6)

    if winner_data:
        w_tag = winner_data.get("tag", "P1")
        win_text = f"{w_tag} WON!"
    else:
        win_text = "DRAW!"

    win_surf = core.font_title.render(win_text, True, winner_color)
    surf.blit(win_surf, win_surf.get_rect(center=badge_rect.center))

# --------------------
# dash cooldown indicators under players
# --------------------
def render_dash_hud(surf, dt, player_bodies, current_mess):
    cooldown_max = getattr(current_mess, "dash_cooldown", 5.0)
    if cooldown_max <= 0:
        return

    bar_w = 68
    bar_h = 10

    # only render for alive players whose dash is recharging
    for p in player_bodies:
        if not p.get("alive"):
            continue
        timer = p.get("dash_cooldown_timer", 0.0)
        if timer <= 0.02:
            continue

        body = p.get("body")
        if not body:
            continue

        px = int(body.position.x)
        py = int(body.position.y)
        pradius = int(p.get("radius", 24))

        # position bar centered right below the player
        bar_x = px - (bar_w // 2)
        bar_y = py + pradius + 12

        # dark background backing
        bg_rect = pygame.Rect(bar_x, bar_y, bar_w, bar_h)
        pygame.draw.rect(surf, (12, 12, 12), bg_rect)
        pygame.draw.rect(surf, (36, 36, 36), bg_rect, width=1)

        # fill amount showing recharge progress
        ratio = max(0.0, min(1.0, (cooldown_max - timer) / cooldown_max))
        fill_w = int((bar_w - 2) * ratio)
        if fill_w > 0:
            fill_rect = pygame.Rect(bar_x + 1, bar_y + 1, fill_w, bar_h - 2)
            pygame.draw.rect(surf, p.get("color", (255, 255, 255)), fill_rect)

        # tiny countdown label below bar
        time_text = f"{timer:.1f}s"
        txt_surf = getattr(core, "font_tiny", core.font_small).render(time_text, True, core.text_main)
        txt_rect = txt_surf.get_rect(midtop=(px, bar_y + bar_h + 3))
        surf.blit(txt_surf, txt_rect)

# --------------------
# active mess bottom right hud box
# --------------------
mess_gui_images = {}

def load_mess_gui_images():
    global mess_gui_images
    if mess_gui_images:
        return mess_gui_images

    gui_dir = os.path.join(core.res_dir, "messes", "gui")
    if not os.path.exists(gui_dir):
        return mess_gui_images

    for fn in os.listdir(gui_dir):
        if fn.endswith(".png"):
            key = fn[:-4].lower()
            img_path = os.path.join(gui_dir, fn)
            try:
                raw = pygame.image.load(img_path)
                surf = pygame.Surface(raw.get_size(), pygame.SRCALPHA)
                surf.blit(raw, (0, 0))
                # 2x crisp pixel scaling for canvas
                scaled = pygame.transform.scale(surf, (raw.get_width() * 2, raw.get_height() * 2))
                mess_gui_images[key] = scaled
            except Exception:
                pass
    return mess_gui_images

def get_mess_gui_image(current_mess):
    if not current_mess:
        return None

    if hasattr(current_mess, "gui_img") and current_mess.gui_img:
        return current_mess.gui_img

    images = load_mess_gui_images()
    if not images:
        return None

    mod_name = getattr(current_mess, "__name__", "").split(".")[-1].lower()
    name = getattr(current_mess, "name", "").lower()

    for key, img in images.items():
        if key in mod_name or key in name:
            return img

    return None

def render_mess_hud(surf, dt, current_mess, intro_timer=None):
    global mess_pulse_timer
    if not current_mess:
        return
    mess_name = getattr(current_mess, "name", "").strip().lower()
    if not mess_name or mess_name == "normal":
        return

    gui_img = get_mess_gui_image(current_mess)
    if not gui_img:
        return

    mess_pulse_timer += dt

    # gentle sine scaling up and down
    scale = 1.0 + 0.05 * math.sin(mess_pulse_timer * 4.2)
    orig_w, orig_h = gui_img.get_size()
    scaled_w = max(2, int(orig_w * scale))
    scaled_h = max(2, int(orig_h * scale))
    scaled_img = pygame.transform.scale(gui_img, (scaled_w, scaled_h))

    margin_r = 36
    margin_b = 36
    center_x = core.canvas_width - orig_w // 2 - margin_r
    target_center_y = core.canvas_height - orig_h // 2 - margin_b
    start_center_y = core.canvas_height + orig_h // 2 + 20

    # slide up from bottom animation during intro
    if intro_timer is not None and intro_timer < 0.90:
        ratio = min(1.0, max(0.0, (intro_timer - 0.12) / 0.65))
        ease = 1.0 - (1.0 - ratio) ** 3
        center_y = int(start_center_y + (target_center_y - start_center_y) * ease)
    else:
        center_y = target_center_y

    rect = scaled_img.get_rect(center=(center_x, center_y))
    surf.blit(scaled_img, rect)
