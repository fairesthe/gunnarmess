import os
import random
import pygame
import core

# --------------------
# audio playback manager
# --------------------
sounds = {}
sfx_enabled = True
master_volume = 1.0
sfx_volume = 1.0
music_volume = 0.70

# music playlist tracking
music_mode = "menu"
title_track = None
ingame_playlist = []
playlist_index = 0
music_end_event = pygame.USEREVENT + 10

# --------------------
# load audio clips
# --------------------
def init_audio():
    global sounds
    if not pygame.mixer.get_init():
        try:
            pygame.mixer.init()
        except Exception:
            return

    try:
        pygame.mixer.set_num_channels(24)
    except Exception:
        pass

    sound_files = {
        "clang": "clang.mp3",
        "explosion": "explosion.wav",
        "goal_buzzer": "goal_buzzer.wav",
        "luna_jump": "luna_jump.wav",
        "ready": "ready.wav",
        "sizzle": "sizzle.wav",
        "smack": "smack.wav",
        "ui_click": "ui-click.wav",
        "ui_select": "ui_select.wav",
        "whoosh": "whoosh.wav"
    }

    base_dir = os.path.join(core.res_dir, "sounds")
    for key, filename in sound_files.items():
        filepath = os.path.join(base_dir, filename)
        if os.path.exists(filepath):
            try:
                snd = pygame.mixer.Sound(filepath)
                # default per-clip volume balancing
                if key == "sizzle":
                    snd.set_volume(0.55)
                elif key == "clang":
                    snd.set_volume(0.60)
                elif key == "explosion":
                    snd.set_volume(0.85)
                elif key == "whoosh":
                    snd.set_volume(1.0)
                elif key == "ui_click":
                    snd.set_volume(0.50)
                elif key == "ui_select":
                    snd.set_volume(0.65)
                else:
                    snd.set_volume(0.80)
                sounds[key] = snd
            except Exception:
                pass

    # load saved volume settings
    save_data = core.load_save()
    set_sfx_volume(save_data.get("sfx_volume", 100) / 100.0)
    set_music_volume(save_data.get("music_volume", 70) / 100.0)

    # initialize background music track if present
    start_bgm()

# --------------------
# volume controls
# --------------------
def set_sfx_volume(val):
    global sfx_volume
    sfx_volume = max(0.0, min(1.0, float(val)))
    update_sizzle_volume(0.55)

def set_music_volume(val):
    global music_volume
    music_volume = max(0.0, min(1.0, float(val)))
    try:
        pygame.mixer.music.set_volume(music_volume)
    except Exception:
        pass

# --------------------
# trigger sound playback
# --------------------
def play(name, volume=1.0):
    if not sfx_enabled or sfx_volume <= 0.001:
        return None
    snd = sounds.get(name)
    if snd:
        try:
            ch = snd.play()
            eff_vol = volume * master_volume * sfx_volume
            if ch:
                ch.set_volume(eff_vol)
            return ch
        except Exception:
            return None
    return None

def stop(name):
    snd = sounds.get(name)
    if snd:
        try:
            snd.stop()
        except Exception:
            pass

# --------------------
# background music playback & playlist
# --------------------
def scan_music_tracks():
    global title_track, ingame_playlist
    music_dir = os.path.join(core.res_dir, "music")
    all_tracks = []
    if os.path.exists(music_dir):
        for f in os.listdir(music_dir):
            if f.lower().endswith(".mp3") or f.lower().endswith(".ogg") or f.lower().endswith(".wav"):
                full_audio = os.path.join(music_dir, f)
                base_name = os.path.splitext(f)[0]
                art_png = os.path.join(music_dir, base_name + ".png")
                art_jpg = os.path.join(music_dir, base_name + ".jpg")
                art_path = art_png if os.path.exists(art_png) else (art_jpg if os.path.exists(art_jpg) else None)
                all_tracks.append({
                    "path": full_audio,
                    "title": base_name,
                    "art": art_path
                })

    # isolate first song (blood drain breakcore) for title screen
    title_cand = None
    ingame = []
    for t in all_tracks:
        if "blood drain" in t["title"].lower() and title_cand is None:
            title_cand = t
        else:
            ingame.append(t)

    if title_cand is None and all_tracks:
        title_cand = all_tracks[0]
        ingame = all_tracks[1:]

    title_track = title_cand
    random.shuffle(ingame)
    ingame_playlist = ingame

