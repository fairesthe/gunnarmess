// --------------------
// mode and mess select checklist screen (1:1 with python menus.py lines 625-955)
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, COLORS, FONT_SIZES } from "../constants.js";
import { MINIGAMES } from "../minigames/index.js";
import { MESSES } from "../messes/index.js";
import { save } from "../save.js";
import { sound } from "../sound.js";
import { input } from "../input.js";

export class SelectChecklistScene {
  constructor(app, onDone) {
    this.app = app;
    this.onDone = onDone;
    this.container = new PIXI.Container();

    this.disabledMinigames = new Set(save.get("disabled_minigames", []));
    this.disabledMesses = new Set(save.get("disabled_messes", []));

    this.modesScrollY = 0;
    this.targetModesScrollY = 0;
    this.messesScrollY = 0;
    this.targetMessesScrollY = 0;
    this.maxModesScroll = 0;
    this.maxMessesScroll = 0;
    this.dragState = null;

    this.listContainer = new PIXI.Container();
    this.container.addChild(this.listContainer);

    this.onWheel = (e) => {
      const pos = input.clientToCanvas(e.clientX, e.clientY);
      const step = e.deltaY * 0.8;
      if (pos.x < CANVAS_WIDTH / 2) {
        this.targetModesScrollY = Math.max(0, Math.min(this.maxModesScroll, this.targetModesScrollY + step));
      } else {
        this.targetMessesScrollY = Math.max(0, Math.min(this.maxMessesScroll, this.targetMessesScrollY + step));
      }
    };
    this.onPointerMove = (e) => {
      if (!this.dragState) return;
      const pos = input.clientToCanvas(e.clientX, e.clientY);
      const { which, startY, startScroll, travel, maxScroll } = this.dragState;
      if (travel <= 0) return;
      const delta = ((pos.y - startY) / travel) * maxScroll;
      const next = Math.max(0, Math.min(maxScroll, startScroll + delta));
      if (which === "modes") {
        this.targetModesScrollY = next;
        this.modesScrollY = next;
      } else {
        this.targetMessesScrollY = next;
        this.messesScrollY = next;
      }
      this.syncScrollPositions();
    };
    this.onPointerUp = () => {
      this.dragState = null;
    };
    window.addEventListener("wheel", this.onWheel);
    window.addEventListener("pointermove", this.onPointerMove);
    window.addEventListener("pointerup", this.onPointerUp);

    this.init();
  }

