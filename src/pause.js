// --------------------
// non-pausing esc overlay menu (resume, settings, end game / quit)
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, COLORS, FONT_SIZES } from "./constants.js";
import { sound } from "./sound.js";

export class PauseMenu {
  constructor(parentContainer, onSettings, onEndOrQuit) {
    this.container = new PIXI.Container();
    this.container.visible = false;
    this.isOpen = false;
    this.onSettings = onSettings;
    this.onEndOrQuit = onEndOrQuit;
    this.isHost = true;

    parentContainer.addChild(this.container);
  }

  open(isHost = true) {
    this.isHost = isHost;
    this.isOpen = true;
    this.container.visible = true;
    this.render();
  }

  close() {
    this.isOpen = false;
    this.container.visible = false;
    this.container.removeChildren();
  }

  toggle(isHost = true) {
    if (this.isOpen) this.close();
    else this.open(isHost);
  }

  render() {
    this.container.removeChildren();

    // semi-transparent dark overlay (game keeps running underneath)
    const overlay = new PIXI.Graphics();
    overlay.rect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
    overlay.fill({ color: 0x000000, alpha: 0.65 });
    overlay.eventMode = "static";
    this.container.addChild(overlay);

    const centerX = CANVAS_WIDTH / 2;
    const title = new PIXI.Text({
      text: "menu",
      style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.title, fill: COLORS.textMain, padding: 8 }
    });
    title.roundPixels = true;
    title.anchor.set(0.5);
    title.position.set(centerX, 260);
    this.container.addChild(title);

    const btnW = 400;
    const btnH = 74;
    const startY = 400;
    const gap = 20;

    this.createButton("resume", centerX, startY, btnW, btnH, () => {
      sound.play("ui_select");
      this.close();
    });

    this.createButton("settings", centerX, startY + (btnH + gap), btnW, btnH, () => {
      sound.play("ui_select");
      this.close();
      if (this.onSettings) this.onSettings();
    });

    const exitLabel = this.isHost ? "end game" : "quit";
    this.createButton(exitLabel, centerX, startY + 2 * (btnH + gap), btnW, btnH, () => {
      sound.play("ui_select");
      this.close();
      if (this.onEndOrQuit) this.onEndOrQuit();
    }, COLORS.dangerRed);
  }

  createButton(text, x, y, width, height, onClick, textColor = null) {
    const btn = new PIXI.Container();
    btn.position.set(x, y);

    const bg = new PIXI.Graphics();
    const drawBg = (col, borderCol, borderW) => {
      bg.clear();
      bg.rect(-width / 2, -height / 2, width, height);
      bg.fill({ color: col });
      if (borderW > 0) bg.stroke({ color: borderCol, width: borderW });
    };
    drawBg(COLORS.btnNormal, COLORS.cardBorder, 3);
    btn.addChild(bg);

    const label = new PIXI.Text({
      text,
      style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.btn, fill: textColor || COLORS.textMain, padding: 4 }
    });
    label.roundPixels = true;
    label.anchor.set(0.5);
    btn.addChild(label);

    btn.eventMode = "static";
    btn.cursor = "pointer";
    btn.on("pointerover", () => drawBg(COLORS.btnHover, COLORS.btnActive, 4));
    btn.on("pointerout", () => drawBg(COLORS.btnNormal, COLORS.cardBorder, 3));
    btn.on("pointerdown", onClick);

    this.container.addChild(btn);
  }
}
