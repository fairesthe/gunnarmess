import math
import pygame
import core
import menus

# --------------------
# render leaderboard screen
# --------------------
def render_leaderboard(surf, mouse_pos, clicked, nav, dt, player_scores, resolved_characters,
                       leaderboard_card_y, leaderboard_timer, current_round, winner_data,
                       start_next_minigame_callback, player_colors, rank_colors,
                       player_last_scored_round=None):
    surf.fill(core.bg_dark)
    center_x = core.canvas_width // 2

    title_surf = core.font_title.render("LEADERBOARD", True, core.text_main)
    surf.blit(title_surf, title_surf.get_rect(center=(center_x, 80)))

    # round progress indicator
    round_txt = f"ROUND {current_round} / {core.total_rounds}"
    round_surf = core.font_btn.render(round_txt, True, (255, 235, 50))
    surf.blit(round_surf, round_surf.get_rect(center=(center_x, 136)))

    active_players = core.get_players()
    bot_counter = 0
    bot_labels = {}
    for i, p in enumerate(active_players):
        if p.get("type") == "bot":
            bot_counter += 1
            bot_labels[i] = f"BOT {bot_counter}"
        else:
            bot_labels[i] = f"PLAYER {i + 1}"

    if player_last_scored_round is None:
        player_last_scored_round = {}

    standings = []
    for i, p in enumerate(active_players):
        standings.append({
            "slot_idx": i,
            "player_info": p,
            "score": player_scores.get(i, 0),
            "last_scored": player_last_scored_round.get(i, 0)
        })
    # sort by highest score, breaking ties by whoever scored most recently
    standings.sort(key=lambda s: (s["score"], s["last_scored"]), reverse=True)

    card_w = 880
    card_h = 92
    card_gap = 16
    start_y = 176

    # identify point winner from latest round
    point_winner_slot = winner_data.get("slot_idx") if winner_data else None

    # sine pulse for winner card
    pulse = math.sin(leaderboard_timer * 7.5)
    pulse_norm = 0.5 + 0.5 * pulse

    for rank, entry in enumerate(standings):
        slot = entry["slot_idx"]
        p_info = entry["player_info"]
        score = entry["score"]

        # animate card sliding to its target rank position
        target_y = float(start_y + rank * (card_h + card_gap))
        curr_y = leaderboard_card_y.get(slot, target_y)
        curr_y += (target_y - curr_y) * min(1.0, dt * 7.0)
        leaderboard_card_y[slot] = curr_y

        is_point_winner = (point_winner_slot is not None and slot == point_winner_slot)

        if is_point_winner:
            # sine expansion of card dimensions
            grow_w = int(24 * pulse_norm)
            grow_h = int(10 * pulse_norm)
            cur_card_w = card_w + grow_w
            cur_card_h = card_h + grow_h
            card_rect = pygame.Rect(center_x - cur_card_w // 2, int(curr_y) - grow_h // 2, cur_card_w, cur_card_h)

            # pulsating glow between player color and bright yellow
            p_color = player_colors[slot % len(player_colors)]
            border_col = (
                int(p_color[0] + (255 - p_color[0]) * pulse_norm),
                int(p_color[1] + (240 - p_color[1]) * pulse_norm),
                int(p_color[2] + (80 - p_color[2]) * pulse_norm)
            )
            border_width = 5
            card_bg_col = (20, 20, 20)
        else:
            card_rect = pygame.Rect(center_x - card_w // 2, int(curr_y), card_w, card_h)
            border_col = core.card_border
            border_width = 3
            card_bg_col = core.card_bg

        pygame.draw.rect(surf, card_bg_col, card_rect)
        pygame.draw.rect(surf, border_col, card_rect, width=border_width)

        # left rank ribbon
        rank_col = rank_colors[min(rank, len(rank_colors) - 1)]
        ribbon_w = 88 if not is_point_winner else 94
        ribbon_rect = pygame.Rect(card_rect.left, card_rect.top, ribbon_w, card_rect.height)
        pygame.draw.rect(surf, rank_col, ribbon_rect)
        rank_num_surf = core.font_btn.render(f"#{rank + 1}", True, core.bg_dark)
        surf.blit(rank_num_surf, rank_num_surf.get_rect(center=ribbon_rect.center))

        # character portrait with resolved mystery fruit
        resolved_idx = resolved_characters.get(slot, p_info.get("char_idx", 0))
        c_info = core.get_character(resolved_idx)
        if (not c_info) or c_info.get("id") in ("random", "mystery"):
            playable = [i for i, c in enumerate(core.get_roster()) if c["id"] not in ("random", "mystery")]
            if playable:
                c_info = core.get_character(playable[slot % len(playable)])

        portrait_center = (card_rect.left + 154, card_rect.centery)
        if c_info and c_info.get("image"):
            p_size = 74 if not is_point_winner else 80
            small_img = pygame.transform.scale(c_info["image"], (p_size, p_size))
            surf.blit(small_img, small_img.get_rect(center=portrait_center))

        tag_str = bot_labels.get(slot, f"PLAYER {slot + 1}")
        tag_color = core.text_main if not is_point_winner else (255, 255, 255)
        tag_surf = core.font_btn.render(tag_str, True, tag_color)
        surf.blit(tag_surf, (card_rect.left + 220, card_rect.centery - tag_surf.get_height() // 2))

        # score count on right with point winner indicator
        score_word = "WIN" if score == 1 else "WINS"
        score_surf = core.font_btn.render(f"{score} {score_word}", True, rank_col)
        score_x = card_rect.right - score_surf.get_width() - 36
        surf.blit(score_surf, (score_x, card_rect.centery - score_surf.get_height() // 2))

        if is_point_winner:
            point_tag = core.font_small.render("+1 PT", True, (255, 235, 50))
            surf.blit(point_tag, (score_x - point_tag.get_width() - 20, card_rect.centery - point_tag.get_height() // 2))

    is_match_over = (current_round >= core.total_rounds)

    # animated loading spinner in bottom right
    spinner_angle = leaderboard_timer * 360.0
    spinner_cx = core.canvas_width - 80
    spinner_cy = core.canvas_height - 80
    if core.spinner_img:
        rot_spinner = pygame.transform.rotate(core.spinner_img, -spinner_angle)
        surf.blit(rot_spinner, rot_spinner.get_rect(center=(spinner_cx, spinner_cy)))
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
            pygame.draw.circle(surf, dot_col, (int(spinner_cx + dx), int(spinner_cy + dy)), dot_r)

    if not is_match_over:
        time_left = max(1, int(math.ceil(3.6 - leaderboard_timer)))
        timer_txt = core.font_small.render(f"NEXT MINIGAME IN {time_left}...", True, core.text_muted)
        surf.blit(timer_txt, timer_txt.get_rect(center=(center_x, core.canvas_height - 90)))

        skip_requested = clicked or nav.get("select", False)
        if leaderboard_timer >= 3.6 or skip_requested:
            start_next_minigame_callback()
        return "game"

    # overall match winner presentation
    top_entry = standings[0] if standings else None
    if top_entry:
        top_slot = top_entry["slot_idx"]
        top_pinfo = top_entry["player_info"]
        top_label = bot_labels.get(top_slot, f"PLAYER {top_slot + 1}")
        top_char_idx = resolved_characters.get(top_slot, top_pinfo.get("char_idx", 0))
        top_cinfo = core.get_character(top_char_idx)
        if (not top_cinfo) or top_cinfo.get("id") in ("random", "mystery"):
            playable = [i for i, c in enumerate(core.get_roster()) if c["id"] not in ("random", "mystery")]
            if playable:
                top_cinfo = core.get_character(playable[top_slot % len(playable)])

        win_txt_str = f"{top_label} WINS!"
        win_txt_surf = core.font_title.render(win_txt_str, True, (255, 235, 50))
        txt_w, txt_h = win_txt_surf.get_size()

        icon_size = 92
        gap = 26
        combined_w = icon_size + gap + txt_w
        start_x = center_x - combined_w // 2
        row_y = 690

        # draw resolved character icon with glow ring
        icon_center = (start_x + icon_size // 2, row_y)
        pygame.draw.circle(surf, (10, 12, 16, 170), icon_center, icon_size // 2 + 8)
        pygame.draw.circle(surf, (255, 235, 50), icon_center, icon_size // 2 + 5, width=4)

        if top_cinfo and top_cinfo.get("image"):
            win_img = pygame.transform.scale(top_cinfo["image"], (icon_size, icon_size))
            surf.blit(win_img, win_img.get_rect(center=icon_center))
        else:
            pygame.draw.circle(surf, core.btn_active, icon_center, icon_size // 2)

        # draw winner text
        txt_rect = win_txt_surf.get_rect(midleft=(start_x + icon_size + gap, row_y))
        surf.blit(win_txt_surf, txt_rect)

    # back to menu button below
    input_mode = nav.get("input_mode", "controller")
    menu_btn = pygame.Rect(center_x - 220, 800, 440, 76)
    menu_hovered = menus.draw_button(surf, "back to menu", menu_btn, mouse_pos, is_selected=True, input_mode=input_mode)

    select_pressed = nav.get("select", False)
    menu_act = (clicked and menu_hovered) or select_pressed
    if menu_act:
        return "title"

    return "game"