  init() {
    const centerX = CANVAS_WIDTH / 2;

    const title = new PIXI.Text({
      text: "select modes and messes",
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
    title.position.set(centerX, 80);
    this.container.addChild(title);

    // done button at bottom
    const doneBtn = new PIXI.Container();
    doneBtn.position.set(centerX, CANVAS_HEIGHT - 60);
    const doneBg = new PIXI.Graphics();
    doneBg.rect(-180, -36, 360, 72);
    doneBg.fill({ color: COLORS.btnNormal });
    doneBtn.addChild(doneBg);

    const doneLabel = new PIXI.Text({
      text: "done",
      style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.btn, fill: COLORS.textMain, padding: 4 }
    });
    doneLabel.roundPixels = true;
    doneLabel.anchor.set(0.5);
    doneBtn.addChild(doneLabel);

    doneBtn.eventMode = "static";
    doneBtn.cursor = "pointer";
    doneBtn.on("pointerover", () => {
      doneBg.clear();
      doneBg.rect(-180, -36, 360, 72);
      doneBg.fill({ color: COLORS.btnHover });
      doneBg.stroke({ color: COLORS.btnActive, width: 4 });
    });
    doneBtn.on("pointerout", () => {
      doneBg.clear();
      doneBg.rect(-180, -36, 360, 72);
      doneBg.fill({ color: COLORS.btnNormal });
    });
    doneBtn.on("pointerdown", () => this.finish());
    this.container.addChild(doneBtn);

    this.renderList();
  }

  finish() {
    window.removeEventListener("wheel", this.onWheel);
    window.removeEventListener("pointermove", this.onPointerMove);
    window.removeEventListener("pointerup", this.onPointerUp);
    sound.play("ui_select");
    if (this.onDone) this.onDone();
  }

  persist() {
    save.set("disabled_minigames", [...this.disabledMinigames]);
    save.set("disabled_messes", [...this.disabledMesses]);
  }

  renderList() {
    this.listContainer.removeChildren();

    const centerX = CANVAS_WIDTH / 2;
    const colW = 780;
    const gap = 80;
    const leftX = centerX - colW - gap / 2;
    const rightX = centerX + gap / 2;
    const startY = 170;
    const headerH = 52;
    const viewTop = startY + headerH + 16;
    const viewBottom = CANVAS_HEIGHT - 110;
    const rowH = 56;
    const rowGap = 14;

    // headers
    this.createHeader("modes", leftX, startY, colW, headerH, COLORS.readyGreen, MINIGAMES, this.disabledMinigames);
    this.createHeader("messes", rightX, startY, colW, headerH, 0xffcd3c, MESSES, this.disabledMesses);

    // clamp scroll
    const viewH = viewBottom - viewTop;
    this.maxModesScroll = Math.max(0, MINIGAMES.length * (rowH + rowGap) - viewH);
    this.maxMessesScroll = Math.max(0, MESSES.length * (rowH + rowGap) - viewH);
    this.modesScrollY = Math.max(0, Math.min(this.modesScrollY, this.maxModesScroll));
    this.targetModesScrollY = Math.max(0, Math.min(this.targetModesScrollY, this.maxModesScroll));
    this.messesScrollY = Math.max(0, Math.min(this.messesScrollY, this.maxMessesScroll));
    this.targetMessesScrollY = Math.max(0, Math.min(this.targetMessesScrollY, this.maxMessesScroll));

    // --------------------
    // masked scroll columns
    // --------------------
    const createMaskedColumn = (colX) => {
      const clip = new PIXI.Container();
      const mask = new PIXI.Graphics();
      mask.rect(colX, viewTop, colW, viewH);
      mask.fill({ color: 0xffffff });
      clip.mask = mask;
      this.listContainer.addChild(mask);
      this.listContainer.addChild(clip);

      const inner = new PIXI.Container();
      clip.addChild(inner);
      return inner;
    };

    this.modesInner = createMaskedColumn(leftX);
    this.messesInner = createMaskedColumn(rightX);
    this.viewTop = viewTop;
    this.viewH = viewH;

    // modes column
    const itemW = colW - (this.maxModesScroll > 0 ? 32 : 0);
    MINIGAMES.forEach((m, i) => {
      const y = viewTop + i * (rowH + rowGap);
      const row = this.createRow(m.name, leftX, y, itemW, rowH, !this.disabledMinigames.has(m.name), () => {
        sound.play("ui_click");
        if (this.disabledMinigames.has(m.name)) this.disabledMinigames.delete(m.name);
        else this.disabledMinigames.add(m.name);
        this.persist();
        this.renderList();
      }, this.modesInner);
    });

    // messes column
    const messesItemW = colW - (this.maxMessesScroll > 0 ? 32 : 0);
    MESSES.forEach((m, i) => {
      const y = viewTop + i * (rowH + rowGap);
      this.createRow(m.name, rightX, y, messesItemW, rowH, !this.disabledMesses.has(m.name), () => {
        sound.play("ui_click");
        if (this.disabledMesses.has(m.name)) this.disabledMesses.delete(m.name);
        else this.disabledMesses.add(m.name);
        this.persist();
        this.renderList();
      }, this.messesInner);
    });

    // --------------------
    // draggable 22px scrollbars
    // --------------------
    const drawScrollbar = (which, sbX, maxScroll, contentH) => {
      if (maxScroll <= 0) return null;
      const track = new PIXI.Graphics();
      track.rect(sbX, viewTop, 22, viewH);
      track.fill({ color: 0x22242a });
      track.eventMode = "static";
      track.cursor = "pointer";
      this.listContainer.addChild(track);

      const thumbH = Math.max(44, Math.floor((viewH / Math.max(viewH, contentH)) * viewH));
      const travel = viewH - thumbH;
      const thumb = new PIXI.Graphics();
      thumb.rect(0, 0, 22, thumbH);
      thumb.fill({ color: 0xffffff });
      thumb.position.set(sbX, viewTop);
      thumb.eventMode = "static";
      thumb.cursor = "pointer";
      this.listContainer.addChild(thumb);

      thumb.on("pointerdown", (e) => {
        e.stopPropagation();
        const pos = input.clientToCanvas(e.clientX, e.clientY);
        this.dragState = {
          which,
          startY: pos.y,
          startScroll: which === "modes" ? this.modesScrollY : this.messesScrollY,
          travel,
          maxScroll
        };
      });

      track.on("pointerdown", (e) => {
        const pos = input.clientToCanvas(e.clientX, e.clientY);
        const ratio = Math.max(0, Math.min(1, (pos.y - viewTop - thumbH / 2) / Math.max(1, travel)));
        const next = ratio * maxScroll;
        if (which === "modes") this.targetModesScrollY = next;
        else this.targetMessesScrollY = next;
      });

      return { thumb, travel, maxScroll };
    };

    this.modesScrollbar = drawScrollbar("modes", leftX + colW - 22, this.maxModesScroll, MINIGAMES.length * (rowH + rowGap));
    this.messesScrollbar = drawScrollbar("messes", rightX + colW - 22, this.maxMessesScroll, MESSES.length * (rowH + rowGap));
    this.syncScrollPositions();
  }

  syncScrollPositions() {
    if (this.modesInner) this.modesInner.position.y = -this.modesScrollY;
    if (this.messesInner) this.messesInner.position.y = -this.messesScrollY;
    if (this.modesScrollbar) {
      const { thumb, travel, maxScroll } = this.modesScrollbar;
      thumb.position.y = this.viewTop + (maxScroll > 0 ? (this.modesScrollY / maxScroll) * travel : 0);
    }
    if (this.messesScrollbar) {
      const { thumb, travel, maxScroll } = this.messesScrollbar;
      thumb.position.y = this.viewTop + (maxScroll > 0 ? (this.messesScrollY / maxScroll) * travel : 0);
    }
  }

  update(dt) {
    if (input.nav.back) {
      this.finish();
      return;
    }
    const t = Math.min(1.0, dt * 14.0);
    let changed = false;
    if (Math.abs(this.targetModesScrollY - this.modesScrollY) > 0.1) {
      this.modesScrollY += (this.targetModesScrollY - this.modesScrollY) * t;
      changed = true;
    } else if (this.modesScrollY !== this.targetModesScrollY) {
      this.modesScrollY = this.targetModesScrollY;
      changed = true;
    }
    if (Math.abs(this.targetMessesScrollY - this.messesScrollY) > 0.1) {
      this.messesScrollY += (this.targetMessesScrollY - this.messesScrollY) * t;
      changed = true;
    } else if (this.messesScrollY !== this.targetMessesScrollY) {
      this.messesScrollY = this.targetMessesScrollY;
      changed = true;
    }
    if (changed) this.syncScrollPositions();
  }

  createHeader(titleText, x, y, w, h, accentColor, list, disabledSet) {
    const allChecked = list.every(item => !disabledSet.has(item.name));
    const btn = new PIXI.Container();
    btn.position.set(x, y);

    const bg = new PIXI.Graphics();
    bg.rect(0, 0, w, h);
    bg.fill({ color: COLORS.cardBg });
    bg.stroke({ color: COLORS.cardBorder, width: 3 });
    btn.addChild(bg);

    const title = new PIXI.Text({
      text: titleText,
      style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.medium, fill: accentColor, padding: 4 }
    });
    title.roundPixels = true;
    title.anchor.set(0, 0.5);
    title.position.set(20, h / 2);
    btn.addChild(title);

    const status = new PIXI.Text({
      text: allChecked ? "uncheck all" : "check all",
      style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.tiny, fill: COLORS.textMuted, padding: 4 }
    });
    status.roundPixels = true;
    status.anchor.set(1, 0.5);
    status.position.set(w - 20, h / 2);
    btn.addChild(status);

