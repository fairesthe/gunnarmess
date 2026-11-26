// --------------------
// bomb blower minigame (1:1 with python minigames/bomb_blower.py - bombs blow holes in floor)
// --------------------

import * as PIXI from "pixi.js";
import { SCREEN_BOUNDS } from "../constants.js";
import { setupMinigameBackground, loadPixelTexture, spawnArenaCrates, syncCrateSprites, TimerBarHud } from "./common.js";
import { sound } from "../sound.js";

export class BombBlowerMinigame {
  constructor(app, world, players) {
    this.app = app;
    this.world = world;
    this.players = players;
    this.name = "bomb blower";
    this.description = "dodge the bombs before they blow giant holes in the floor";

    this.roundDuration = 30.0;
    this.timer = this.roundDuration;
    this.bombs = [];
    this.holes = [];
    this.crates = [];
    this.dropTimer = 1.4;

    this.container = new PIXI.Container();
    setupMinigameBackground(this.container, "bomb_blower");
    this.holesLayer = new PIXI.Container();
    this.cratesLayer = new PIXI.Container();
    this.gfx = new PIXI.Graphics();
    this.bombsLayer = new PIXI.Container();
    this.container.addChild(this.holesLayer, this.cratesLayer, this.gfx, this.bombsLayer);
    this.timerHud = new TimerBarHud(this.container);

    this.bombTex = null;
    this.holeTex = null;
    this.initAssets();
  }

  async initAssets() {
    this.bombTex = await loadPixelTexture("./resources/minigames/bomb_blower/bomb.png");
    this.holeTex = await loadPixelTexture("./resources/minigames/bomb_blower/hole.png");
    this.crates = await spawnArenaCrates(this.world, this.cratesLayer, 8);
  }

  update(dt) {
    this.timer -= dt;
    this.dropTimer -= dt;
    syncCrateSprites(this.crates);
    this.timerHud.update(this.timer, this.roundDuration);

    if (this.dropTimer <= 0) {
      this.dropTimer = 1.5;
      const x = SCREEN_BOUNDS.left + 160 + Math.random() * (SCREEN_BOUNDS.right - SCREEN_BOUNDS.left - 320);
      const y = SCREEN_BOUNDS.top + 160 + Math.random() * (SCREEN_BOUNDS.bottom - SCREEN_BOUNDS.top - 320);
      const sprite = this.bombTex ? new PIXI.Sprite(this.bombTex) : new PIXI.Graphics();
      if (this.bombTex) {
        sprite.anchor.set(0.5);
        sprite.width = 78;
        sprite.height = 78;
      } else {
        sprite.circle(0, 0, 24);
        sprite.fill({ color: 0x222228 });
      }
      sprite.position.set(x, y);
      this.bombsLayer.addChild(sprite);
      this.bombs.push({ x, y, fuse: 2.2, r: 105, sprite });
    }

    this.gfx.clear();
    for (let i = this.bombs.length - 1; i >= 0; i--) {
      const b = this.bombs[i];
      b.fuse -= dt;
      if (b.fuse <= 0) {
        sound.play("explosion");
        // create permanent hole in floor
        const holeSprite = this.holeTex ? new PIXI.Sprite(this.holeTex) : new PIXI.Graphics();
        if (this.holeTex) {
          holeSprite.anchor.set(0.5);
          holeSprite.width = b.r * 2;
          holeSprite.height = b.r * 2;
        } else {
          holeSprite.circle(0, 0, b.r);
          holeSprite.fill({ color: 0x050508 });
        }
        holeSprite.position.set(b.x, b.y);
        this.holesLayer.addChild(holeSprite);
        this.holes.push({ x: b.x, y: b.y, r: b.r * 0.85 });

        this.players.forEach(p => {
          if (p.alive && Math.hypot(p.position.x - b.x, p.position.y - b.y) < b.r + p.radius) {
            p.alive = false;
            p.killReason = "by a bomb";
            p.body.collisionFilter.mask = 0;
          }
        });
        this.bombsLayer.removeChild(b.sprite);
        this.bombs.splice(i, 1);
        continue;
      }
      this.gfx.circle(b.x, b.y, b.r);
      this.gfx.stroke({ color: b.fuse < 0.7 ? 0xeb4141 : 0xffcc00, width: 3 });
    }

    // check players falling into holes
    this.players.forEach(p => {
      if (!p.alive) return;
      for (const h of this.holes) {
        if (Math.hypot(p.position.x - h.x, p.position.y - h.y) < h.r) {
          p.alive = false;
          p.killReason = "by a hole";
          sound.play("smack");
          p.body.collisionFilter.mask = 0;
          break;
        }
      }
    });

    const alive = this.players.filter(p => p.alive);
    if (alive.length <= 1 && this.players.length > 1) return alive[0] ? alive[0].slotIdx : "draw";
    if (this.timer <= 0) return alive[0] ? alive[0].slotIdx : "draw";
    return null;
  }
}
