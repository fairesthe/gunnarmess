// --------------------
// gunnar mess web port entry point
// --------------------

import * as PIXI from "pixi.js";
import Matter from "matter-js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, SCREEN_BOUNDS, COLORS, FONT_SIZES } from "./constants.js";
import { assets } from "./assets.js";
import { input } from "./input.js";
import { Player } from "./player.js";
import { TitleScene } from "./scenes/title.js";
import { SplashScene } from "./scenes/splash.js";
import { SetupScene } from "./scenes/setup.js";
import { SettingsScene } from "./scenes/settings.js";
import { CreditsScene } from "./scenes/credits.js";
import { LeaderboardScene } from "./scenes/leaderboard.js";
import { SelectChecklistScene } from "./scenes/select_checklist.js";
import { ControlsLoadingScene } from "./scenes/controls_loading.js";
import { getRandomMinigame } from "./minigames/index.js";
import { MESSES } from "./messes/index.js";

window.addEventListener("contextmenu", (e) => e.preventDefault());
import { VictorySlowdown } from "./victory.js";
import { IntroBanner } from "./intro.js";
import { MessHud } from "./mess_hud.js";
import { PauseMenu } from "./pause.js";
import { EffectsManager } from "./effects.js";
import { updateBotInput } from "./ai.js";
import { NetworkManager } from "./network.js";
import { sound } from "./sound.js";
import { save } from "./save.js";
import { toasts } from "./toasts.js";
import { playerRegistry } from "./players.js";

const { Engine, World, Bodies } = Matter;

