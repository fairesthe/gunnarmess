// --------------------
// paint it all minigame (1:1 with python minigames/paint_it_all.py)
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, SCREEN_BOUNDS, FONT_SIZES } from "../constants.js";
import { setupMinigameBackground, loadPixelTexture, spawnArenaCrates, syncCrateSprites, TimerBarHud } from "./common.js";
import { sound } from "../sound.js";

export class PaintItAllMinigame {
  constructor(app, world, players) {
    this.app = app;
    this.world = world;
    this.players = players;
    this.name = "paint it all";
    this.description = "splatter the arena with your color and smash paint jars";

    this.roundDuration = 35.0;
    this.timer = this.roundDuration;
    this.roundTime = 0.0;
    this.cols = 96;
    this.rows = 54;
    this.cellW = CANVAS_WIDTH / this.cols;
    this.cellH = CANVAS_HEIGHT / this.rows;
    this.grid = new Array(this.cols * this.rows).fill(-1);

    this.container = new PIXI.Container();
    this.paintGfx = new PIXI.Graphics();
    this.cratesLayer = new PIXI.Container();
    this.jarsLayer = new PIXI.Container();
    this.hudLayer = new PIXI.Container();

    setupMinigameBackground(this.container, "paint_it_all");
    this.container.addChild(this.paintGfx);
    this.container.addChild(this.cratesLayer);
    this.container.addChild(this.jarsLayer);
    this.container.addChild(this.hudLayer);

    this.timerHud = new TimerBarHud(this.hudLayer);
    this.scoreGfx = new PIXI.Graphics();
    this.hudLayer.addChild(this.scoreGfx);

    this.crates = [];
    this.jars = [];
    this.jarTimer = 3.5;
    this.jarTex = null;

    this.scoreTexts = [];
    this.initAssets();
  }

  async initAssets() {
    this.jarTex = await loadPixelTexture("./resources/minigames/paint_it_all/paint_jar.png");
    this.crates = await spawnArenaCrates(this.world, this.cratesLayer, 8);
    this.spawnJar();
    this.spawnJar();
  }

  spawnJar() {
    if (this.jars.length >= 4) return;
    const x = SCREEN_BOUNDS.left + 140 + Math.random() * (SCREEN_BOUNDS.right - SCREEN_BOUNDS.left - 280);
    const y = SCREEN_BOUNDS.top + 140 + Math.random() * (SCREEN_BOUNDS.bottom - SCREEN_BOUNDS.top - 280);
    const sprite = this.jarTex ? new PIXI.Sprite(this.jarTex) : new PIXI.Graphics();
    if (this.jarTex) {
      sprite.anchor.set(0.5);
      sprite.width = 76;
      sprite.height = 76;
    } else {
      sprite.rect(-24, -24, 48, 48);
      sprite.fill({ color: 0xef4444 });
    }
    this.jarsLayer.addChild(sprite);
    this.jars.push({ x, y, bob: Math.random() * Math.PI * 2, r: 36, sprite });
  }

  stamp(px, py, radiusCells, slotIdx) {
    const gx = Math.floor(px / this.cellW);
    const gy = Math.floor(py / this.cellH);
    for (let dy = -radiusCells; dy <= radiusCells; dy++) {
      for (let dx = -radiusCells; dx <= radiusCells; dx++) {
        if (dx * dx + dy * dy <= radiusCells * radiusCells) {
          const nx = gx + dx;
          const ny = gy + dy;
          if (nx >= 0 && nx < this.cols && ny >= 0 && ny < this.rows) {
            this.grid[ny * this.cols + nx] = slotIdx;
          }
        }
      }
    }
  }

  update(dt) {
    this.roundTime += dt;
    this.timer -= dt;
    this.jarTimer -= dt;
    if (this.jarTimer <= 0) {
      this.jarTimer = 4.0;
      this.spawnJar();
    }

    syncCrateSprites(this.crates);
    this.timerHud.update(this.timer, this.roundDuration);

    // player painting and jar pickup
    this.players.forEach(p => {
      if (!p.alive) return;
      this.stamp(p.position.x, p.position.y, 2, p.slotIdx);

      for (let i = this.jars.length - 1; i >= 0; i--) {
        const j = this.jars[i];
        if (Math.hypot(p.position.x - j.x, p.position.y - j.y) < p.radius + j.r) {
          this.stamp(j.x, j.y, 8, p.slotIdx);
          sound.play("explosion");
          this.jarsLayer.removeChild(j.sprite);
          this.jars.splice(i, 1);
        }
      }
    });

    // animate floating jars
    this.jars.forEach(j => {
      j.sprite.position.set(j.x, j.y + Math.sin(this.roundTime * 3.5 + j.bob) * 7.0);
    });

    // render paint grid
    this.paintGfx.clear();
    for (let y = 0; y < this.rows; y++) {
      for (let x = 0; x < this.cols; x++) {
        const owner = this.grid[y * this.cols + x];
        if (owner !== -1 && this.players[owner]) {
          this.paintGfx.rect(x * this.cellW, y * this.cellH, this.cellW + 1, this.cellH + 1);
          this.paintGfx.fill({ color: this.players[owner].color, alpha: 0.78 });
        }
      }
    }

    // compute percentages & scoreboard
    const counts = {};
    this.players.forEach(p => { counts[p.slotIdx] = 0; });
    let total = this.cols * this.rows;
    this.grid.forEach(o => { if (o !== -1) counts[o] = (counts[o] || 0) + 1; });

    this.renderScoreboard(counts, total);

    if (this.timer <= 0) {
      let bestSlot = 0;
      let bestCount = -1;
      for (const [slot, cnt] of Object.entries(counts)) {
        if (cnt > bestCount) { bestCount = cnt; bestSlot = Number(slot); }
      }
      sound.play("ready");
      return bestSlot;
    }
    return null;
  }

  renderScoreboard(counts, total) {
    this.scoreGfx.clear();
    const cardW = 160;
    const cardH = 44;
    const gap = 12;
    const totalW = this.players.length * cardW + Math.max(0, this.players.length - 1) * gap;
    const startX = CANVAS_WIDTH / 2 - totalW / 2;
    const y = 54;

    this.players.forEach((p, i) => {
      const pct = (counts[p.slotIdx] || 0) / total;
      const cx = startX + i * (cardW + gap);
      this.scoreGfx.rect(cx, y, cardW, cardH);
      this.scoreGfx.fill({ color: 0x12141a });
      this.scoreGfx.stroke({ color: p.color, width: 2 });

      const barW = Math.floor((cardW - 16) * Math.min(1, pct * 2.5));
      if (barW > 0) {
        this.scoreGfx.rect(cx + 8, y + cardH - 12, barW, 6);
        this.scoreGfx.fill({ color: p.color });
      }
    });
  }
}
