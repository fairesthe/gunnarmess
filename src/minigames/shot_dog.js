// --------------------
// shot dog minigame (1:1 with python minigames/shot_dog.py)
// line up your aim to auto-shoot lethal bouncing hot dogs!
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, SCREEN_BOUNDS } from "../constants.js";
import { setupMinigameBackground, loadPixelTexture, spawnArenaCrates, syncCrateSprites, TimerBarHud } from "./common.js";
import { sound } from "../sound.js";

export class ShotDogMinigame {
  constructor(app, world, players) {
    this.app = app;
    this.world = world;
    this.players = players;

    this.name = "shot dog";
    this.description = "line up your aim to auto-shoot lethal bouncing hot dogs!";

    this.roundDuration = 35.0;
    this.timer = this.roundDuration;
    this.roundTime = 0.0;
    this.warmupDuration = 3.0;

    this.projectiles = [];
    this.crates = [];
    this.guns = {};
    this.shootCooldowns = {};

    this.container = new PIXI.Container();
    setupMinigameBackground(this.container, "shot_dog");
    this.cratesLayer = new PIXI.Container();
    this.projLayer = new PIXI.Container();
    this.gunsLayer = new PIXI.Container();
    this.container.addChild(this.cratesLayer, this.projLayer, this.gunsLayer);
    this.timerHud = new TimerBarHud(this.container);

    this.hotdogTex = null;
    this.initAssets();
  }

  async initAssets() {
    const gunTex = await loadPixelTexture("./resources/minigames/shot_dog/gun.png");
    this.hotdogTex = await loadPixelTexture("./resources/minigames/shot_dog/hot_dog.png");
    this.crates = await spawnArenaCrates(this.world, this.cratesLayer, 14);

    this.players.forEach(p => {
      const sp = gunTex ? new PIXI.Sprite(gunTex) : new PIXI.Graphics();
      if (gunTex) {
        sp.anchor.set(0.2, 0.5);
        sp.width = 114;
        sp.height = 42;
      } else {
        sp.rect(0, -8, 64, 16);
        sp.fill({ color: 0x888899 });
      }
      this.gunsLayer.addChild(sp);
      this.guns[p.slotIdx] = { sprite: sp, angle: 0 };
      this.shootCooldowns[p.slotIdx] = 0.8 + Math.random() * 0.4;
    });
  }

  fireHotDog(owner, angle) {
    const sx = owner.position.x + Math.cos(angle) * (owner.radius + 36);
    const sy = owner.position.y + Math.sin(angle) * (owner.radius + 36);
    const sprite = this.hotdogTex ? new PIXI.Sprite(this.hotdogTex) : new PIXI.Graphics();
    if (this.hotdogTex) {
      sprite.anchor.set(0.5);
      sprite.width = 52;
      sprite.height = 30;
      sprite.rotation = angle;
    } else {
      sprite.rect(-18, -8, 36, 16);
      sprite.fill({ color: 0xff8533 });
    }
    sprite.position.set(sx, sy);
    this.projLayer.addChild(sprite);
    sound.play("whoosh");

    this.projectiles.push({
      ownerSlot: owner.slotIdx,
      x: sx,
      y: sy,
      vx: Math.cos(angle) * 580,
      vy: Math.sin(angle) * 580,
      bounces: 3,
      r: 18,
      sprite
    });
  }

  update(dt) {
    this.roundTime += dt;
    this.timer -= dt;
    syncCrateSprites(this.crates);
    this.timerHud.update(this.timer, this.roundDuration);

    // update player guns & auto-shoot
    this.players.forEach(p => {
      const g = this.guns[p.slotIdx];
      if (!g) return;
      if (!p.alive) {
        g.sprite.visible = false;
        return;
      }
      const vx = p.body.velocity.x;
      const vy = p.body.velocity.y;
      if (Math.hypot(vx, vy) > 0.3) {
        g.angle = Math.atan2(vy, vx);
      }
      g.sprite.position.set(p.position.x, p.position.y);
      g.sprite.rotation = g.angle;

      if (this.roundTime >= this.warmupDuration) {
        this.shootCooldowns[p.slotIdx] -= dt;
        if (this.shootCooldowns[p.slotIdx] <= 0) {
          this.shootCooldowns[p.slotIdx] = 1.4;
          this.fireHotDog(p, g.angle);
        }
      }
    });

    // update bouncing hot dog projectiles
    for (let i = this.projectiles.length - 1; i >= 0; i--) {
      const b = this.projectiles[i];
      b.x += b.vx * dt;
      b.y += b.vy * dt;

      let bounced = false;
      if (b.x - b.r < SCREEN_BOUNDS.left || b.x + b.r > SCREEN_BOUNDS.right) {
        b.vx *= -1;
        bounced = true;
      }
      if (b.y - b.r < SCREEN_BOUNDS.top || b.y + b.r > SCREEN_BOUNDS.bottom) {
        b.vy *= -1;
        bounced = true;
      }
      if (bounced) {
        b.bounces--;
        b.sprite.rotation = Math.atan2(b.vy, b.vx);
        if (b.bounces < 0) {
          this.projLayer.removeChild(b.sprite);
          this.projectiles.splice(i, 1);
          continue;
        }
      }

      b.sprite.position.set(b.x, b.y);

      for (const p of this.players) {
        if (!p.alive || p.slotIdx === b.ownerSlot) continue;
        if (Math.hypot(p.position.x - b.x, p.position.y - b.y) < p.radius + b.r) {
          p.alive = false;
          p.killReason = "by a hot dog";
          sound.play("smack");
          p.body.collisionFilter.mask = 0;
          this.projLayer.removeChild(b.sprite);
          this.projectiles.splice(i, 1);
          break;
        }
      }
    }

    const alive = this.players.filter(p => p.alive);
    if (alive.length <= 1 && this.players.length > 1) return alive[0] ? alive[0].slotIdx : "draw";
    if (this.timer <= 0) return alive[0] ? alive[0].slotIdx : "draw";
    return null;
  }
}
