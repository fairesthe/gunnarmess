// --------------------
// player entity matching python game/players.py physics
// --------------------

import Matter from "matter-js";
import { PLAYER_COLORS } from "./constants.js";

const { Bodies, Body } = Matter;

export class Player {
  constructor(slotIdx, startX, startY, charIdx = 1, colorOverride = null) {
    this.slotIdx = slotIdx;
    this.charIdx = charIdx;
    this.radius = 32; // matching python base_radius ~36 * 0.88
    this.color = colorOverride !== null ? colorOverride : PLAYER_COLORS[slotIdx % PLAYER_COLORS.length];
    this.alive = true;
    this.score = 0;
    this.onDash = null;

    // exact python physics parameters from game/players.py
    this.dashCooldownMax = 5.0;
    this.dashTimer = 0.0;
    this.dashImpulse = 15.0;
    this.moveSpeed = 0.0022;
    this.traction = 0.88;
    this.counterBoost = 1.30;
    this.prevDashPressed = false;

    // matter body
    this.body = Bodies.circle(startX, startY, this.radius, {
      friction: 0.22,
      frictionAir: 0.055,
      restitution: 0.74,
      density: 0.002,
      label: `player_${slotIdx}`
    });
    this.body.playerRef = this;
  }

  update(dt, inputState) {
    if (!this.alive) return;

    if (this.dashTimer > 0) {
      this.dashTimer = Math.max(0, this.dashTimer - dt);
    }

    const { dx, dy, dash } = inputState;

    // thrust & counter-steering boost (game/players.py lines 182-194)
    if (Math.abs(dx) > 0.01 || Math.abs(dy) > 0.01) {
      let force = this.moveSpeed;
      const vx = this.body.velocity.x;
      const vy = this.body.velocity.y;
      const velMag = Math.hypot(vx, vy);
      if (velMag > 0.5) {
        const dot = (vx / velMag) * dx + (vy / velMag) * dy;
        if (dot < 0.0) {
          force *= this.counterBoost;
        }
      }

      Body.applyForce(this.body, this.body.position, {
        x: dx * force,
        y: dy * force
      });
    } else {
      // natural traction deceleration when letting go (game/players.py line 205)
      const factor = Math.pow(this.traction, dt * 60);
      Body.setVelocity(this.body, {
        x: this.body.velocity.x * factor,
        y: this.body.velocity.y * factor
      });
    }

    // edge-triggered dash (dash_pressed and not prev_dash)
    if (dash && !this.prevDashPressed && this.dashTimer <= 0.0) {
      this.dashTimer = this.dashCooldownMax;
      let dirX = dx;
      let dirY = dy;
      if (Math.abs(dirX) <= 0.01 && Math.abs(dirY) <= 0.01) {
        const spd = Math.hypot(this.body.velocity.x, this.body.velocity.y);
        if (spd > 0.5) {
          dirX = this.body.velocity.x / spd;
          dirY = this.body.velocity.y / spd;
        } else {
          dirX = 1.0;
          dirY = 0.0;
        }
      }
      Body.setVelocity(this.body, {
        x: dirX * this.dashImpulse,
        y: dirY * this.dashImpulse
      });
      if (this.onDash) this.onDash(this);
    }
    this.prevDashPressed = !!dash;
  }

  get position() {
    return this.body.position;
  }
}