def play_track(track_info, show_toast_banner=True):
    if not track_info:
        return
    try:
        pygame.mixer.music.set_endevent(music_end_event)
        pygame.mixer.music.load(track_info["path"])
        pygame.mixer.music.set_volume(music_volume)
        pygame.mixer.music.play()
        if show_toast_banner:
            show_current_track_toast(track_info)
    except Exception:
        pass

def show_current_track_toast(track_info=None):
    if track_info is None:
        track_info = title_track if music_mode == "menu" else (ingame_playlist[playlist_index] if ingame_playlist else None)
    if track_info:
        core.show_toast(track_info["title"], duration=4.5, accent_color=(255, 255, 255), icon=track_info.get("art"), preserve=True)

def play_title_music(show_toast_banner=True):
    global music_mode
    if not title_track:
        scan_music_tracks()
    music_mode = "menu"
    play_track(title_track, show_toast_banner=show_toast_banner)

def play_ingame_music():
    global music_mode, playlist_index
    if not ingame_playlist:
        scan_music_tracks()
    music_mode = "game"
    if ingame_playlist:
        playlist_index = 0
        play_track(ingame_playlist[0])

def next_ingame_track():
    global playlist_index
    if not ingame_playlist:
        scan_music_tracks()
    if not ingame_playlist:
        return
    playlist_index = (playlist_index + 1) % len(ingame_playlist)
    play_track(ingame_playlist[playlist_index])

def set_music_mode(mode):
    global music_mode
    if mode == music_mode:
        return
    if mode == "menu":
        play_title_music()
    elif mode == "game":
        play_ingame_music()

def start_bgm():
    # start title music on boot without showing the toast yet during splash screen
    play_title_music(show_toast_banner=False)

def ensure_bgm():
    try:
        if not pygame.mixer.music.get_busy():
            if music_mode == "menu":
                play_title_music()
            else:
                next_ingame_track()
    except Exception:
        pass

def handle_music_event(event):
    if event.type == music_end_event:
        if music_mode == "menu":
            play_title_music()
        else:
            next_ingame_track()
        return True
    return False

# --------------------
# pause / resume / stop sounds
# --------------------
def pause_all(pause_music=False):
    try:
        pygame.mixer.pause()
        if pause_music:
            pygame.mixer.music.pause()
    except Exception:
        pass

def resume_all():
    try:
        pygame.mixer.unpause()
        try:
            pygame.mixer.music.unpause()
        except Exception:
            pass
        ensure_bgm()
    except Exception:
        pass

def stop_sfx():
    global sizzle_channel
    try:
        pygame.mixer.stop()
    except Exception:
        pass
    stop("sizzle")
    stop_sizzle()
    sizzle_channel = None

def stop_all():
    global sizzle_channel
    try:
        pygame.mixer.stop()
        pygame.mixer.music.stop()
    except Exception:
        pass
    stop("sizzle")
    stop_sizzle()
    sizzle_channel = None

# --------------------
# looping sizzle channel for hot potato fuse
# --------------------
sizzle_channel = None

def start_sizzle(volume=0.55):
    global sizzle_channel
    if not sfx_enabled or sfx_volume <= 0.001:
        return
    snd = sounds.get("sizzle")
    if not snd:
        return
    if sizzle_channel is None or not sizzle_channel.get_busy():
        try:
            sizzle_channel = snd.play(loops=-1)
            if sizzle_channel:
                sizzle_channel.set_volume(volume * master_volume * sfx_volume)
        except Exception:
            pass

def update_sizzle_volume(vol):
    global sizzle_channel
    if sizzle_channel and sizzle_channel.get_busy():
        try:
            sizzle_channel.set_volume(max(0.0, min(1.0, vol * master_volume * sfx_volume)))
        except Exception:
            pass

def stop_sizzle():
    global sizzle_channel
    if sizzle_channel and sizzle_channel.get_busy():
        try:
            sizzle_channel.stop()
        except Exception:
            pass
    sizzle_channel = None
