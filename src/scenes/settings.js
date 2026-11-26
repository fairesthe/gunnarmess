// --------------------
// settings screen (1:1 with python menus.py lines 215-424)
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, COLORS, FONT_SIZES } from "../constants.js";
import { sound } from "../sound.js";
import { save } from "../save.js";
import { input } from "../input.js";

export class SettingsScene {
  constructor(app, onBack) {
    this.app = app;
    this.onBack = onBack;
    this.container = new PIXI.Container();

    this.sfxPct = save.get("sfx_volume", 100);
    this.musicPct = save.get("music_volume", 70);
    this.showFps = save.get("show_fps", false);
    this.confirmDelete = false;
    this.selectedNavIdx = -1; // -1 for mouse, 0..5 for keyboard/controller

    this.itemsContainer = new PIXI.Container();
    this.container.addChild(this.itemsContainer);

    this.init();
  }

  init() {
    const centerX = CANVAS_WIDTH / 2;

    const title = new PIXI.Text({
      text: "settings",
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

    this.renderMenu();
  }

  renderMenu() {
    this.itemsContainer.removeChildren();

    const centerX = CANVAS_WIDTH / 2;
    const btnW = 480;
    const btnH = 64;
    const startY = 250;
    const gap = 14;

    this.menuItems = [];

    // 0. SFX volume slider
    this.menuItems.push(this.createSlider("sfx", centerX, startY, btnW, btnH, this.sfxPct, (newPct) => {
      this.sfxPct = newPct;
      save.set("sfx_volume", newPct);
      sound.setSfxVolume(newPct / 100.0);
    }, this.selectedNavIdx === 0));

    // 1. Music volume slider
    this.menuItems.push(this.createSlider("music", centerX, startY + (btnH + gap), btnW, btnH, this.musicPct, (newPct) => {
      this.musicPct = newPct;
      save.set("music_volume", newPct);
      sound.setMusicVolume(newPct / 100.0);
    }, this.selectedNavIdx === 1));

    // 2. Fullscreen toggle button
    const isFullscreen = !!document.fullscreenElement;
    const fsLabel = isFullscreen ? "fullscreen: on" : "fullscreen: off";
    this.menuItems.push(this.createButton(fsLabel, centerX, startY + 2 * (btnH + gap), btnW, btnH, () => {
      sound.play("ui_click");
      this.toggleFullscreen();
    }, null, this.selectedNavIdx === 2));

    // 3. FPS counter toggle button
    const fpsLabel = this.showFps ? "fps counter: on" : "fps counter: off";
    this.menuItems.push(this.createButton(fpsLabel, centerX, startY + 3 * (btnH + gap), btnW, btnH, () => {
      sound.play("ui_click");
      this.showFps = !this.showFps;
      save.set("show_fps", this.showFps);
      this.renderMenu();
    }, null, this.selectedNavIdx === 3));

    // 4. Delete save button
    const delLabel = this.confirmDelete ? "ARE YOU SURE?" : "delete save";
    const delColor = this.confirmDelete ? COLORS.dangerRed : COLORS.textMain;
    this.menuItems.push(this.createButton(delLabel, centerX, startY + 4 * (btnH + gap), btnW, btnH, () => {
      if (!this.confirmDelete) {
        sound.play("ui_click");
        this.confirmDelete = true;
        this.renderMenu();
      } else {
        sound.play("ui_select");
        save.deleteSave();
        this.confirmDelete = false;
        this.sfxPct = save.get("sfx_volume", 100);
        this.musicPct = save.get("music_volume", 70);
        this.showFps = save.get("show_fps", false);
        sound.setSfxVolume(this.sfxPct / 100.0);
        sound.setMusicVolume(this.musicPct / 100.0);
        this.renderMenu();
      }
    }, delColor, this.selectedNavIdx === 4));

    // 5. Back button
    this.menuItems.push(this.createButton("back", centerX, startY + 5 * (btnH + gap), btnW, btnH, () => {
      sound.play("ui_select");
      if (this.onBack) this.onBack();
    }, null, this.selectedNavIdx === 5));
  }

  toggleFullscreen() {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen().then(() => this.renderMenu()).catch(() => {});
    } else {
      document.exitFullscreen().then(() => this.renderMenu()).catch(() => {});
    }
  }

  createSlider(label, x, y, width, height, valuePct, onValChange, isSelected) {
    const box = new PIXI.Container();
    box.position.set(Math.floor(x), Math.floor(y));

    const bg = new PIXI.Graphics();
    const drawBg = (borderColor, borderWidth) => {
      bg.clear();
      bg.rect(-width / 2, -height / 2, width, height);
      bg.fill({ color: COLORS.cardBg });
      bg.stroke({ color: borderColor, width: borderWidth });
    };
    drawBg(isSelected ? COLORS.btnActive : COLORS.cardBorder, isSelected ? 4 : 2);
    box.addChild(bg);

    const labelText = new PIXI.Text({
      text: label,
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.btn,
        fill: COLORS.textMain,
        padding: 4
      }
    });
    labelText.roundPixels = true;
    labelText.anchor.set(0, 0.5);
    labelText.position.set(-width / 2 + 28, 0);
    box.addChild(labelText);

    // comfortable track spacing: 180px track, 120px margin from right edge
    const trackW = 180;
    const trackH = 10;
    const trackStartX = width / 2 - trackW - 120;

    const trackGfx = new PIXI.Graphics();
    box.addChild(trackGfx);

    const pctText = new PIXI.Text({
      text: `${Math.round(valuePct)}%`,
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.small,
        fill: COLORS.textMuted,
        padding: 4
      }
    });
    pctText.roundPixels = true;
    pctText.anchor.set(1, 0.5);
    pctText.position.set(width / 2 - 20, 0);
    box.addChild(pctText);

