// --------------------
// active mess bottom-right hud box (1:1 with python game/hud.py lines 263-348)
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT } from "./constants.js";
import { loadPixelTexture } from "./minigames/common.js";

const MESS_GUI_KEYS = {
  "big mode": "big",
  "small mode": "small",
  "speed boost": "speed",
  "on ice": "ice",
  "crates everywhere": "crates",
  "saws everywhere": "saws",
  "blooch": "blooch",
  "luna": "luna",
  "portals": "portals"
};

export class MessHud {
  constructor(parentContainer) {
    this.container = new PIXI.Container();
    this.sprite = new PIXI.Sprite();
    this.sprite.anchor.set(0.5);
    this.sprite.visible = false;
    this.container.addChild(this.sprite);
    parentContainer.addChild(this.container);

    this.pulseTimer = 0.0;
    this.textures = {};
    this.activeMessName = null;

    this.preload();
  }

  async preload() {
    for (const [messName, fileKey] of Object.entries(MESS_GUI_KEYS)) {
      const tex = await loadPixelTexture(`./resources/messes/gui/${fileKey}.png`);
      if (tex) this.textures[messName] = tex;
    }
  }

  setMess(messName) {
    const clean = (messName || "").trim().toLowerCase();
    this.activeMessName = clean;
    this.pulseTimer = 0.0;

    if (!clean || clean === "normal") {
      this.sprite.visible = false;
      return;
    }

    const tex = this.textures[clean];
    if (tex) {
      this.sprite.texture = tex;
      // 2x crisp pixel scaling matching game/hud.py line 286
      this.baseW = tex.width * 2;
      this.baseH = tex.height * 2;
      this.sprite.width = this.baseW;
      this.sprite.height = this.baseH;
      this.sprite.visible = true;
    } else {
      this.sprite.visible = false;
    }
  }

  hide() {
    this.sprite.visible = false;
  }

  update(dt, introTimer = null) {
    if (!this.sprite.visible || !this.baseW) return;

    this.pulseTimer += dt;
    const scale = 1.0 + 0.05 * Math.sin(this.pulseTimer * 4.2);
    this.sprite.width = Math.max(2, Math.floor(this.baseW * scale));
    this.sprite.height = Math.max(2, Math.floor(this.baseH * scale));

    const marginR = 36;
    const marginB = 36;
    const centerX = CANVAS_WIDTH - Math.floor(this.baseW / 2) - marginR;
    const targetCenterY = CANVAS_HEIGHT - Math.floor(this.baseH / 2) - marginB;
    const startCenterY = CANVAS_HEIGHT + Math.floor(this.baseH / 2) + 20;

    let centerY = targetCenterY;
    if (introTimer !== null && introTimer < 0.90) {
      const ratio = Math.min(1.0, Math.max(0.0, (introTimer - 0.12) / 0.65));
      const ease = 1.0 - Math.pow(1.0 - ratio, 3);
      centerY = Math.floor(startCenterY + (targetCenterY - startCenterY) * ease);
    }

    this.sprite.position.set(centerX, centerY);
  }
}
