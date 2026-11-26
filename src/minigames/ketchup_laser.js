// --------------------
// the big ketchup laser minigame (1:1 with python minigames/ketchup_laser.py)
// hide behind crates to survive the giant rotating ketchup laser
// --------------------

import * as PIXI from "pixi.js";
import Matter from "matter-js";
import { CANVAS_WIDTH, CANVAS_HEIGHT } from "../constants.js";
import { setupMinigameBackground, loadPixelTexture, spawnArenaCrates, syncCrateSprites, TimerBarHud } from "./common.js";
import { sound } from "../sound.js";

const { Bodies, World } = Matter;

export class KetchupLaserMinigame {
  constructor(app, world, players) {
    this.app = app;
    this.world = world;
    this.players = players;
    this.name = "the big ketchup laser";
    this.description = "hide behind crates to survive the giant rotating ketchup laser";

    this.roundDuration = 30.0;
    this.timer = this.roundDuration;
    this.warmup = 3.0;
    this.roundTime = 0.0;
    this.angle = Math.random() * Math.PI * 2;
    this.rotDir = Math.random() < 0.5 ? -1.0 : 1.0;
    this.switchTimer = 10.0 + Math.random() * 5.0;
    this.crates = [];

    // central bottle collider
    this.bottleBody = Bodies.circle(CANVAS_WIDTH / 2, CANVAS_HEIGHT / 2, 50, { isStatic: true, restitution: 0.95 });
    World.add(this.world, this.bottleBody);

    this.container = new PIXI.Container();
    setupMinigameBackground(this.container, "ketchup_laser");
    this.cratesLayer = new PIXI.Container();
    this.gfx = new PIXI.Graphics();
    this.emitterSprite = new PIXI.Sprite();
    this.emitterSprite.anchor.set(0.5);
    this.emitterSprite.position.set(CANVAS_WIDTH / 2, CANVAS_HEIGHT / 2);
    this.emitterSprite.width = 120;
    this.emitterSprite.height = 120;
    this.container.addChild(this.cratesLayer, this.gfx, this.emitterSprite);
    this.timerHud = new TimerBarHud(this.container);

    this.initAssets();
  }

  async initAssets() {
    const tex = await loadPixelTexture("./resources/minigames/ketchup_laser/ketchup_laser.png");
    if (tex) this.emitterSprite.texture = tex;
    this.crates = await spawnArenaCrates(this.world, this.cratesLayer, 10);
  }

  raycastCrates(cx, cy, dx, dy, maxDist) {
    let best = maxDist;
    for (const c of this.crates) {
      const bx = c.body.position.x;
      const by = c.body.position.y;
      const proj = (bx - cx) * dx + (by - cy) * dy;
      if (proj <= 0 || proj >= best) continue;
      const perp = Math.abs((bx - cx) * -dy + (by - cy) * dx);
      if (perp < 34) {
        best = Math.max(50, proj - 24);
      }
    }
    return best;
  }

  update(dt) {
    this.roundTime += dt;
    this.timer -= dt;
    this.switchTimer -= dt;
    if (this.switchTimer <= 0) {
      this.rotDir = -this.rotDir;
      this.switchTimer = 10.0 + Math.random() * 5.0;
    }

    const rotSpeed = 0.65 + Math.min(0.6, this.roundTime * 0.02);
    this.angle += this.rotDir * rotSpeed * dt;
    this.emitterSprite.rotation = this.angle;
    syncCrateSprites(this.crates);
    this.timerHud.update(this.timer, this.roundDuration);

    const cx = CANVAS_WIDTH / 2;
    const cy = CANVAS_HEIGHT / 2;
    const dx = Math.cos(this.angle);
    const dy = Math.sin(this.angle);
    const hitDist = this.raycastCrates(cx, cy, dx, dy, 1200);
    const ex = cx + dx * hitDist;
    const ey = cy + dy * hitDist;

    this.gfx.clear();
    if (this.roundTime < this.warmup) {
      // warning thin beam during warmup
      this.gfx.moveTo(cx, cy);
      this.gfx.lineTo(ex, ey);
      this.gfx.stroke({ color: 0xeb4141, width: 4, alpha: 0.45 });
    } else {
      // active deadly ketchup beam
      this.gfx.moveTo(cx, cy);
      this.gfx.lineTo(ex, ey);
      this.gfx.stroke({ color: 0xeb4141, width: 22 });
      this.gfx.moveTo(cx, cy);
      this.gfx.lineTo(ex, ey);
      this.gfx.stroke({ color: 0xff9999, width: 8 });

      this.players.forEach(p => {
        if (!p.alive) return;
        const proj = Math.max(0, Math.min(hitDist, (p.position.x - cx) * dx + (p.position.y - cy) * dy));
        const px = cx + proj * dx;
        const py = cy + proj * dy;
        if (Math.hypot(p.position.x - px, p.position.y - py) < p.radius + 10) {
          p.alive = false;
          p.killReason = "by the ketchup laser";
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
