// --------------------
// title screen scene in pixi.js (with full keyboard & gamepad navigation)
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, COLORS, FONT_SIZES } from "../constants.js";
import { assets } from "../assets.js";
import { sound } from "../sound.js";
import { input } from "../input.js";

export class TitleScene {
  constructor(app, onPlay, onSettings, onAchievements, onCredits) {
    this.app = app;
    this.container = new PIXI.Container();
    this.swayTimer = 0.0;
    this.onPlay = onPlay;
    this.onSettings = onSettings;
    this.onAchievements = onAchievements;
    this.onCredits = onCredits;
    this.selectedNavIdx = -1;

    this.buttonsContainer = new PIXI.Container();
    this.container.addChild(this.buttonsContainer);

    this.init();
  }

  init() {
    const centerX = CANVAS_WIDTH / 2;
    const currentH = CANVAS_HEIGHT;

    const titleTex = assets.getTexture("title");
    if (titleTex) {
      this.titleSprite = new PIXI.Sprite(titleTex);
      this.titleSprite.anchor.set(0.5);
      this.titleSprite.scale.set(1.6);
      this.titleSprite.position.set(centerX, Math.floor(currentH / 3) - 75);
      this.container.addChild(this.titleSprite);
    } else {
      const fallbackText = new PIXI.Text({
        text: "gunnar mess",
        style: {
          fontFamily: "dogicapixel",
          fontSize: 46,
          fill: COLORS.textMain,
          align: "center",
          padding: 8
        }
      });
      fallbackText.anchor.set(0.5);
      fallbackText.position.set(centerX, Math.floor(currentH / 3) - 75);
      this.titleSprite = fallbackText;
      this.container.addChild(this.titleSprite);
    }

    this.renderButtons();
  }

  renderButtons() {
    this.buttonsContainer.removeChildren();
    this.buttons = [];

    const centerX = CANVAS_WIDTH / 2;
    const currentH = CANVAS_HEIGHT;
    const btnW = 400;
    const btnH = 74;
    const gap = 16;
    const startY = Math.floor(currentH / 3) + 135;

    // 0. play
    this.buttons.push(this.createButton("play", centerX, startY, btnW, btnH, () => {
      sound.play("ui_select");
      if (this.onPlay) this.onPlay();
    }, this.selectedNavIdx === 0));

    // 1. settings
    this.buttons.push(this.createButton("settings", centerX, startY + (btnH + gap), btnW, btnH, () => {
      sound.play("ui_select");
      if (this.onSettings) this.onSettings();
    }, this.selectedNavIdx === 1));

    // 2. achievements
    this.buttons.push(this.createButton("achievements", centerX, startY + 2 * (btnH + gap), btnW, btnH, () => {
      sound.play("ui_select");
      if (this.onAchievements) this.onAchievements();
    }, this.selectedNavIdx === 2));

    // 3. credits
    this.buttons.push(this.createButton("credits", centerX, startY + 3 * (btnH + gap), btnW, btnH, () => {
      sound.play("ui_select");
      if (this.onCredits) this.onCredits();
    }, this.selectedNavIdx === 3));
  }

  createButton(text, x, y, width, height, onClick, isSelected = false) {
    const btn = new PIXI.Container();
    btn.position.set(Math.floor(x), Math.floor(y));

    const bg = new PIXI.Graphics();
    const drawBg = (color, borderColor, borderWidth) => {
      bg.clear();
      bg.rect(-width / 2, -height / 2, width, height);
      bg.fill({ color });
      if (borderWidth > 0) {
        bg.stroke({ color: borderColor, width: borderWidth });
      }
    };

    drawBg(COLORS.btnNormal, isSelected ? COLORS.btnActive : 0x000000, isSelected ? 4 : 0);
    btn.addChild(bg);

    const label = new PIXI.Text({
      text,
      style: {
        fontFamily: "dogicapixel",
        fontSize: 26,
        fill: COLORS.textMain,
        align: "center",
        padding: 6
      }
    });
    label.roundPixels = true;
    label.anchor.set(0.5);
    btn.addChild(label);

    btn.eventMode = "static";
    btn.cursor = "pointer";

    btn.on("pointerover", () => {
      drawBg(COLORS.btnHover, COLORS.btnActive, 4);
    });

    btn.on("pointerout", () => {
      drawBg(COLORS.btnNormal, 0x000000, 0);
    });

    btn.on("pointerdown", onClick);

    this.buttonsContainer.addChild(btn);
    return { action: onClick };
  }

  update(dt) {
    this.swayTimer += dt;
    if (this.titleSprite) {
      const swayDeg = Math.sin(this.swayTimer * 2.2) * 3.5;
      this.titleSprite.rotation = (swayDeg * Math.PI) / 180;
    }

    // keyboard / gamepad navigation matching python menus.py
    if (input.nav.inputMode === "controller") {
      const numBtns = this.buttons.length;

      if (this.selectedNavIdx === -1) {
        this.selectedNavIdx = 0;
        this.renderButtons();
      }

      if (input.nav.up) {
        this.selectedNavIdx = (this.selectedNavIdx - 1 + numBtns) % numBtns;
        sound.play("ui_click");
        this.renderButtons();
      } else if (input.nav.down) {
        this.selectedNavIdx = (this.selectedNavIdx + 1) % numBtns;
        sound.play("ui_click");
        this.renderButtons();
      }

      if (input.nav.select && this.selectedNavIdx >= 0) {
        const b = this.buttons[this.selectedNavIdx];
        if (b && b.action) b.action();
      }
    } else {
      if (this.selectedNavIdx !== -1) {
        this.selectedNavIdx = -1;
        this.renderButtons();
      }
    }
  }
}
