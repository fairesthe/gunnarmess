// --------------------
// king of the crown minigame (1:1 with python minigames/king_of_the_crown.py)
// hold the crown for 15 seconds total to win
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, FONT_SIZES } from "../constants.js";
import { setupMinigameBackground, loadPixelTexture, spawnArenaCrates, syncCrateSprites } from "./common.js";
import { sound } from "../sound.js";

export class KingOfTheCrownMinigame {
  constructor(app, world, players) {
    this.app = app;
    this.world = world;
    this.players = players;
    this.name = "king of the crown";
    this.description = "hold the crown for 15 seconds total to win";

    this.crownPos = { x: CANVAS_WIDTH / 2, y: CANVAS_HEIGHT / 2 };
    this.holderIdx = null;
    this.holdTimes = {};
    this.targetHold = 15.0;
    this.stealCooldown = 0.0;
    this.crates = [];

    this.container = new PIXI.Container();
    setupMinigameBackground(this.container, "king_of_the_crown");
    this.cratesLayer = new PIXI.Container();
    this.crownSprite = new PIXI.Sprite();
    this.crownSprite.anchor.set(0.5);
    this.crownSprite.width = 50;
    this.crownSprite.height = 40;

    this.hudText = new PIXI.Text({
      text: "GRAB THE CROWN!",
      style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.small, fill: 0xffd700, padding: 4 }
    });
    this.hudText.roundPixels = true;
    this.hudText.anchor.set(0.5);
    this.hudText.position.set(CANVAS_WIDTH / 2, 34);

    this.container.addChild(this.cratesLayer, this.crownSprite, this.hudText);
    this.initAssets();
  }

  async initAssets() {
    const tex = await loadPixelTexture("./resources/minigames/king_of_the_crown/crown.png");
    if (tex) this.crownSprite.texture = tex;
    this.crates = await spawnArenaCrates(this.world, this.cratesLayer, 8);
  }

  getAiTarget(botEntry) {
    if (this.holderIdx === null) return { x: this.crownPos.x, y: this.crownPos.y };
    if (this.holderIdx !== botEntry.slotIdx) {
      const holder = this.players[this.holderIdx];
      return holder ? { x: holder.position.x, y: holder.position.y } : null;
    }
    return null;
  }

  update(dt) {
    this.stealCooldown = Math.max(0, this.stealCooldown - dt);
    syncCrateSprites(this.crates);

    if (this.holderIdx === null) {
      for (const p of this.players) {
        if (p.alive && Math.hypot(p.position.x - this.crownPos.x, p.position.y - this.crownPos.y) < p.radius + 26) {
          this.holderIdx = p.slotIdx;
          sound.play("ready");
          break;
        }
      }
    } else {
      const holder = this.players[this.holderIdx];
      if (holder && holder.alive) {
        this.crownPos.x = holder.position.x;
        this.crownPos.y = holder.position.y - holder.radius - 20;
        this.holdTimes[this.holderIdx] = (this.holdTimes[this.holderIdx] || 0) + dt;
        if (this.holdTimes[this.holderIdx] >= this.targetHold) {
          return this.holderIdx;
        }

        if (this.stealCooldown <= 0) {
          for (const p of this.players) {
            if (p.slotIdx !== this.holderIdx && p.alive) {
              if (Math.hypot(p.position.x - holder.position.x, p.position.y - holder.position.y) < p.radius + holder.radius + 8) {
                this.holderIdx = p.slotIdx;
                this.stealCooldown = 0.5;
                sound.play("smack");
                break;
              }
            }
          }
        }
      }
    }

    this.crownSprite.position.set(this.crownPos.x, this.crownPos.y);
    if (this.holderIdx !== null) {
      const sec = (this.holdTimes[this.holderIdx] || 0).toFixed(1);
      this.hudText.text = `P${this.holderIdx + 1} CROWN: ${sec}s / 15s`;
    }
    return null;
  }
}
