// --------------------
// minimal credits menu
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, COLORS, FONT_SIZES } from "../constants.js";
import { sound } from "../sound.js";
import { input } from "../input.js";

export class CreditsScene {
  constructor(app, onBack) {
    this.app = app;
    this.onBack = onBack;
    this.container = new PIXI.Container();
    this.init();
  }

  init() {
    const centerX = CANVAS_WIDTH / 2;

    const title = new PIXI.Text({
      text: "credits",
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.title,
        fill: COLORS.textMain,
        align: "center",
        padding: 8
      }
    });
    title.roundPixels = true;
    title.anchor.set(0.5);
    title.position.set(centerX, 150);
    this.container.addChild(title);

    const lines = [
      { text: "gunnar mess", color: COLORS.readyGreen, size: FONT_SIZES.btn },
      { text: "created by fisheater", color: COLORS.textMain, size: FONT_SIZES.small },
      { text: "music by dm dokuro", color: COLORS.textMain, size: FONT_SIZES.small },
      { text: "dichroic / black & blue / black & green / black & purple / green / lavender / white & aqua", color: COLORS.textMuted, size: FONT_SIZES.tiny },
      { text: "web port: pixi.js + matter.js + peerjs", color: COLORS.textMuted, size: FONT_SIZES.tiny },
      { text: "font: dogicapixel", color: COLORS.textMuted, size: FONT_SIZES.tiny }
    ];

    lines.forEach((line, i) => {
      const t = new PIXI.Text({
        text: line.text,
        style: {
          fontFamily: "dogicapixel",
          fontSize: line.size,
          fill: line.color,
          align: "center",
          padding: 4
        }
      });
      t.roundPixels = true;
      t.anchor.set(0.5);
      t.position.set(centerX, 300 + i * 62);
      this.container.addChild(t);
    });

    // back button
    const backBtn = new PIXI.Container();
    backBtn.position.set(centerX, CANVAS_HEIGHT - 120);
    const bg = new PIXI.Graphics();
    const drawBg = (col, borderCol, borderW) => {
      bg.clear();
      bg.rect(-150, -30, 300, 60);
      bg.fill({ color: col });
      if (borderW > 0) bg.stroke({ color: borderCol, width: borderW });
    };
    drawBg(COLORS.btnNormal, 0x000000, 0);
    backBtn.addChild(bg);

    const label = new PIXI.Text({
      text: "back",
      style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.small, fill: COLORS.textMain, padding: 4 }
    });
    label.roundPixels = true;
    label.anchor.set(0.5);
    backBtn.addChild(label);

    backBtn.eventMode = "static";
    backBtn.cursor = "pointer";
    backBtn.on("pointerover", () => drawBg(COLORS.btnHover, COLORS.btnActive, 4));
    backBtn.on("pointerout", () => drawBg(COLORS.btnNormal, 0x000000, 0));
    backBtn.on("pointerdown", () => {
      sound.play("ui_select");
      if (this.onBack) this.onBack();
    });

    this.container.addChild(backBtn);
  }

  update() {
    if (input.nav.back) {
      sound.play("ui_select");
      if (this.onBack) this.onBack();
    }
  }
}
