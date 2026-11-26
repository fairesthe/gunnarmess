// --------------------
// intro banner animation (1:1 with python game/hud.py lines 117-160)
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, COLORS, FONT_SIZES } from "./constants.js";
import { sound } from "./sound.js";

export class IntroBanner {
  constructor(app, parentContainer) {
    this.app = app;
    this.container = new PIXI.Container();
    this.active = false;
    this.timer = 0.0;
    this.onComplete = null;

    const bannerW = 1140;
    const bannerH = 220;

    // drop shadow + card + borders
    const bg = new PIXI.Graphics();
    bg.rect(-bannerW / 2, -bannerH / 2 + 10, bannerW, bannerH);
    bg.fill({ color: 0x0a0c10, alpha: 0.67 });
    bg.rect(-bannerW / 2, -bannerH / 2, bannerW, bannerH);
    bg.fill({ color: COLORS.cardBg });
    bg.stroke({ color: COLORS.btnActive, width: 6 });
    this.container.addChild(bg);

    this.titleText = new PIXI.Text({
      text: "MINIGAME",
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.title,
        fill: COLORS.textMain,
        align: "center",
        padding: 8
      }
    });
    this.titleText.roundPixels = true;
    this.titleText.anchor.set(0.5);
    this.titleText.position.set(0, -40);
    this.container.addChild(this.titleText);

    this.descText = new PIXI.Text({
      text: "",
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.small,
        fill: COLORS.textMuted,
        align: "center",
        padding: 4
      }
    });
    this.descText.roundPixels = true;
    this.descText.anchor.set(0.5);
    this.descText.position.set(0, 34);
    this.container.addChild(this.descText);

    this.container.visible = false;
    parentContainer.addChild(this.container);
  }

  start(name, description, onComplete) {
    this.active = true;
    this.timer = 0.0;
    this.onComplete = onComplete;
    this.titleText.text = (name || "MINIGAME").toUpperCase();
    this.descText.text = description || "";
    this.container.visible = true;
    this.container.position.set(-570, CANVAS_HEIGHT / 2);
  }

  update(dt) {
    if (!this.active) return;
    this.timer += dt;

    const bannerW = 1140;
    const centerX = CANVAS_WIDTH / 2;
    let bannerX = centerX;

    if (this.timer < 0.45) {
      const ratio = this.timer / 0.45;
      const ease = 1.0 - Math.pow(1.0 - ratio, 3);
      const startX = -bannerW / 2;
      const destX = centerX - 120;
      bannerX = startX + (destX - startX) * ease;
    } else if (this.timer < 1.95) {
      const ratio = (this.timer - 0.45) / 1.5;
      bannerX = (centerX - 120) + 240 * ratio;
    } else if (this.timer < 2.45) {
      const ratio = (this.timer - 1.95) / 0.5;
      const ease = Math.pow(ratio, 3);
      const startX = centerX + 120;
      const destX = CANVAS_WIDTH + bannerW / 2;
      bannerX = startX + (destX - startX) * ease;
    } else {
      this.active = false;
      this.container.visible = false;
      sound.play("ready");
      if (this.onComplete) this.onComplete();
      return;
    }

    this.container.position.set(Math.floor(bannerX), Math.floor(CANVAS_HEIGHT / 2));
  }

  reset() {
    this.active = false;
    this.container.visible = false;
  }
}
