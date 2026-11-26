# gunnar mess js port plan

serverless online multiplayer and local couch party game running in the browser

--------------------
## master porting checklist
--------------------
### phase 1: web engine foundations
- [ ] initialize vite + modern esm setup inside `js-port`
- [ ] install core dependencies (`pixi.js`, `matter-js`, `peerjs`, `howler`)
- [ ] 1920x1080 fixed aspect ratio canvas with automatic letterboxing & resize
- [ ] asset loader for sprites (`resources/characters`, `resources/minigames`, etc.)
- [ ] pixelated font rendering setup (`dogicapixel.ttf`)
- [ ] unified input manager:
  - [ ] keyboard (wasd + space, arrows + enter)
  - [ ] html5 gamepad api with deadzones and button mappings
  - [ ] touch virtual stick + dash button
- [ ] matter.js physics arena with screen boundaries and bounce physics
- [ ] player controller:
  - [ ] velocity-based acceleration and damping
  - [ ] dash burst impulse and recharge timer
  - [ ] player-to-player collision knockback physics
  - [ ] player dash cooldown indicator hud

### phase 2: serverless p2p networking (peerjs)
- [ ] peerjs initialization with cloudflare stun (`stun:stun.cloudflare.com:3478`)
- [ ] room code generator and join link flow (`?room=XXXX`)
- [ ] host authoritative loop:
  - [ ] host runs canonical matter.js simulation at fixed 60hz
  - [ ] client sends sequenced input packets (`seq`, `move`, `dash`)
  - [ ] host broadcasts compressed state snapshots (30-60hz)
  - [ ] client-side entity interpolation (lerp position and angle)
- [ ] mobile controller mode (`?controller=XXXX`):
  - [ ] zero webgl canvas rendering mode
  - [ ] responsive touch joystick + big dash button
  - [ ] haptic feedback on hits and dash ready
  - [ ] host skips sending world state snapshots to controller peers

### phase 3: core ui and game loop
- [ ] title screen with animated title graphic
- [ ] player setup screen (local slot join, character switcher, bot toggles)
- [ ] online lobby screen with room code, shareable link, and qr code
- [ ] mode and mess checklist screen with scrollable columns
- [ ] pause menu (resume, restart, return to setup)
- [ ] victory slowdown zoom effect using webgl camera scaling
- [ ] audio manager (bgm tracks with looping, sfx triggers, track toasts)

### phase 4: minigame and bot ai 1:1 parity checklist
- [x] `ai.py` (exact bot steering, hazard avoidance, and strategic dashing)
- [x] `color party` (`maps/map1-13.png`, `hole.png`, `safe.png`, `unsafe.png`, target card + timer bar)
- [x] `arena` / `edge push` (beveled polygon, open right edge hazard stripes, 3-stage shrinking)
- [x] `capture` (paper.io 120x68 grid, home bases, loop flood-fill, enemy trail cutting)
- [x] `bomb blower` (8 crates, dropping bombs, permanent `hole.png` pits)
- [x] `sliced` (8 crates, offscreen `110x110` `sawblade.png` with laser warning lines)
- [x] `paint it all` (1:1 `paint_it_all.py`: `background.png`, `paint_jar.png`, 8 crates, scoreboard)
- [x] `hot potato` (1:1 `potato.py`: `background.png`, `potato.png`, 8 crates, AI chase/flee)
- [x] `soccer` (1:1 `soccer.py`: `background.png`, `ball.png`, `goal.png`, first to 3 goals)
- [x] `king of the crown` (1:1 `king_of_the_crown.py`: `background.png`, `crown.png`, 8 crates, 15s hold)
- [x] `giant food mess` (giant food sprites pushing from right toward left saw wall)
- [x] `shot dog` (1:1 `shot_dog.py`: 14 crates, rotating `gun.png`, bouncing `hot_dog.png` shots)
- [x] `ketchup laser` (10 crates for cover, raycast-blocked rotating ketchup laser)
- [x] `zach attack` (1:1 `zach_attack.py`: 8 crates, 16 food pickups, eat to grow biggest)
- [x] `club swing` (player-attached spiked ball & chain constraint)

### phase 5: mess modifiers
- [ ] `normal` (standard rules)
- [ ] `speed boost` (increased move velocity and dash power)
- [ ] `big mode` / `small mode` (player scale modifications)
- [ ] `crates everywhere` (scattered physics crates)
- [ ] `saws everywhere` (bouncing saw hazards)
- [ ] `on ice` (low friction physics)
- [ ] `blooch` (roaming chaser hazard)
- [ ] `luna` (stomping hazard)
- [ ] `portals` (teleportation pairs)

### phase 6: polish and deployment
- [ ] local save persistence (settings, high scores, custom playlists via localstorage)
- [ ] mobile touch layout responsive tuning
- [ ] production vite build optimization
- [ ] automated github pages / cloudflare pages deploy setup

--------------------
## 1. vision and goals
--------------------
- play anywhere in browser with zero downloads or install friction
- hybrid local and online multiplayer:
  - 4 players on one keyboard/controller on same screen
  - or 4 separate online players over webrtc
  - or mixed (e.g. 2 couch players on host machine and 2 online friends connected via room code)
