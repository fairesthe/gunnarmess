# gunnar mess

a top down slippery physics party game built with pygame ce and pymunk

---

## characters

character roster assets live in `resources/characters/` and are registered in `core.py`:

| character | asset | description |
| :--- | :--- | :--- |
| **random** | `random.png` | the randomizer box. choosing random rolls a random playable fruit when entering any minigame match. |
| **apple** | `apple.png` | crispy red apple ready to drift and bash. |
| **banana** | `banana.png` | curved yellow banana built for high speed sliding. |
| **strawberry** | `strawberry.png` | sweet berry contender with a vibrant red rim. |
| **ice cream** | `ice_cream.png` | frosty cone competitor chilling the competition. |
| **popcorn** | `popcorn.png` | buttery cinema snack ready to pop around the arena. |

### adding new characters

1. drop your image into `resources/characters/<name>.<ext>`
2. open `core.py` and append your character tuple to `char_manifest`:
   ```python
   char_manifest = [
       ("random", "random.png"),
       ("apple", "apple.png"),
       ("banana", "banana.png"),
       ("strawberry", "strawberry.png"),
       ("ice_cream", "ice_cream.png"),
       ("popcorn", "popcorn.png")
   ]
   ```
3. the game automatically handles square portrait scaling, character cycling in player setup, and rotational idle sways.

---

## modular minigames architecture

the slippery movement **is** the game. the core engine in `game.py` provides:

- zero-gravity top-down pymunk physics with low damping, grip counter-thrust, and rotational drifting
- automatic input routing for keyboard (wasd/arrows), gamepads (analog stick/dpad), and wandering bot ai
- collision food splat particle bursts and tire/grease skid marks
- camera victory zoom into the winning character
- score tracking leaderboard with automatic progression
- animated intro banner flying across the screen before each round starts
- in-game pause menu with settings access and return to menu

because the core engine handles the movement and lifecycle, each minigame in `minigames/` is lightweight and only defines its arena and rules.

### creating a new minigame

create a new python file in `minigames/<your_game>.py`. minigames are dynamically discovered from this folder.

here is the minimal template:

```python
import pygame
import pymunk
import core

# --------------------
# minigame metadata
# --------------------
name = "my mini game"
description = "short rule or goal shown on the flying banner"

# --------------------
# custom arena walls and obstacles
# --------------------
def setup_arena(space):
    # create static bodies or segments in the pymunk space
    wall = pymunk.Segment(space.static_body, (140, 120), (1600, 120), 12)
    wall.elasticity = 0.84
    wall.friction = 0.16
    space.add(wall)

# --------------------
# elimination condition
# --------------------
def check_elimination(p_entry):
    # return True when this player should be knocked out
    body = p_entry["body"]
    return body.position.x > 1630

# --------------------
# arena rendering
# --------------------
def render_background(surf):
    # draw floor, hazard zones, or bumper lines
    arena_rect = pygame.Rect(140, 120, 1460, 840)
    pygame.draw.rect(surf, core.card_bg, arena_rect)
    pygame.draw.rect(surf, core.btn_active, arena_rect, width=8)
```

### supported minigame hooks

- `name` *(str)*: title shown on the intro banner
- `description` *(str)*: rule text shown on the intro banner
- `setup_arena(space)`: function called to add static walls, pegs, or obstacles to the pymunk physics space
- `check_elimination(p_entry)`: function checked each frame for each alive player, returns `True` if eliminated
- `render_background(surf)`: function called to render the floor and background before players and particles are drawn
- `render_foreground(surf)` *(optional)*: function called after players are drawn for overlays or overhead hazards
- `get_ai_hazards()` *(optional)*: list of hazard objects or zones for bots to flee from (e.g. `[{"type": "right_edge", "x": 1380}]` or `[{"type": "point", "pos": (x, y), "radius": 200}]`)
- `get_ai_target(bot, alive_players)` *(optional)*: returns a specific `(x, y)` target position for bots to seek (defaults to nearest alive opponent)

---

## modular messes architecture

just like minigames, round modifiers ("messes") are modular python files discovered dynamically from the `messes/` folder.

each round randomly rolls a mess from `messes/` based on its defined `weight`:

| mess | file | weight | effect |
| :--- | :--- | :--- | :--- |
| **Normal** | `normal.py` | 50.0 | standard physics, speed, and player size |
| **Big Mode!** | `big_mode.py` | 12.5 | chunky bodies with huge mass and boosted shove impulses |
| **Small Mode!** | `small_mode.py` | 12.5 | tiny nimble bodies with fast drift control |
| **Speed boost!** | `speed_boost.py` | 12.5 | hyper-charged engine thrust and high velocity collisions |
| **Luna!** | `luna.py` | 12.5 | luna hazard darting across the map with red x telegraphs and insta-kill |

### creating a new mess

create a python file in `messes/<your_mess>.py`.

supported hooks:
- `name` *(str)*: display name shown under the minigame title (e.g. `(MESS: <NAME>)`)
- `weight` *(float)*: selection probability weight (higher = more frequent)
- `player_scale` *(float, optional)*: visual sprite and physical body scale multiplier
- `base_radius` *(int, optional)*: pymunk physics circle radius (defaults to 54)
- `base_mass` *(float, optional)*: pymunk body mass (defaults to 8.0)
- `shove_mult` *(float, optional)*: collision shove impulse multiplier (defaults to 1.0)
- `force_mult` *(float, optional)*: keyboard and controller motor force multiplier (defaults to 1.0)
- `init_round(space, active_players)` *(optional)*: called at match start to initialize hazard entities
- `update(dt, player_bodies, space, food_particles, falling_players, trigger_screen_shake)` *(optional)*: called every frame during gameplay
- `render_entities(surf)` *(optional)*: called to draw hazard sprites, telegraph markers, or special visual overlays
- `get_ai_hazards()` *(optional)*: returns a list of hazard dicts for bot steering evasion