    const updateSlider = (pct) => {
      trackGfx.clear();
      trackGfx.rect(trackStartX, -trackH / 2, trackW, trackH);
      trackGfx.fill({ color: 0x202020 });

      const fillW = Math.floor(trackW * (pct / 100.0));
      if (fillW > 0) {
        trackGfx.rect(trackStartX, -trackH / 2, fillW, trackH);
        trackGfx.fill({ color: COLORS.readyGreen });
      }

      const thumbX = trackStartX + fillW;
      trackGfx.rect(thumbX - 6, -16, 12, 32);
      trackGfx.fill({ color: COLORS.textMain });

      pctText.text = `${Math.round(pct)}%`;
    };

    updateSlider(valuePct);

    // bulletproof native drag tracking
    const updateFromClientCoords = (clientX) => {
      const canvasPos = input.clientToCanvas(clientX, 0);
      const boxLeftX = x - width / 2;
      const trackAbsoluteStartX = boxLeftX + (width / 2 + trackStartX);
      const relX = Math.max(0, Math.min(trackW, canvasPos.x - trackAbsoluteStartX));
      const newPct = Math.round((relX / trackW) * 100);
      updateSlider(newPct);
      onValChange(newPct);
    };

    box.eventMode = "static";
    box.cursor = "pointer";

    box.on("pointerover", () => {
      if (input.inputMode === "mouse") drawBg(COLORS.btnActive, 4);
    });
    box.on("pointerout", () => {
      if (input.inputMode === "mouse") drawBg(COLORS.cardBorder, 2);
    });

    box.on("pointerdown", (e) => {
      drawBg(COLORS.btnActive, 4);
      updateFromClientCoords(e.clientX);

      const onMove = (moveEvt) => {
        updateFromClientCoords(moveEvt.clientX);
      };

      const onUp = () => {
        drawBg(COLORS.cardBorder, 2);
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
      };

      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
    });

    this.itemsContainer.addChild(box);
    return {
      type: "slider",
      action: (delta) => {
        const cur = label === "sfx" ? this.sfxPct : this.musicPct;
        const nxt = Math.max(0, Math.min(100, cur + delta * 5));
        updateSlider(nxt);
        onValChange(nxt);
        sound.play("ui_click");
      }
    };
  }

  createButton(text, x, y, width, height, onClick, textColor = null, isSelected = false) {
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
        fontSize: FONT_SIZES.small,
        fill: textColor || COLORS.textMain,
        align: "center",
        padding: 4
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

    this.itemsContainer.addChild(btn);
    return {
      type: "button",
      action: onClick
    };
  }

  update(dt) {
    const numItems = this.menuItems.length;

    // keyboard / controller navigation matching menus.py
    if (input.nav.inputMode === "controller") {
      if (this.selectedNavIdx === -1) {
        this.selectedNavIdx = 0;
        this.renderMenu();
      }

      if (input.nav.up) {
        this.confirmDelete = false;
        this.selectedNavIdx = (this.selectedNavIdx - 1 + numItems) % numItems;
        this.renderMenu();
      } else if (input.nav.down) {
        this.confirmDelete = false;
        this.selectedNavIdx = (this.selectedNavIdx + 1) % numItems;
        this.renderMenu();
      }

      // left / right slider adjustments
      if (this.selectedNavIdx === 0 || this.selectedNavIdx === 1) {
        if (input.nav.left) {
          this.menuItems[this.selectedNavIdx].action(-1);
        } else if (input.nav.right) {
          this.menuItems[this.selectedNavIdx].action(1);
        }
      }

      // select / activate button
      if (input.nav.select) {
        const item = this.menuItems[this.selectedNavIdx];
        if (item && item.type === "button") {
          item.action();
        }
      }

      if (input.nav.back) {
        if (this.onBack) this.onBack();
      }
    } else {
      if (this.selectedNavIdx !== -1) {
        this.selectedNavIdx = -1;
        this.renderMenu();
      }
    }
  }
}
