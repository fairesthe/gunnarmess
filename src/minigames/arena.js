// --------------------
// edge push (arena.py) 1:1 with python minigames/arena.py
// --------------------

import * as PIXI from "pixi.js";
import Matter from "matter-js";
import { COLORS } from "../constants.js";
import { sound } from "../sound.js";

const { Bodies, Body, World } = Matter;

export class ArenaMinigame {
  constructor(app, world, players) {
    this.app = app;
    this.world = world;
    this.players = players;

    this.name = "edge push";
    this.description = "push everyone off the open right edge!";

    // exact geometry from minigames/arena.py lines 19-32
    this.initialRight = 1600.0;
    this.stage2Right = 620.0;
    this.stage3Right = 280.0;
    this.transitionSpeed = 65.0;
    this.stage1Wait = 10.0;
    this.stage2Wait = 10.0;

    this.bounds = {
      left: 140,
      top: 120,
      right: this.initialRight,
      bottom: 960,
      cornerCut: 90
    };

    this.roundTimer = 0.0;
    this.stage2Timer = 0.0;

    this.container = new PIXI.Container();
    this.gfx = new PIXI.Graphics();
    this.container.addChild(this.gfx);

    this.setupWalls();
    this.renderBackground();
  }

  setupWalls() {
    const l = this.bounds.left;
    const t = this.bounds.top;
    const r = this.bounds.right;
    const b = this.bounds.bottom;
    const cut = this.bounds.cornerCut;

    // solid bumper walls on top, bottom, left, and left bevels (right side is OPEN)
    const wallOpts = { isStatic: true, restitution: 0.92, friction: 0.32 };
    const wLen = r - (l + cut);
    this.topWall = Bodies.rectangle(l + cut + wLen / 2, t - 12, wLen, 24, wallOpts);
    this.bottomWall = Bodies.rectangle(l + cut + wLen / 2, b + 12, wLen, 24, wallOpts);
    this.leftWall = Bodies.rectangle(l - 12, (t + b) / 2, 24, b - t, wallOpts);

    World.add(this.world, [this.topWall, this.bottomWall, this.leftWall]);
  }

  renderBackground() {
    const l = this.bounds.left;
    const t = this.bounds.top;
    const r = Math.floor(this.bounds.right);
    const b = this.bounds.bottom;
    const cut = this.bounds.cornerCut;

    this.gfx.clear();

    // beveled floor polygon
    this.gfx.poly([
      l + cut, t,
      r, t,
      r, b,
      l + cut, b,
      l, b - cut,
      l, t + cut
    ]);
    this.gfx.fill({ color: COLORS.cardBg });

    // hazard striping on open right edge (red rectangles + yellow line)
    const stripeH = 32;
    for (let sy = t; sy < b; sy += stripeH * 2) {
      const h = Math.min(stripeH, b - sy);
      this.gfx.rect(r - 24, sy, 24, h);
      this.gfx.fill({ color: 0xeb4b4b });
    }
    this.gfx.moveTo(r, t);
    this.gfx.lineTo(r, b);
    this.gfx.stroke({ color: 0xf5c337, width: 6 });

    // solid bumper walls outline on top, left, bottom
    this.gfx.moveTo(r, t);
    this.gfx.lineTo(l + cut, t);
    this.gfx.lineTo(l, t + cut);
    this.gfx.lineTo(l, b - cut);
    this.gfx.lineTo(l + cut, b);
    this.gfx.lineTo(r, b);
    this.gfx.stroke({ color: COLORS.btnActive, width: 8 });
  }

  update(dt) {
    this.roundTimer += dt;
    const oldRight = this.bounds.right;

    if (this.roundTimer < this.stage1Wait) {
      // stage 1 wait
    } else if (this.bounds.right > this.stage2Right) {
      this.bounds.right = Math.max(this.stage2Right, this.bounds.right - this.transitionSpeed * dt);
    } else if (this.stage2Timer < this.stage2Wait) {
      this.stage2Timer += dt;
    } else if (this.bounds.right > this.stage3Right) {
      this.bounds.right = Math.max(this.stage3Right, this.bounds.right - this.transitionSpeed * dt);
    }

    if (this.bounds.right !== oldRight) {
      this.renderBackground();
    }

    // elimination check: fell past open right boundary
    this.players.forEach(p => {
      if (!p.alive) return;
      if (p.position.x > this.bounds.right + 30) {
        p.alive = false;
        p.killReason = "by falling off the edge";
        sound.play("smack");
        p.body.collisionFilter.mask = 0;
      }
    });

    const alive = this.players.filter(p => p.alive);
    if (alive.length <= 1 && this.players.length > 1) {
      return alive[0] ? alive[0].slotIdx : "draw";
    }
    return null;
  }
}
