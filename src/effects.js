// --------------------
// screen shake and square particle effects matching python game/particles.py
// --------------------

import * as PIXI from "pixi.js";

export class EffectsManager {
  constructor() {
    this.particles = [];
    this.gfx = new PIXI.Graphics();
    this.shakeTimer = 0.0;
    this.shakeIntensity = 0.0;
  }

  triggerShake(intensity = 14.0, duration = 0.25) {
    this.shakeIntensity = Math.max(this.shakeIntensity, intensity);
    this.shakeTimer = Math.max(this.shakeTimer, duration);
  }

  getShakeOffset(dt) {
    if (this.shakeTimer <= 0) {
      this.shakeIntensity = 0;
      return { x: 0, y: 0 };
    }
    this.shakeTimer = Math.max(0, this.shakeTimer - dt);
    const ox = (Math.random() * 2 - 1) * this.shakeIntensity;
    const oy = (Math.random() * 2 - 1) * this.shakeIntensity;
    return { x: Math.round(ox), y: Math.round(oy) };
  }

  spawnSquareParticles(x, y, colors, count = 18, speedMin = 120, speedMax = 380) {
    for (let i = 0; i < count; i++) {
      const ang = Math.random() * Math.PI * 2;
      const spd = speedMin + Math.random() * (speedMax - speedMin);
      const life = 0.28 + Math.random() * 0.35;
      this.particles.push({
        x,
        y,
        vx: Math.cos(ang) * spd,
        vy: Math.sin(ang) * spd,
        size: 6 + Math.floor(Math.random() * 8),
        color: colors[Math.floor(Math.random() * colors.length)],
        life,
        maxLife: life
      });
    }
  }

  update(dt) {
    this.gfx.clear();
    for (let i = this.particles.length - 1; i >= 0; i--) {
      const p = this.particles[i];
      p.life -= dt;
      if (p.life <= 0) {
        this.particles.splice(i, 1);
        continue;
      }
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.vx *= 0.92;
      p.vy *= 0.92;

      const ratio = p.life / p.maxLife;
      const sz = Math.max(1, Math.floor(p.size * ratio));
      this.gfx.rect(Math.floor(p.x - sz / 2), Math.floor(p.y - sz / 2), sz, sz);
      this.gfx.fill({ color: p.color });
    }
  }

  clear() {
    this.particles = [];
    this.gfx.clear();
    this.shakeTimer = 0;
    this.shakeIntensity = 0;
  }
}
