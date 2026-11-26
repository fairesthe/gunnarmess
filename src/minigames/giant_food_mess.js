// --------------------
// giant food mess minigame (1:1 with python minigames/giant_food_mess.py)
// giant food sprites push from the right towards a left wall of saws!
// --------------------

import * as PIXI from "pixi.js";
import Matter from "matter-js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, SCREEN_BOUNDS } from "../constants.js";
import { assets, CHAR_MANIFEST } from "../assets.js";
import { setupMinigameBackground, loadPixelTexture, TimerBarHud } from "./common.js";
import { sound } from "../sound.js";

const { Bodies, Body, World } = Matter;

export class GiantFoodMessMinigame {
  constructor(app, world, players) {
    this.app = app;
    this.world = world;
    this.players = players;
    this.name = "giant food mess";
    this.description = "giant food sprites push from the right towards a left wall of saws!";

    this.roundDuration = 30.0;
    this.timer = this.roundDuration;
    this.spawnTimer = 1.0;
    this.nextSpawnY = 200 + Math.random() * (CANVAS_HEIGHT - 400);
    this.giants = [];
    this.saws = [];

    this.container = new PIXI.Container();
    setupMinigameBackground(this.container, "giant_food_mess");
    this.giantsLayer = new PIXI.Container();
    this.sawsLayer = new PIXI.Container();
    this.warningSprite = new PIXI.Sprite();
    this.warningSprite.anchor.set(0.5);
    this.warningSprite.width = 114;
    this.warningSprite.height = 114;
    this.warningSprite.position.set(CANVAS_WIDTH - 90, this.nextSpawnY);

    this.container.addChild(this.giantsLayer, this.sawsLayer, this.warningSprite);
    this.timerHud = new TimerBarHud(this.container);

    this.initAssets();
  }

  async initAssets() {
    const sawTex = await loadPixelTexture("./resources/minigames/giant_food_mess/sawblade.png");
    const warnTex = await loadPixelTexture("./resources/minigames/giant_food_mess/warning.png");
    if (warnTex) this.warningSprite.texture = warnTex;

    // left wall of spinning saws
    for (let y = SCREEN_BOUNDS.top + 70; y <= SCREEN_BOUNDS.bottom - 70; y += 135) {
      const sp = sawTex ? new PIXI.Sprite(sawTex) : new PIXI.Graphics();
      if (sawTex) {
        sp.anchor.set(0.5);
        sp.width = 140;
        sp.height = 140;
      } else {
        sp.circle(0, 0, 65);
        sp.fill({ color: 0xd0d4dc });
      }
      sp.position.set(SCREEN_BOUNDS.left + 20, y);
      this.sawsLayer.addChild(sp);
      this.saws.push(sp);
    }
  }

  spawnGiant() {
    const size = 210 + Math.random() * 100;
    const sx = CANVAS_WIDTH + size / 2 + 30;
    const sy = this.nextSpawnY;
    this.nextSpawnY = 180 + Math.random() * (CANVAS_HEIGHT - 360);
    this.warningSprite.position.set(CANVAS_WIDTH - 90, this.nextSpawnY);

    const body = Bodies.circle(sx, sy, size * 0.42, {
      isStatic: false,
      mass: 40,
      restitution: 0.9,
      frictionAir: 0
    });
    World.add(this.world, body);

    const charIdx = 1 + Math.floor(Math.random() * (CHAR_MANIFEST.length - 1));
    const charInfo = assets.getCharacter(charIdx);
    const sprite = charInfo?.texture ? new PIXI.Sprite(charInfo.texture) : new PIXI.Graphics();
    if (charInfo?.texture) {
      sprite.anchor.set(0.5);
      sprite.width = size;
      sprite.height = size;
    } else {
      sprite.circle(0, 0, size * 0.42);
      sprite.fill({ color: 0xff8533 });
    }
    this.giantsLayer.addChild(sprite);
    this.giants.push({ body, sprite, vx: -(340 + Math.random() * 140) / 60 });
  }

  getAiHazards() {
    return [{ type: "left_edge", x: SCREEN_BOUNDS.left + 260 }];
  }

  update(dt) {
    this.timer -= dt;
    this.spawnTimer -= dt;
    this.timerHud.update(this.timer, this.roundDuration);

    this.saws.forEach(s => { s.rotation += dt * 10; });

    if (this.spawnTimer <= 0) {
      this.spawnTimer = 1.65;
      this.spawnGiant();
    }

    for (let i = this.giants.length - 1; i >= 0; i--) {
      const g = this.giants[i];
      Body.setVelocity(g.body, { x: g.vx, y: 0 });
      g.sprite.position.set(g.body.position.x, g.body.position.y);
      g.sprite.rotation -= dt * 2.2;
      if (g.body.position.x < -250) {
        World.remove(this.world, g.body);
        this.giantsLayer.removeChild(g.sprite);
        this.giants.splice(i, 1);
      }
    }

    // left wall of saws kills players pushed into it
    this.players.forEach(p => {
      if (!p.alive) return;
      if (p.position.x < SCREEN_BOUNDS.left + 85) {
        p.alive = false;
        p.killReason = "by a saw";
        sound.play("smack");
        p.body.collisionFilter.mask = 0;
      }
    });

    const alive = this.players.filter(p => p.alive);
    if (alive.length <= 1 && this.players.length > 1) return alive[0] ? alive[0].slotIdx : "draw";
    if (this.timer <= 0) return alive[0] ? alive[0].slotIdx : "draw";
    return null;
  }
}