    btn.eventMode = "static";
    btn.cursor = "pointer";
    btn.on("pointerdown", () => {
      sound.play("ui_click");
      if (allChecked) list.forEach(item => disabledSet.add(item.name));
      else list.forEach(item => disabledSet.delete(item.name));
      this.persist();
      this.renderList();
    });

    this.listContainer.addChild(btn);
  }

  createRow(name, x, y, w, h, isChecked, onToggle, parent = this.listContainer) {
    const row = new PIXI.Container();
    row.position.set(x, y);

    const bg = new PIXI.Graphics();
    bg.rect(0, 0, w, h);
    bg.fill({ color: COLORS.cardBg });
    bg.stroke({ color: COLORS.cardBorder, width: 3 });
    row.addChild(bg);

    // checkbox
    const cbSize = 32;
    const cbY = Math.floor((h - cbSize) / 2);
    const cb = new PIXI.Graphics();
    cb.rect(16, cbY, cbSize, cbSize);
    cb.fill({ color: 0x18181c });
    cb.stroke({ color: isChecked ? COLORS.btnActive : COLORS.textMuted, width: 3 });
    row.addChild(cb);

    if (isChecked) {
      const cbFill = new PIXI.Graphics();
      cbFill.rect(22, cbY + 6, cbSize - 12, cbSize - 12);
      cbFill.fill({ color: COLORS.readyGreen });
      row.addChild(cbFill);
    }

    const label = new PIXI.Text({
      text: name.toLowerCase(),
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.small,
        fill: isChecked ? COLORS.textMain : COLORS.textMuted,
        padding: 4
      }
    });
    label.roundPixels = true;
    label.anchor.set(0, 0.5);
    label.position.set(64, h / 2);
    row.addChild(label);

    row.eventMode = "static";
    row.cursor = "pointer";
    row.on("pointerdown", onToggle);

    parent.addChild(row);
  }
}