async function init() {
  const container = document.getElementById("game-container");

  // preload art assets and wait for dogicapixel font
  await assets.loadAll();

  // create pixi application with pixel perfect settings
  const app = new PIXI.Application();
  await app.init({
    width: CANVAS_WIDTH,
    height: CANVAS_HEIGHT,
    backgroundColor: COLORS.bgDark,
    resolution: window.devicePixelRatio || 1,
    autoDensity: true,
    antialias: false,
    roundPixels: true
  });

  container.appendChild(app.canvas);
  input.setCanvas(app.canvas);

  // responsive aspect-ratio letterboxing
  function resize() {
    const windowW = window.innerWidth;
    const windowH = window.innerHeight;
    const targetRatio = CANVAS_WIDTH / CANVAS_HEIGHT;
    const windowRatio = windowW / windowH;

    let targetW, targetH;
    if (windowRatio > targetRatio) {
      targetH = windowH;
      targetW = targetH * targetRatio;
    } else {
      targetW = windowW;
      targetH = targetW / targetRatio;
    }

    app.canvas.style.width = `${Math.floor(targetW)}px`;
    app.canvas.style.height = `${Math.floor(targetH)}px`;

    // option b: crisp pixelated upscale on 1080p+ and smooth downscale under 1080p
    if (targetH < CANVAS_HEIGHT) {
      app.canvas.style.imageRendering = "auto";
    } else {
      app.canvas.style.imageRendering = "pixelated";
    }
  }

  window.addEventListener("resize", resize);
  resize();

  // shared network manager
  const network = new NetworkManager(
    (peerId, data) => handleNetworkMessage(peerId, data),
    (conn) => handlePeerJoin(conn)
  );

  // root containers
  const gameContainer = new PIXI.Container();
  const uiContainer = new PIXI.Container();
  const hudContainer = new PIXI.Container();
  app.stage.addChild(gameContainer);
  app.stage.addChild(uiContainer);
  app.stage.addChild(hudContainer);
  app.stage.addChild(toasts.container);

  const victorySlowdown = new VictorySlowdown(app, gameContainer);
  const introBanner = new IntroBanner(app, hudContainer);
  const messHud = new MessHud(hudContainer);
  const pauseMenu = new PauseMenu(
    hudContainer,
    () => switchScene("settings"),
    () => {
      sound.setMusicMode("menu");
      switchScene(!network || network.isHost ? "setup" : "title");
    }
  );
  let gameStage = "playing"; // "intro" | "playing" | "victory"

  // fps counter overlay badge (from main.py lines 523-536)
  const fpsBadge = new PIXI.Container();
  const fpsBg = new PIXI.Graphics();
  const fpsText = new PIXI.Text({
    text: "60 FPS",
    style: {
      fontFamily: "dogicapixel",
      fontSize: FONT_SIZES.tiny,
      fill: COLORS.textMain,
      padding: 4
    }
  });
  fpsText.roundPixels = true;
  fpsBadge.addChild(fpsBg);
  fpsBadge.addChild(fpsText);
  fpsBadge.position.set(16, 16);
  hudContainer.addChild(fpsBadge);

  // state: "splash" | "title" | "setup" | "settings" | "game" | "leaderboard"
  let currentState = "splash";
  let previousState = "splash";
  let splashScene = null;
  let titleScene = null;
  let setupScene = null;
  let settingsScene = null;
  let creditsScene = null;
  let leaderboardScene = null;
  let selectScene = null;
  let controlsScene = null;

  // match state
  let configuredRoster = [];
  let playerScores = {};
  let currentRound = 1;
  let totalRounds = 5;

  // game scene objects
  let engine = null;
  let world = null;
  let players = [];
  let playerSprites = [];
  let currentMinigame = null;
  let activeMess = null;
  let gameGfx = null;
  const effects = new EffectsManager();

  function switchScene(newState) {
    previousState = currentState;
    currentState = newState;
    uiContainer.removeChildren();
    gameContainer.removeChildren();
    victorySlowdown.reset();
    introBanner.reset();
    messHud.hide();

    if (newState === "splash") {
      splashScene = new SplashScene(app, () => switchScene("title"));
      uiContainer.addChild(splashScene.container);
    } else if (newState === "title") {
      sound.setMusicMode("menu");
      titleScene = new TitleScene(
        app,
        () => switchScene("setup"),
        () => switchScene("settings"),
        () => alert("achievements coming soon"),
        () => switchScene("credits")
      );
      uiContainer.addChild(titleScene.container);
    } else if (newState === "setup") {
      playerScores = {};
      currentRound = 1;
      setupScene = new SetupScene(
        app,
        network,
        (configuredPlayers) => {
          configuredRoster = configuredPlayers;
          totalRounds = setupScene.rounds || 5;
          switchScene("controls_loading");
        },
        () => switchScene("title"),
        () => switchScene("select_checklist")
      );
      uiContainer.addChild(setupScene.container);
    } else if (newState === "controls_loading") {
      controlsScene = new ControlsLoadingScene(app, () => startGameScene(configuredRoster));
      uiContainer.addChild(controlsScene.container);
    } else if (newState === "select_checklist") {
      selectScene = new SelectChecklistScene(app, () => switchScene("setup"));
      uiContainer.addChild(selectScene.container);
    } else if (newState === "settings") {
      settingsScene = new SettingsScene(
        app,
        () => switchScene(previousState === "game" ? "game" : "title")
      );
      uiContainer.addChild(settingsScene.container);
    } else if (newState === "credits") {
      creditsScene = new CreditsScene(app, () => switchScene("title"));
      uiContainer.addChild(creditsScene.container);
    }
  }

  function handlePeerJoin(conn) {
    const sendSync = () => {
      conn.send({ type: "lobby_sync", players: playerRegistry.getPlayers() });
    };
    if (conn.open) sendSync();
    else conn.on("open", sendSync);
  }

  function handleNetworkMessage(peerId, data) {
    if (data.type === "join_players" && Array.isArray(data.players)) {
      data.players.forEach((rp, i) => {
        if (playerRegistry.getPlayers().length < 8) {
          playerRegistry.addPlayer("remote", `${peerId}_${i}`);
          const list = playerRegistry.getPlayers();
          const added = list[list.length - 1];
          if (added) {
            added.peerId = peerId;
            added.charIdx = rp.charIdx ?? added.charIdx;
            if (rp.name) {
              added.name = rp.name;
              added.customName = !!rp.customName;
            }
          }
        }
      });
      if (network.isHost) {
        network.broadcast({ type: "lobby_sync", players: playerRegistry.getPlayers() });
      }
    } else if (data.type === "lobby_sync" && Array.isArray(data.players)) {
      if (!network.isHost) {
        if (currentScene?.hideJoiningBox) currentScene.hideJoiningBox();
        playerRegistry.players = data.players.map(p => ({ ...p }));
        if (playerRegistry.onPlayersChanged) playerRegistry.onPlayersChanged();
      }
    } else if (data.type === "input") {
      const targetPlayer = players.find(p => p.remotePeerId === peerId);
      if (targetPlayer) {
        targetPlayer.networkInput = data;
      }
    } else if (data.type === "state") {
      if (data.players) {
        data.players.forEach(pData => {
          const localP = players.find(p => p.slotIdx === pData.slotIdx);
          if (localP) {
            localP.body.position.x = pData.x;
            localP.body.position.y = pData.y;
            localP.dashTimer = pData.dashTimer;
            localP.alive = pData.alive;
          }
        });
      }
    }
  }

  function startGameScene(configuredPlayers) {
    currentState = "game";
    sound.setMusicMode("game");
    uiContainer.removeChildren();
    gameContainer.removeChildren();

    engine = Engine.create({ gravity: { x: 0, y: 0 } });
    world = engine.world;

    const wallThick = 80;
    const stageW = SCREEN_BOUNDS.right - SCREEN_BOUNDS.left;
    const stageH = SCREEN_BOUNDS.bottom - SCREEN_BOUNDS.top;
    const centerX = CANVAS_WIDTH / 2;
    const centerY = CANVAS_HEIGHT / 2;

    const walls = [
      Bodies.rectangle(centerX, SCREEN_BOUNDS.top - wallThick / 2, stageW + wallThick * 2, wallThick, { isStatic: true, restitution: 0.95 }),
      Bodies.rectangle(centerX, SCREEN_BOUNDS.bottom + wallThick / 2, stageW + wallThick * 2, wallThick, { isStatic: true, restitution: 0.95 }),
      Bodies.rectangle(SCREEN_BOUNDS.left - wallThick / 2, centerY, wallThick, stageH + wallThick * 2, { isStatic: true, restitution: 0.95 }),
      Bodies.rectangle(SCREEN_BOUNDS.right + wallThick / 2, centerY, wallThick, stageH + wallThick * 2, { isStatic: true, restitution: 0.95 })
    ];
    World.add(world, walls);

    // spawn players
    players = [];
    playerSprites = [];
    effects.clear();
    const spawnOffsets = [-220, 220, -110, 110];
    configuredPlayers.forEach((pConfig, idx) => {
      const sx = centerX + spawnOffsets[idx % spawnOffsets.length];
      const sy = centerY;
      // resolve random character (index 0) without mutating lobby selection
      let resolvedChar = pConfig.charIdx ?? 1;
      if (resolvedChar === 0) {
        resolvedChar = 1 + Math.floor(Math.random() * 5);
      }
      const p = new Player(idx, sx, sy, resolvedChar);
      p.tag = pConfig.tag || (pConfig.type === "bot" ? `BOT ${idx + 1}` : `P${idx + 1}`);
      p.remotePeerId = pConfig.peerId || null;
      p.isBot = (pConfig.type === "bot");
      p.wasAlive = true;
      p.onDash = (pl) => {
        sound.play("whoosh");
        effects.spawnSquareParticles(pl.position.x, pl.position.y, [pl.color, 0xffffff], 10, 80, 220);
      };
      players.push(p);
      World.add(world, p.body);
    });

    // launch random enabled minigame & mess
    const disabledModes = save.get("disabled_minigames", []);
    const chosenMode = getRandomMinigame(disabledModes);
    currentMinigame = chosenMode.create(app, world, players);
    gameContainer.addChild(currentMinigame.container);

    const disabledMesses = save.get("disabled_messes", []);
    const messPool = MESSES.filter(m => !disabledMesses.includes(m.name));
    if (messPool.length > 0) {
      const chosenMess = messPool[Math.floor(Math.random() * messPool.length)];
      activeMess = chosenMess.apply(players, world, gameContainer);
      messHud.setMess(chosenMess.name);
    } else {
      activeMess = null;
      messHud.setMess("none");
    }

    gameGfx = new PIXI.Graphics();
    gameContainer.addChild(gameGfx);

    const playersLayer = new PIXI.Container();
    gameContainer.addChild(playersLayer);

const _outlinedTexCache = new Map();

function getOutlinedTexture(baseTexture, color, blackThickness = 2, colorThickness = 2) {
  const res = baseTexture?.source?.resource;
  if (!res) return baseTexture;
  const key = `${baseTexture.uid}_${color}_${blackThickness}_${colorThickness}`;
  if (_outlinedTexCache.has(key)) return _outlinedTexCache.get(key);

  const w = res.width || baseTexture.width;
  const h = res.height || baseTexture.height;
  const pad = blackThickness + colorThickness;

  const makeTinted = (hexColor) => {
    const c = document.createElement("canvas");
    c.width = w;
    c.height = h;
    const cx = c.getContext("2d");
    cx.drawImage(res, 0, 0, w, h);
    cx.globalCompositeOperation = "source-in";
    cx.fillStyle = "#" + hexColor.toString(16).padStart(6, "0");
    cx.fillRect(0, 0, w, h);
    return c;
  };

  const colorCanvas = makeTinted(color);
  const blackCanvas = makeTinted(0x000000);

  const out = document.createElement("canvas");
  out.width = w + pad * 2;
  out.height = h + pad * 2;
  const ctx = out.getContext("2d");

  const drawRing = (srcCanvas, radius) => {
    for (let dy = -radius; dy <= radius; dy++) {
      for (let dx = -radius; dx <= radius; dx++) {
        if (dx * dx + dy * dy <= radius * radius) {
          ctx.drawImage(srcCanvas, pad + dx, pad + dy);
        }
      }
    }
  };

  drawRing(colorCanvas, pad);
  drawRing(blackCanvas, blackThickness);
  ctx.drawImage(res, pad, pad, w, h);

  const tex = PIXI.Texture.from(out);
  tex.source.scaleMode = "nearest";
  _outlinedTexCache.set(key, tex);
  return tex;
}

    // character sprites (96 * 0.88 = ~84px matching game/players.py)
    players.forEach((p) => {
      const charInfo = assets.getCharacter(p.charIdx);
      let sprite = null;
      if (charInfo && charInfo.texture) {
        sprite = new PIXI.Sprite(charInfo.texture);
        const outlinedTex = getOutlinedTexture(charInfo.texture, p.color, 2, 2);
        sprite = new PIXI.Sprite(outlinedTex);
        sprite.anchor.set(0.5);
        sprite.width = 84 * (p.radius / 32);
        sprite.height = 84 * (p.radius / 32);
        sprite.position.set(p.position.x, p.position.y);
        playersLayer.addChild(sprite);
      }
      p.squishTimer = 0;
      p.squishX = 1.0;
      p.squishY = 1.0;
      playerSprites.push(sprite);
    });

    gameContainer.addChild(effects.gfx);

    // start 2.45s intro banner before physics/gameplay begins
    toasts.clear();
    gameStage = "intro";
    introBanner.start(currentMinigame.name, currentMinigame.description, () => {
      gameStage = "playing";
    });

    // room HUD indicator
    const hudRoomText = new PIXI.Text({
      text: network.roomCode ? `ROOM: ${network.roomCode} (ESC: SETUP)` : "LOCAL (ESC: SETUP)",
      style: {
        fontFamily: "dogicapixel",
        fontSize: 14,
        fill: COLORS.readyGreen,
        align: "center",
        padding: 4
      }
    });
    hudRoomText.roundPixels = true;
    hudRoomText.anchor.set(0.5, 0);
    hudRoomText.position.set(centerX, 18);
    uiContainer.addChild(hudRoomText);
  }

  // check url for auto-join
  const urlParams = new URLSearchParams(window.location.search);
  const joinParam = urlParams.get("room") || urlParams.get("controller");
  if (joinParam) {
    switchScene("setup");
    if (currentScene?.showJoiningBox) currentScene.showJoiningBox();
    network.joinRoom(
      joinParam,
      "client",
      () => {
        console.log("auto-joined room from link:", joinParam);
      },
      () => {
        if (currentScene?.setRoomError) {
          currentScene.setRoomError("failed to join lobby");
        }
      }
    );
  } else {
    // start at splash
    switchScene("splash");
  }

  // main ticker loop
  app.ticker.add((ticker) => {
    const dt = ticker.deltaTime / 60;

    // esc key toggles non-pausing esc menu in-game, or returns to previous scene
    if (input.isKeyJustPressed("Escape")) {
      if (currentState === "game") {
        pauseMenu.toggle(!network || network.isHost);
      }
      else if (currentState === "setup") {
        if (currentScene?.requestLeave) currentScene.requestLeave();
        else switchScene("title");
      }
      else if (currentState === "settings") switchScene("title");
      else if (currentState === "credits") switchScene("title");
    }

    // update active toast notifications across any scene
    toasts.update(dt);

    // render optional FPS counter
    const showFps = save.get("show_fps", false);
    fpsBadge.visible = showFps;
    if (showFps) {
      const fpsVal = Math.round(app.ticker.FPS);
      fpsText.text = `${fpsVal} FPS`;
      fpsText.position.set(8, 4);

      const padX = 8;
      const padY = 4;
      const badgeW = fpsText.width + padX * 2;
      const badgeH = fpsText.height + padY * 2;

      fpsBg.clear();
      fpsBg.rect(0, 0, badgeW, badgeH);
      fpsBg.fill({ color: 0x000000 });
      fpsBg.stroke({ color: 0x282828, width: 1 });
    }

    if (currentState === "splash") {
      if (splashScene) splashScene.update(dt);
      input.tick();
      return;
    }

    // global keyboard and controller joining on any menu screen
    if (currentState !== "game") {
      const anyNonEscKey = [...input.justPressedKeys].some(k => k !== "Escape");
      if (anyNonEscKey) {
        playerRegistry.addPlayer("keyboard", "keyboard");
      }

      const gamepads = navigator.getGamepads ? navigator.getGamepads() : [];
      for (let i = 0; i < gamepads.length; i++) {
        const gp = gamepads[i];
        if (gp && gp.connected && gp.buttons.some(b => b.pressed)) {
          playerRegistry.addPlayer("controller", `pad_${i}`);
        }
      }
    }

    if (currentState === "title") {
      if (titleScene) titleScene.update(dt);
      input.tick();
      return;
    }

    if (currentState === "setup") {
      if (setupScene) setupScene.update(dt);
      input.tick();
      return;
    }

    if (currentState === "settings") {
      if (settingsScene) settingsScene.update(dt);
      input.tick();
      return;
    }

    if (currentState === "credits") {
      if (creditsScene) creditsScene.update(dt);
      input.tick();
      return;
    }

    if (currentState === "controls_loading") {
      if (controlsScene) controlsScene.update(dt);
      input.tick();
      return;
    }

    if (currentState === "select_checklist") {
      if (selectScene) selectScene.update(dt);
      input.tick();
      return;
    }

    if (currentState === "leaderboard") {
      if (leaderboardScene) leaderboardScene.update(dt);
      input.tick();
      return;
    }

    if (currentState === "game") {
      if (gameStage === "intro") {
        introBanner.update(dt);
        messHud.update(dt, introBanner.timer);
      } else if (victorySlowdown.active) {
        victorySlowdown.update(dt);
        messHud.update(dt, null);
      } else {
        const shake = effects.getShakeOffset(dt);
        gameContainer.position.set(shake.x, shake.y);
        messHud.update(dt, null);
      }

      effects.update(dt);

      if (gameStage === "playing") {
        // update player inputs
        players.forEach((p, idx) => {
          if (!p.alive) return;
          let pInput;
          if (p.remotePeerId && p.networkInput) {
            pInput = p.networkInput;
          } else if (p.isBot) {
            const alivePlayers = players.filter(pl => pl.alive);
            pInput = updateBotInput(p, alivePlayers, currentMinigame, dt, activeMess);
          } else {
            pInput = input.getPlayerInput(idx);
            if (network && !network.isHost) {
              network.send({
                type: "input",
                dx: pInput.dx,
                dy: pInput.dy,
                dash: pInput.dash
              });
            }
          }
          p.update(dt, pInput);
        });

        // host steps physics
        if (!network || network.isHost) {
          Engine.update(engine, 1000 / 60);

          if (currentMinigame && !victorySlowdown.active) {
            if (activeMess) activeMess.update(dt);
            const winnerSlot = currentMinigame.update(dt);
            if (winnerSlot !== null) {
              gameStage = "victory";
              if (typeof winnerSlot === "number") {
                playerScores[winnerSlot] = (playerScores[winnerSlot] || 0) + 1;
              }
              const winnerPlayer = players.find(p => p.slotIdx === winnerSlot);
              const winnerPos = winnerPlayer ? { x: winnerPlayer.position.x, y: winnerPlayer.position.y } : null;
              victorySlowdown.start(winnerSlot, winnerPos, () => {
                toasts.clear();
                messHud.hide();
                currentState = "leaderboard";
                uiContainer.removeChildren();
                gameContainer.removeChildren();
                victorySlowdown.reset();
                leaderboardScene = new LeaderboardScene(
                  app,
                  configuredRoster,
                  playerScores,
                  currentRound,
                  totalRounds,
                  typeof winnerSlot === "number" ? winnerSlot : null,
                  () => {
                    if (currentRound >= totalRounds) {
                      switchScene("setup");
                    } else {
                      currentRound++;
                      startGameScene(configuredRoster);
                    }
                  }
                );
                uiContainer.addChild(leaderboardScene.container);
              });
            }
          }

          if (network && network.isHost) {
            network.broadcast({
              type: "state",
              players: players.map(p => ({
                slotIdx: p.slotIdx,
                x: p.position.x,
                y: p.position.y,
                dashTimer: p.dashTimer,
                alive: p.alive
              }))
            }, "client");
          }
        }
      }

      input.tick();

      // render players
      gameGfx.clear();
      players.forEach((p, idx) => {
        if (p.wasAlive && !p.alive) {
          p.wasAlive = false;
          effects.triggerShake(22.0, 0.38);
          effects.spawnSquareParticles(p.position.x, p.position.y, [p.color, 0xffffff, 0x1e1e28], 48);
          const msg = p.killReason ? `${p.tag} was killed ${p.killReason}` : `${p.tag} was eliminated`;
          toasts.showToast(msg, "death", { accentColor: p.color, category: "death" });
        }

        const sprite = playerSprites[idx];
        if (!p.alive) {
          if (sprite) sprite.visible = false;
          return;
        }
        const px = p.position.x;
        const py = p.position.y;

        // drop shadow matching python players.py
        gameGfx.ellipse(px, py + p.radius + 6, p.radius * 0.9, p.radius * 0.35);
        gameGfx.fill({ color: 0x000000, alpha: 0.45 });

        if (sprite) {
          sprite.visible = true;
          sprite.position.set(px, py);

          // squish/stretch animation from game/players.py lines 420-432
          const spd = Math.hypot(p.body.velocity.x, p.body.velocity.y);
          if (spd > 0.6) {
            p.squishTimer += dt * (9.0 + spd * 1.2);
            const bounce = Math.sin(p.squishTimer);
            p.squishY = 1.0 + bounce * 0.18;
            p.squishX = 1.0 - bounce * 0.11;
          } else {
            p.squishTimer = 0;
            p.squishY += (1.0 - p.squishY) * Math.min(1.0, dt * 14.0);
            p.squishX += (1.0 - p.squishX) * Math.min(1.0, dt * 14.0);
          }
          const baseSize = 84 * (p.radius / 32);
          sprite.width = baseSize * p.squishX;
          sprite.height = baseSize * p.squishY;
        }

        // dash cooldown
        if (p.dashTimer > 0.02) {
          const barW = 56;
          const barH = 8;
          const barX = px - barW / 2;
          const barY = py + p.radius + 14;
          const ratio = Math.max(0, Math.min(1, (p.dashCooldownMax - p.dashTimer) / p.dashCooldownMax));

          gameGfx.rect(barX, barY, barW, barH);
          gameGfx.fill({ color: 0x121216 });
          gameGfx.stroke({ color: 0x303440, width: 1 });

          if (ratio > 0) {
            gameGfx.rect(barX + 1, barY + 1, (barW - 2) * ratio, barH - 2);
            gameGfx.fill({ color: p.color });
          }
        }
      });
    }
  });
}

init();
