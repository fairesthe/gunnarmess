// --------------------
// zach attack minigame (1:1 with python minigames/zach_attack.py)
// eat food to get bigger, biggest player wins when time runs out!
// --------------------

import * as PIXI from "pixi.js";
import Matter from "matter-js";
import { SCREEN_BOUNDS } from "../constants.js";
import { setupMinigameBackground, loadPixelTexture, spawnArenaCrates, syncCrateSprites, TimerBarHud } from "./common.js";
import { sound } from "../sound.js";

const { Body } = Matter;

export class ZachAttackMinigame {
  constructor(app, world, players) {
    this.app = app;
    this.world = world;
    this.players = players;

    this.name = "zach attack";
    this.description = "eat food to get bigger, biggest player wins when time runs out!";

    this.roundDuration = 30.0;
    this.timer = this.roundDuration;
    this.spawnTimer = 0.4;
    this.foods = [];
    this.crates = [];
    this.foodCounts = {};

    this.container = new PIXI.Container();
    setupMinigameBackground(this.container, "zach_attack");
    this.cratesLayer = new PIXI.Container();
    this.foodsLayer = new PIXI.Container();
    this.container.addChild(this.cratesLayer, this.foodsLayer);
    this.timerHud = new TimerBarHud(this.container);

    this.foodTextures = [];
    this.initAssets();
  }

  async initAssets() {
    const list = await Promise.all([
      loadPixelTexture("./resources/minigames/zach_attack/food1.png"),
      loadPixelTexture("./resources/minigames/zach_attack/food2.png"),
      loadPixelTexture("./resources/minigames/zach_attack/food3.png")
    ]);
    this.foodTextures = list.filter(Boolean);
    this.crates = await spawnArenaCrates(this.world, this.cratesLayer, 8);

    // pre-spawn 16 food items matching zach_attack.py line 89
    for (let i = 0; i < 16; i++) {
      this.spawnSingleFood();
    }
  }

  spawnSingleFood() {
    if (this.foods.length >= 24) return;
    const pad = 140;
    const fx = SCREEN_BOUNDS.left + pad + Math.random() * (SCREEN_BOUNDS.right - SCREEN_BOUNDS.left - pad * 2);
    const fy = SCREEN_BOUNDS.top + pad + Math.random() * (SCREEN_BOUNDS.bottom - SCREEN_BOUNDS.top - pad * 2);
    const tex = this.foodTextures.length > 0 ? this.foodTextures[Math.floor(Math.random() * this.foodTextures.length)] : null;
    const sprite = tex ? new PIXI.Sprite(tex) : new PIXI.Graphics();
    if (tex) {
      sprite.anchor.set(0.5);
      sprite.width = 58;
      sprite.height = 42;
    } else {
      sprite.circle(0, 0, 20);
      sprite.fill({ color: 0xffcc00 });
    }
    sprite.position.set(fx, fy);
    this.foodsLayer.addChild(sprite);
    this.foods.push({ x: fx, y: fy, r: 26, sprite });
  }

  getAiTarget(botEntry) {
    if (this.foods.length === 0) return null;
    let best = null;
    let bestD = 999999;
    for (const f of this.foods) {
      const d = Math.hypot(f.x - botEntry.position.x, f.y - botEntry.position.y);
      if (d < bestD) { bestD = d; best = f; }
    }
    return best ? { x: best.x, y: best.y } : null;
  }

  update(dt) {
    this.timer -= dt;
    this.spawnTimer -= dt;
    syncCrateSprites(this.crates);
    this.timerHud.update(this.timer, this.roundDuration);

    if (this.spawnTimer <= 0) {
      this.spawnTimer = 0.75;
      this.spawnSingleFood();
    }

    // eat food and grow player
    this.players.forEach(p => {
      if (!p.alive) return;
      for (let i = this.foods.length - 1; i >= 0; i--) {
        const f = this.foods[i];
        if (Math.hypot(p.position.x - f.x, p.position.y - f.y) < p.radius + f.r) {
          this.foodCounts[p.slotIdx] = (this.foodCounts[p.slotIdx] || 0) + 1;
          const oldR = p.radius;
          p.radius = Math.min(72, p.radius + 2.5);
          Body.scale(p.body, p.radius / oldR, p.radius / oldR);
          sound.play("ui_click");
          this.foodsLayer.removeChild(f.sprite);
          this.foods.splice(i, 1);
        }
      }
    });

    if (this.timer <= 0) {
      let bestSlot = 0;
      let bestCnt = -1;
      for (const p of this.players) {
        const cnt = this.foodCounts[p.slotIdx] || 0;
        if (cnt > bestCnt) { bestCnt = cnt; bestSlot = p.slotIdx; }
      }
      sound.play("ready");
      return bestSlot;
    }
    return null;
  }
}
