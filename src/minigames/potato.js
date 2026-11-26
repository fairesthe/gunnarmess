// --------------------
// hot potato minigame (1:1 with python minigames/potato.py)
// --------------------

import * as PIXI from "pixi.js";
import { setupMinigameBackground, loadPixelTexture, spawnArenaCrates, syncCrateSprites, TimerBarHud } from "./common.js";
import { sound } from "../sound.js";

export class PotatoMinigame {
  constructor(app, world, players) {
    this.app = app;
    this.world = world;
    this.players = players;
    this.name = "hot potato";
    this.description = "pass the ticking potato before it explodes!";

    this.holderIdx = 0;
    this.maxFuse = 14.0 + Math.random() * 4.0;
    this.fuseTimer = this.maxFuse;
    this.passCooldown = 0.6;
    this.crates = [];

    this.container = new PIXI.Container();
    setupMinigameBackground(this.container, "potato");
    this.cratesLayer = new PIXI.Container();
    this.gfx = new PIXI.Graphics();
    this.potatoSprite = new PIXI.Sprite();
    this.potatoSprite.anchor.set(0.5);
    this.potatoSprite.width = 56;
    this.potatoSprite.height = 56;

    this.container.addChild(this.cratesLayer, this.gfx, this.potatoSprite);
    this.timerHud = new TimerBarHud(this.container);

    this.initAssets();
  }

  async initAssets() {
    const tex = await loadPixelTexture("./resources/minigames/potato/potato.png");
    if (tex) this.potatoSprite.texture = tex;
    this.crates = await spawnArenaCrates(this.world, this.cratesLayer, 8);
  }

  getAiTarget(botEntry, alivePlayers) {
    const holder = this.players[this.holderIdx];
    if (!holder || !holder.alive) return null;
    if (botEntry.slotIdx === this.holderIdx) {
      // chase nearest opponent to pass potato
      let best = null, bestD = 999999;
      for (const p of alivePlayers) {
        if (p === botEntry) continue;
        const d = Math.hypot(p.position.x - botEntry.position.x, p.position.y - botEntry.position.y);
        if (d < bestD) { bestD = d; best = p.position; }
      }
      return best;
    }
    return null;
  }

  getAiHazards() {
    const holder = this.players[this.holderIdx];
    if (holder && holder.alive) {
      return [{ type: "point", pos: holder.position, radius: 300, weight: 2.2 }];
    }
    return [];
  }

  update(dt) {
    this.fuseTimer -= dt;
    this.passCooldown = Math.max(0, this.passCooldown - dt);
    syncCrateSprites(this.crates);
    this.timerHud.update(this.fuseTimer, this.maxFuse);

    const holder = this.players[this.holderIdx];
    if (holder && holder.alive && this.passCooldown <= 0) {
      for (let i = 0; i < this.players.length; i++) {
        if (i === this.holderIdx || !this.players[i].alive) continue;
        const dist = Math.hypot(this.players[i].position.x - holder.position.x, this.players[i].position.y - holder.position.y);
        if (dist < holder.radius + this.players[i].radius + 10) {
          this.holderIdx = i;
          this.passCooldown = 0.5;
          sound.play("ui_click");
          break;
        }
      }
    }

    if (this.fuseTimer <= 0 && holder) {
      holder.alive = false;
      holder.killReason = "by the hot potato";
      holder.body.collisionFilter.mask = 0;
      sound.play("explosion");
      const alive = this.players.filter(p => p.alive);
      if (alive.length <= 1) {
        this.potatoSprite.visible = false;
        return alive[0] ? alive[0].slotIdx : "draw";
      }
      this.holderIdx = alive[0].slotIdx;
      this.maxFuse = 12.0;
      this.fuseTimer = this.maxFuse;
    }

    this.gfx.clear();
    if (holder && holder.alive) {
      const pulse = 1.0 + 0.15 * Math.sin(Date.now() * 0.015);
      this.gfx.circle(holder.position.x, holder.position.y, holder.radius + 14);
      this.gfx.stroke({ color: this.fuseTimer < 3.0 ? 0xeb4141 : 0xff8533, width: 5 });

      this.potatoSprite.visible = true;
      this.potatoSprite.position.set(holder.position.x, holder.position.y - holder.radius - 20);
      this.potatoSprite.scale.set(pulse * (56 / (this.potatoSprite.texture.width || 56)));
    }
    return null;
  }
}
