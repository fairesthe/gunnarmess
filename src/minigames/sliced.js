// --------------------
// sliced minigame (1:1 with python minigames/sliced.py - laser-aimed offscreen sawblades + crates)
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT } from "../constants.js";
import { setupMinigameBackground, loadPixelTexture, spawnArenaCrates, syncCrateSprites, TimerBarHud } from "./common.js";
import { sound } from "../sound.js";

export class SlicedMinigame {
  constructor(app, world, players) {
    this.app = app;
    this.world = world;
    this.players = players;
    this.name = "sliced";
    this.description = "dodge the incoming laser-aimed sawblades!";

    this.roundDuration = 28.0;
    this.timer = this.roundDuration;
    this.spawnTimer = 1.0;
    this.saws = [];
    this.crates = [];

    this.container = new PIXI.Container();
    setupMinigameBackground(this.container, "sliced");
    this.cratesLayer = new PIXI.Container();
    this.laserGfx = new PIXI.Graphics();
    this.sawsLayer = new PIXI.Container();
    this.container.addChild(this.cratesLayer, this.laserGfx, this.sawsLayer);
    this.timerHud = new TimerBarHud(this.container);

    this.sawTex = null;
    this.initAssets();
  }

  async initAssets() {
    this.sawTex = await loadPixelTexture("./resources/minigames/sliced/sawblade.png");
    this.crates = await spawnArenaCrates(this.world, this.cratesLayer, 8);
  }

  spawnSaw() {
    const sides = ["top", "bottom", "left", "right"];
    const side = sides[Math.floor(Math.random() * sides.length)];
    const off = 120;
    let sx, sy;
    if (side === "top") { sx = 80 + Math.random() * (CANVAS_WIDTH - 160); sy = -off; }
    else if (side === "bottom") { sx = 80 + Math.random() * (CANVAS_WIDTH - 160); sy = CANVAS_HEIGHT + off; }
    else if (side === "left") { sx = -off; sy = 80 + Math.random() * (CANVAS_HEIGHT - 160); }
    else { sx = CANVAS_WIDTH + off; sy = 80 + Math.random() * (CANVAS_HEIGHT - 160); }

    // aim towards random player or center
    const alive = this.players.filter(p => p.alive);
    const target = alive.length > 0 ? alive[Math.floor(Math.random() * alive.length)].position : { x: CANVAS_WIDTH / 2, y: CANVAS_HEIGHT / 2 };
    const ang = Math.atan2(target.y - sy, target.x - sx);

    const sprite = this.sawTex ? new PIXI.Sprite(this.sawTex) : new PIXI.Graphics();
    if (this.sawTex) {
      sprite.anchor.set(0.5);
      sprite.width = 110;
      sprite.height = 110;
    } else {
      sprite.circle(0, 0, 50);
      sprite.fill({ color: 0xd0d4dc });
    }
    sprite.position.set(sx, sy);
    this.sawsLayer.addChild(sprite);

    this.saws.push({
      x: sx,
      y: sy,
      vx: Math.cos(ang) * 760,
      vy: Math.sin(ang) * 760,
      ang,
      warnTimer: 0.75,
      r: 48,
      sprite
    });
  }

  update(dt) {
    this.timer -= dt;
    this.spawnTimer -= dt;
    syncCrateSprites(this.crates);
    this.timerHud.update(this.timer, this.roundDuration);

    if (this.spawnTimer <= 0) {
      this.spawnTimer = 0.95;
      this.spawnSaw();
    }

    this.laserGfx.clear();
    for (let i = this.saws.length - 1; i >= 0; i--) {
      const s = this.saws[i];
      if (s.warnTimer > 0) {
        s.warnTimer -= dt;
        // draw laser aim line
        this.laserGfx.moveTo(s.x, s.y);
        this.laserGfx.lineTo(s.x + Math.cos(s.ang) * 2400, s.y + Math.sin(s.ang) * 2400);
        this.laserGfx.stroke({ color: 0xeb4141, width: 4, alpha: 0.55 });
        continue;
      }

      s.x += s.vx * dt;
      s.y += s.vy * dt;
      s.sprite.position.set(s.x, s.y);
      s.sprite.rotation += dt * 14;

      if (s.x < -300 || s.x > CANVAS_WIDTH + 300 || s.y < -300 || s.y > CANVAS_HEIGHT + 300) {
        this.sawsLayer.removeChild(s.sprite);
        this.saws.splice(i, 1);
        continue;
      }

      this.players.forEach(p => {
        if (p.alive && Math.hypot(p.position.x - s.x, p.position.y - s.y) < p.radius + s.r) {
          p.alive = false;
          p.killReason = "by a saw";
          sound.play("smack");
          p.body.collisionFilter.mask = 0;
        }
      });
    }

    const alive = this.players.filter(p => p.alive);
    if (alive.length <= 1 && this.players.length > 1) return alive[0] ? alive[0].slotIdx : "draw";
    if (this.timer <= 0) return alive[0] ? alive[0].slotIdx : "draw";
    return null;
  }
}
