// --------------------
// mess modifiers (1:1 with python messes/*.py and real sprite assets)
// --------------------

import * as PIXI from "pixi.js";
import Matter from "matter-js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, SCREEN_BOUNDS } from "../constants.js";
import { loadPixelTexture, spawnArenaCrates, syncCrateSprites } from "../minigames/common.js";
import { sound } from "../sound.js";

const { Body } = Matter;

export const MESSES = [
  {
    id: "normal",
    name: "Normal",
    description: "standard rules",
    apply: () => ({ update: () => {}, cleanup: () => {} })
  },
  {
    id: "big_mode",
    name: "Big Mode!",
    description: "everyone is huge",
    apply: (players) => {
      players.forEach(p => {
        p.radius = 48;
        Body.scale(p.body, 48 / 32, 48 / 32);
      });
      return { update: () => {}, cleanup: () => {} };
    }
  },
  {
    id: "small_mode",
    name: "Small Mode!",
    description: "everyone is tiny",
    apply: (players) => {
      players.forEach(p => {
        p.radius = 18;
        Body.scale(p.body, 18 / 32, 18 / 32);
      });
      return { update: () => {}, cleanup: () => {} };
    }
  },
  {
    id: "speed_boost",
    name: "Speed boost!",
    description: "super fast movement and dashes",
    apply: (players) => {
      players.forEach(p => {
        p.moveSpeed *= 1.65;
        p.dashImpulse *= 1.45;
        p.dashCooldownMax *= 0.65;
      });
      return { update: () => {}, cleanup: () => {} };
    }
  },
  {
    id: "on_ice",
    name: "On Ice!",
    description: "slippery low-friction arena",
    apply: (players) => {
      players.forEach(p => {
        p.body.frictionAir = 0.008;
        p.body.friction = 0.01;
        p.traction = 0.985;
      });
      return { update: () => {}, cleanup: () => {} };
    }
  },
  {
    id: "crates_everywhere",
    name: "Crates everywhere!",
    description: "scattered physics crates",
    apply: (players, world, container) => {
      const layer = new PIXI.Container();
      container.addChild(layer);
      let crates = [];
      spawnArenaCrates(world, layer, 12).then(c => { crates = c; });
      return {
        update: () => syncCrateSprites(crates),
        cleanup: () => { container.removeChild(layer); }
      };
    }
  },
  {
    id: "saws_everywhere",
    name: "Saws everywhere!",
    description: "bouncing sawblades",
    apply: (players, world, container) => {
      const layer = new PIXI.Container();
      container.addChild(layer);
      const saws = [];
      loadPixelTexture("./resources/minigames/sliced/sawblade.png").then(tex => {
        for (let i = 0; i < 5; i++) {
          const sx = SCREEN_BOUNDS.left + 140 + Math.random() * (SCREEN_BOUNDS.right - SCREEN_BOUNDS.left - 280);
          const sy = SCREEN_BOUNDS.top + 140 + Math.random() * (SCREEN_BOUNDS.bottom - SCREEN_BOUNDS.top - 280);
          const ang = Math.random() * Math.PI * 2;
          const sp = tex ? new PIXI.Sprite(tex) : new PIXI.Graphics();
          if (tex) {
            sp.anchor.set(0.5);
            sp.width = 64;
            sp.height = 64;
          } else {
            sp.circle(0, 0, 28);
            sp.fill({ color: 0xc8ccd4 });
          }
          layer.addChild(sp);
          saws.push({ x: sx, y: sy, vx: Math.cos(ang) * 260, vy: Math.sin(ang) * 260, r: 28, sprite: sp });
        }
      });
      return {
        update: (dt) => {
          saws.forEach(s => {
            s.x += s.vx * dt;
            s.y += s.vy * dt;
            if (s.x - s.r < SCREEN_BOUNDS.left || s.x + s.r > SCREEN_BOUNDS.right) s.vx *= -1;
            if (s.y - s.r < SCREEN_BOUNDS.top || s.y + s.r > SCREEN_BOUNDS.bottom) s.vy *= -1;
            s.sprite.position.set(s.x, s.y);
            s.sprite.rotation += dt * 10;
            players.forEach(p => {
              if (p.alive && Math.hypot(p.position.x - s.x, p.position.y - s.y) < p.radius + s.r) {
                p.alive = false;
                p.killReason = "by a saw";
                sound.play("smack");
                p.body.collisionFilter.mask = 0;
              }
            });
          });
        },
        cleanup: () => { container.removeChild(layer); }
      };
    }
  },
  {
    id: "blooch",
    name: "Blooch.",
    description: "roaming chaser hazard",
    apply: (players, world, container) => {
      const chaser = { x: CANVAS_WIDTH / 2, y: 140, r: 36, speed: 155 };
      const sp = new PIXI.Sprite();
      sp.anchor.set(0.5);
      sp.width = 84;
      sp.height = 84;
      container.addChild(sp);
      loadPixelTexture("./resources/messes/blooch.png").then(t => { if (t) sp.texture = t; });
      return {
        update: (dt) => {
          let nearest = null;
          let bestDist = 999999;
          players.forEach(p => {
            if (!p.alive) return;
            const d = Math.hypot(p.position.x - chaser.x, p.position.y - chaser.y);
            if (d < bestDist) { bestDist = d; nearest = p; }
          });
          if (nearest) {
            const ang = Math.atan2(nearest.position.y - chaser.y, nearest.position.x - chaser.x);
            chaser.x += Math.cos(ang) * chaser.speed * dt;
            chaser.y += Math.sin(ang) * chaser.speed * dt;
            if (bestDist < chaser.r + nearest.radius) {
              nearest.alive = false;
              nearest.killReason = "by blooch";
              sound.play("smack");
              nearest.body.collisionFilter.mask = 0;
            }
          }
          sp.position.set(chaser.x, chaser.y);
        },
        cleanup: () => { container.removeChild(sp); }
      };
    }
  },
  {
    id: "luna",
    name: "Luna!",
    description: "stomping hazard",
    apply: (players, world, container) => {
      let timer = 2.5;
      let target = { x: CANVAS_WIDTH / 2, y: CANVAS_HEIGHT / 2 };
      const gfx = new PIXI.Graphics();
      const sp = new PIXI.Sprite();
      sp.anchor.set(0.5);
      sp.width = 96;
      sp.height = 96;
      container.addChild(gfx, sp);
      loadPixelTexture("./resources/messes/luna.png").then(t => { if (t) sp.texture = t; });
      return {
        update: (dt) => {
          timer -= dt;
          if (timer <= 0) {
            sound.play("explosion");
            players.forEach(p => {
              if (p.alive && Math.hypot(p.position.x - target.x, p.position.y - target.y) < 95 + p.radius) {
                p.alive = false;
                p.killReason = "by luna";
                p.body.collisionFilter.mask = 0;
              }
            });
            timer = 2.8;
            target = {
              x: SCREEN_BOUNDS.left + 150 + Math.random() * (SCREEN_BOUNDS.right - SCREEN_BOUNDS.left - 300),
              y: SCREEN_BOUNDS.top + 150 + Math.random() * (SCREEN_BOUNDS.bottom - SCREEN_BOUNDS.top - 300)
            };
          }
          gfx.clear();
          gfx.circle(target.x, target.y, 95);
          gfx.stroke({ color: timer < 0.6 ? 0xeb4141 : 0xffcc00, width: 4 });
          sp.position.set(target.x, target.y - timer * 45);
        },
        cleanup: () => { container.removeChild(gfx, sp); }
      };
    }
  },
  {
    id: "portals",
    name: "Portals!",
    description: "teleportation pairs",
    apply: (players, world, container) => {
      const pA = { x: 360, y: CANVAS_HEIGHT / 2 };
      const pB = { x: CANVAS_WIDTH - 360, y: CANVAS_HEIGHT / 2 };
      const cooldowns = new Map();
      const spA = new PIXI.Sprite();
      const spB = new PIXI.Sprite();
      [spA, spB].forEach(s => { s.anchor.set(0.5); s.width = 72; s.height = 72; });
      spA.position.set(pA.x, pA.y);
      spB.position.set(pB.x, pB.y);
      container.addChild(spA, spB);
      loadPixelTexture("./resources/messes/portal.png").then(t => {
        if (t) { spA.texture = t; spB.texture = t; }
      });
      return {
        update: (dt) => {
          spA.rotation += dt * 2.5;
          spB.rotation -= dt * 2.5;
          players.forEach(p => {
            if (!p.alive) return;
            const cd = (cooldowns.get(p.slotIdx) || 0) - dt;
            cooldowns.set(p.slotIdx, Math.max(0, cd));
            if (cd > 0) return;

            if (Math.hypot(p.position.x - pA.x, p.position.y - pA.y) < 36 + p.radius) {
              Body.setPosition(p.body, { x: pB.x, y: pB.y });
              cooldowns.set(p.slotIdx, 1.0);
              sound.play("whoosh");
            } else if (Math.hypot(p.position.x - pB.x, p.position.y - pB.y) < 36 + p.radius) {
              Body.setPosition(p.body, { x: pA.x, y: pA.y });
              cooldowns.set(p.slotIdx, 1.0);
              sound.play("whoosh");
            }
          });
        },
        cleanup: () => { container.removeChild(spA, spB); }
      };
    }
  }
];