- serverless p2p networking with host-based physics simulation
- buttery smooth 120-240+ fps with hardware accelerated 2d webgl rendering

--------------------
## 2. architecture and tech stack
--------------------
### core rendering
- **pixi.js (v8)**
  - pure webgl 2d sprite batching and primitive rendering
  - 1920x1080 fixed logical canvas with automatic aspect ratio scaling and letterboxing
  - fast post-processing and camera zoom effects without cpu software blit overhead

### physics engine
- **matter.js** (or chipmunk2d wasm)
  - 2d rigid body physics running at fixed 60hz tick rate
  - circles, collision categories, sensor triggers, restitution, and custom velocity impulse knockbacks
  - matches the current pymunk physics feel

### networking (serverless p2p)
- **peerjs**
  - wraps webrtc datachannels (`peer.connect()`, `conn.send()`)
  - handles peer id generation and room connections
- **signaling server**
  - default peerjs cloud server brokers the initial handshake and exchange of sdp offers
  - zero backend servers to run or host
- **stun server**
  - `stun:stun.cloudflare.com:3478` for fast, dependable nat traversal and public ip discovery
- **topology: host-authoritative star topology**
  - first player / room creator is the host
  - host runs the canonical physics simulation, timer, and state machine
  - host broadcasts room codes (e.g. `MESS-4821`)
  - clients send timestamped inputs (movement vector, dash button, ready status)
  - host runs physics ticks and broadcasts snapshots (~30-60hz) with client-side linear interpolation

### input system and mobile device dual roles
- unified input manager supporting:
  - keyboard (wasd + space / arrow keys + enter)
  - html5 gamepad api (xbox, playstation, switch pro controllers with deadzones)
  - remote network inputs forwarded from peer connections
- **mobile joining modes (jackbox style couch play vs remote play):**
  - **mode a: virtual gamepad (couch play / look at main screen)**
    - zero webgl rendering, zero battery drain, zero screen lag
    - screen turns into tactile touch controls: virtual left stick / d-pad + prominent dash button
    - phone haptic feedback (`navigator.vibrate`) on hits, dash cooldown ready, and deaths
    - host does not send world state snapshots to gamepad peers, saving 95% bandwidth
  - **mode b: full client device (remote online play)**
    - renders full 1920x1080 webgl arena scaled to mobile landscape
    - transparent on-screen touch controls over the arena
    - receives regular world snapshots from host
  - **selection flow:**
    - mobile users visiting a room link see a fast toggle: `[ Use as Controller (Look at TV) ]` or `[ Play on Phone ]`
    - host lobby displays qr codes specifically for `?controller=ROOM` or `?room=ROOM`

### audio
- **howler.js** or native web audio api
  - global sfx volume, music volume, audio pooling
  - seamless music looping and track toasts

### build and tooling
- **vite**
  - lightning fast dev server and single-bundle static distribution
  - deployable directly to github pages, cloudflare pages, or vercel for free

--------------------
## 3. network room protocol
--------------------
### connection flow
1. player clicks "host game":
   - generates room id (e.g. `gm-XXXX`)
   - initializes host physics space and lobby
   - registers peer on peerjs cloud
2. friends click "join game":
   - enters room code or clicks shared link `gunnarmess.com/?room=gm-XXXX`
   - connects to host via peerjs datachannel through cloudflare stun
3. host assigns player slots (e.g. host has p1 and p2, client a has p3, client b has p4)

### packet schema
- **client --> host (input packet, ~60hz):**
  - `type: "input"`
  - `seq: number`
  - `move: [x, y]`
  - `dash: boolean`
  - `action: boolean`
- **host --> client (state snapshot, ~30-60hz):**
  - `type: "state"`
  - `tick: number`
  - `minigame: string`
  - `mess: string`
  - `timer: number`
  - `players: [{ id, x, y, vx, vy, alive, dash_cooldown, color, char_idx, score }]`
  - `entities: [{ id, type, x, y, angle, ... }]`
  - `events: [{ type: "kill" | "score" | "sound", ... }]`

--------------------
## 4. phase roadmap
--------------------
### phase 1: foundations
- setup vite project inside `js-port`
- setup pixi.js viewport letterboxing (1920x1080 fixed coordinate system)
- setup unified input manager (keyboard + gamepads)
- port core player physics (movement, circle body, dash burst, dash cooldown bar)

### phase 2: networking wire-up
- wire peerjs with cloudflare stun
- implement host room creation with shareable codes
- client input transmission and host snapshot broadcasting with lerp interpolation
- test 2 browser tabs moving players in arena together

### phase 3: first minigames and messes
- port `color party` (tile grid painting, map layouts)
- port `paint it all`
- port `potato` (hot potato)
- port core messes (`blooch`, `crates_everywhere`, `speed_boost`)

### phase 4: full game loop and ui
- title screen, character select, checklist screen, pause menu
- victory slowdown camera zoom
- music and sfx with web audio
- mobile touch controller layout
