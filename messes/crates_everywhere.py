import os
import math
import random
import pygame
import pymunk
import core
from minigames.common import (
    spawn_arena_crates,
    update_crates_physics,
    render_arena_crates
)

# --------------------
# mess metadata
# --------------------
name = "Crates everywhere!"
description = "crates flood the arena as portable cover and obstacles"
accent_color = (210, 140, 60)
weight = 12.0

# --------------------
# crates state
# --------------------
crates_data = {
    "crates": [],
    "active": False
}

# --------------------
# round initialization
# --------------------
def init_round(space, active_players):
    crates_data["active"] = True
    cleanup(space)
    # spawn a generous pack of crates across the arena
    crates_data["crates"] = spawn_arena_crates(space, count=16, res_dir=core.res_dir)

def cleanup(space=None):
    if space is not None:
        for c in crates_data["crates"]:
            try:
                space.remove(c["body"], c["shape"])
            except Exception:
                pass
    crates_data["crates"].clear()

# --------------------
# mess update
# --------------------
def update(dt, player_bodies, player_kill=None, **kwargs):
    if not crates_data["active"]:
        return
    update_crates_physics(crates_data["crates"], dt)

# --------------------
# entity rendering
# --------------------
def render_entities(surf):
    if not crates_data["active"]:
        return
    render_arena_crates(surf, crates_data["crates"])
