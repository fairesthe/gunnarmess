// --------------------
// capture minigame (1:1 with python minigames/capture.py - paper.io territory capture)
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT } from "../constants.js";
import { TimerBarHud } from "./common.js";
import { sound } from "../sound.js";

export class CaptureMinigame {
  constructor(app, world, players) {
    this.app = app;
    this.world = world;
    this.players = players;

    this.name = "capture";
    this.description = "zoom out and capture territory, cut enemy trails to eliminate them";

    this.roundDuration = 25.0;
    this.timer = this.roundDuration;
    this.cols = 120;
    this.rows = 68;
    this.cellW = CANVAS_WIDTH / this.cols;
    this.cellH = CANVAS_HEIGHT / this.rows;
    this.grid = new Array(this.cols * this.rows).fill(-1);

    this.trails = {}; // slotIdx -> [{x, y}]
    this.container = new PIXI.Container();
    this.gridGfx = new PIXI.Graphics();
    this.trailGfx = new PIXI.Graphics();
    this.container.addChild(this.gridGfx, this.trailGfx);
    this.timerHud = new TimerBarHud(this.container);

    // configure zoomed out player scale and slower speed matching capture.py
    this.players.forEach(p => {
      p.radius = 22;
      p.moveSpeed *= 0.62;
      this.trails[p.slotIdx] = [];
      this.stampHomeBase(p.slotIdx, p.position.x, p.position.y, 110);
    });
  }

  stampHomeBase(slot, cx, cy, radiusPx = 110) {
    const radGx = radiusPx / this.cellW;
    const radGy = radiusPx / this.cellH;
    const cgx = cx / this.cellW;
    const cgy = cy / this.cellH;

    for (let gy = Math.max(0, Math.floor(cgy - radGy)); gy <= Math.min(this.rows - 1, Math.ceil(cgy + radGy)); gy++) {
      for (let gx = Math.max(0, Math.floor(cgx - radGx)); gx <= Math.min(this.cols - 1, Math.ceil(cgx + radGx)); gx++) {
        const dx = (gx - cgx) * this.cellW;
        const dy = (gy - cgy) * this.cellH;
        if (dx * dx + dy * dy <= radiusPx * radiusPx) {
          this.grid[gy * this.cols + gx] = slot;
        }
      }
    }
  }

  isInTerritory(px, py, slot) {
    const gx = Math.floor(px / this.cellW);
    const gy = Math.floor(py / this.cellH);
    if (gx >= 0 && gx < this.cols && gy >= 0 && gy < this.rows) {
      return this.grid[gy * this.cols + gx] === slot;
    }
    return false;
  }

  fillTrailLoop(slot, pts) {
    if (pts.length < 3) return;
    // fill bounding polygon cells using point-in-polygon
    let minX = this.cols, maxX = 0, minY = this.rows, maxY = 0;
    const poly = pts.map(p => {
      const gx = Math.max(0, Math.min(this.cols - 1, Math.floor(p.x / this.cellW)));
      const gy = Math.max(0, Math.min(this.rows - 1, Math.floor(p.y / this.cellH)));
      if (gx < minX) minX = gx;
      if (gx > maxX) maxX = gx;
      if (gy < minY) minY = gy;
      if (gy > maxY) maxY = gy;
      this.grid[gy * this.cols + gx] = slot;
      return [gx, gy];
    });

    for (let y = minY; y <= maxY; y++) {
      for (let x = minX; x <= maxX; x++) {
        let inside = false;
        for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
          const xi = poly[i][0], yi = poly[i][1];
          const xj = poly[j][0], yj = poly[j][1];
          if (((yi > y) !== (yj > y)) && (x < (xj - xi) * (y - yi) / ((yj - yi) || 0.0001) + xi)) {
            inside = !inside;
          }
        }
        if (inside) this.grid[y * this.cols + x] = slot;
      }
    }
  }

  update(dt) {
    this.timer -= dt;
    this.timerHud.update(this.timer, this.roundDuration);

    // update trails & trail cutting
    this.players.forEach(p => {
      if (!p.alive) return;
      const inOwn = this.isInTerritory(p.position.x, p.position.y, p.slotIdx);
      const trail = this.trails[p.slotIdx];

      if (inOwn) {
        if (trail.length >= 3) {
          this.fillTrailLoop(p.slotIdx, trail);
          sound.play("ready");
        }
        this.trails[p.slotIdx] = [];
      } else {
        const last = trail[trail.length - 1];
        if (!last || Math.hypot(p.position.x - last.x, p.position.y - last.y) > 14) {
          trail.push({ x: p.position.x, y: p.position.y });
        }
      }

      // check if this player cut an enemy trail
      this.players.forEach(other => {
        if (other === p || !other.alive) return;
        const oTrail = this.trails[other.slotIdx];
        for (const pt of oTrail) {
          if (Math.hypot(p.position.x - pt.x, p.position.y - pt.y) < p.radius + 8) {
            other.alive = false;
            other.killReason = `by ${p.tag}`;
            sound.play("smack");
            other.body.collisionFilter.mask = 0;
            this.trails[other.slotIdx] = [];
            break;
          }
        }
      });
    });

    // render territory grid & trails
    this.gridGfx.clear();
    for (let y = 0; y < this.rows; y++) {
      for (let x = 0; x < this.cols; x++) {
        const owner = this.grid[y * this.cols + x];
        if (owner !== -1 && this.players[owner]) {
          this.gridGfx.rect(x * this.cellW, y * this.cellH, this.cellW + 1, this.cellH + 1);
          this.gridGfx.fill({ color: this.players[owner].color, alpha: 0.45 });
        }
      }
    }

    this.trailGfx.clear();
    this.players.forEach(p => {
      if (!p.alive) return;
      const trail = this.trails[p.slotIdx];
      if (trail && trail.length > 1) {
        this.trailGfx.moveTo(trail[0].x, trail[0].y);
        for (let i = 1; i < trail.length; i++) {
          this.trailGfx.lineTo(trail[i].x, trail[i].y);
        }
        this.trailGfx.lineTo(p.position.x, p.position.y);
        this.trailGfx.stroke({ color: p.color, width: 10, alpha: 0.85 });
      }
    });

    const alive = this.players.filter(p => p.alive);
    if (alive.length <= 1 && this.players.length > 1) return alive[0] ? alive[0].slotIdx : "draw";
    if (this.timer <= 0) {
      const counts = {};
      this.grid.forEach(o => { if (o !== -1) counts[o] = (counts[o] || 0) + 1; });
      let bestSlot = 0, bestCnt = -1;
      for (const [s, c] of Object.entries(counts)) {
        if (c > bestCnt) { bestCnt = c; bestSlot = Number(s); }
      }
      return bestSlot;
    }
    return null;
  }
}
