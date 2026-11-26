// --------------------
// club swing minigame (1:1 with python minigames/club_swing.py)
// swing your spiked ball and chain into rivals!
// --------------------

import * as PIXI from "pixi.js";
import Matter from "matter-js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, SCREEN_BOUNDS } from "../constants.js";
import { setupMinigameBackground, loadPixelTexture, spawnArenaCrates, syncCrateSprites, TimerBarHud } from "./common.js";
import { sound } from "../sound.js";

const { Bodies, Body, Constraint, World } = Matter;

export class ClubSwingMinigame {
  constructor(app, world, players) {
    this.app = app;
    this.world = world;
    this.players = players;
    this.name = "club swing";
    this.description = "swing your spiked ball and chain into rivals!";

    this.roundDuration = 30.0;
    this.timer = this.roundDuration;
    this.clubs = [];
    this.crates = [];

    this.container = new PIXI.Container();
    setupMinigameBackground(this.container, "club_swing");
    this.cratesLayer = new PIXI.Container();
    this.chainsGfx = new PIXI.Graphics();
    this.spikesLayer = new PIXI.Container();
    this.container.addChild(this.cratesLayer, this.chainsGfx, this.spikesLayer);
    this.timerHud = new TimerBarHud(this.container);

    this.initAssets();
  }

  async initAssets() {
    const spikeTex = await loadPixelTexture("./resources/minigames/club_swing/spike.png");
    this.crates = await spawnArenaCrates(this.world, this.cratesLayer, 6);

    // attach a spiked ball on a chain constraint to every player
    for (const p of this.players) {
      const bx = p.position.x + 120;
      const by = p.position.y;
      const ball = Bodies.circle(bx, by, 34, {
        restitution: 0.9,
        frictionAir: 0.02,
        density: 0.0025
      });
      const chain = Constraint.create({
        bodyA: p.body,
        bodyB: ball,
        length: 125,
        stiffness: 0.25,
        damping: 0.05
      });
      World.add(this.world, [ball, chain]);

      const sp = spikeTex ? new PIXI.Sprite(spikeTex) : new PIXI.Graphics();
      if (spikeTex) {
        sp.anchor.set(0.5);
        sp.width = 74;
        sp.height = 74;
      } else {
        sp.circle(0, 0, 34);
        sp.fill({ color: 0x888899 });
      }
      this.spikesLayer.addChild(sp);
      this.clubs.push({ owner: p, ball, chain, sprite: sp });
    }
  }

  update(dt) {
    this.timer -= dt;
    syncCrateSprites(this.crates);
    this.timerHud.update(this.timer, this.roundDuration);

    this.chainsGfx.clear();
    for (const c of this.clubs) {
      if (!c.owner.alive) {
        c.sprite.visible = false;
        continue;
      }
      const px = c.owner.position.x;
      const py = c.owner.position.y;
      const bx = c.ball.position.x;
      const by = c.ball.position.y;

      this.chainsGfx.moveTo(px, py);
      this.chainsGfx.lineTo(bx, by);
      this.chainsGfx.stroke({ color: 0x99a0b0, width: 6 });

      c.sprite.position.set(bx, by);
      c.sprite.rotation += dt * 4;

      // spiked ball kills rival players on hit
      for (const other of this.players) {
        if (other === c.owner || !other.alive) continue;
        if (Math.hypot(other.position.x - bx, other.position.y - by) < other.radius + 32) {
          other.alive = false;
          other.killReason = "by a Spiked Ball";
          sound.play("smack");
          other.body.collisionFilter.mask = 0;
        }
      }
    }

    const alive = this.players.filter(p => p.alive);
    if (alive.length <= 1 && this.players.length > 1) return alive[0] ? alive[0].slotIdx : "draw";
    if (this.timer <= 0) return alive[0] ? alive[0].slotIdx : "draw";
    return null;
  }
}
