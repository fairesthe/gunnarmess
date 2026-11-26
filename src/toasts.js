// --------------------
// toast notification system matching python core.py (lines 430-545)
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, COLORS, FONT_SIZES } from "./constants.js";
import { assets } from "./assets.js";

class ToastManager {
  constructor() {
    this.activeToasts = [];
    this.container = new PIXI.Container();
  }

  showToast(message, iconAlias = null, options = {}) {
    const category = options.category || null;

    // if category is specified, clear previous of same category
    if (category) {
      this.activeToasts = this.activeToasts.filter(t => t.category !== category);
    }

    const toast = {
      message,
      iconAlias,
      duration: options.duration || 3.2,
      slideTime: 0.35,
      elapsed: 0.0,
      accentColor: options.accentColor || COLORS.btnActive,
      category,
      preserve: options.preserve || false,
      currY: null
    };

    this.activeToasts.push(toast);
  }

  update(dt) {
    for (const t of this.activeToasts) {
      if (t.category === "death") {
        t.elapsed = Math.min(t.slideTime, t.elapsed + dt);
      } else {
        t.elapsed += dt;
      }
    }

    this.activeToasts = this.activeToasts.filter(
      t => t.category === "death" || t.elapsed < t.duration
    );

    this.renderToasts(dt);
  }

  renderToasts(dt) {
    this.container.removeChildren();
    if (this.activeToasts.length === 0) return;

    const marginTop = 36;
    const marginRight = 36;
    const toastH = 64;

    this.activeToasts.forEach((t, idx) => {
      const toastGfx = new PIXI.Container();

      // create text
      const txt = new PIXI.Text({
        text: t.message,
        style: {
          fontFamily: "dogicapixel",
          fontSize: FONT_SIZES.tiny, // 14px exactly matching font_tiny
          fill: COLORS.textMain,
          padding: 4
        }
      });
      txt.roundPixels = true;

      // icon setup (supports both asset aliases and direct image paths)
      let icTex = t.iconAlias ? assets.getTexture(t.iconAlias) : null;
      if (!icTex && t.iconAlias && t.iconAlias.includes("/")) {
        if (!t._loadingTex) {
          t._loadingTex = true;
          PIXI.Assets.load(t.iconAlias).then(tex => {
            tex.source.scaleMode = "nearest";
            t._loadedTex = tex;
          }).catch(() => {});
        }
        icTex = t._loadedTex || null;
      }
      let icSprite = null;
      let protrusion = 0;
      let iconSpace = 0;

      if (icTex) {
        icSprite = new PIXI.Sprite(icTex);
        // target size (76, 76)
        icSprite.width = 64;
        icSprite.height = 64;
        protrusion = 20;
        iconSpace = icSprite.width - protrusion + 16;
      }

      const toastW = Math.max(280, txt.width + iconSpace + 40);
      const targetX = CANVAS_WIDTH - toastW - marginRight;
      const startX = CANVAS_WIDTH + 20;
      const targetY = marginTop + idx * (toastH + 16);

      // smooth vertical glide
      if (t.currY === null) {
        t.currY = targetY;
      } else {
        t.currY += (targetY - t.currY) * Math.min(1.0, dt * 14.0);
      }

      // horizontal slide in / slide out
      const progress = t.elapsed;
      const total = t.duration;
      const slide = t.slideTime;
      let currX = targetX;

      if (progress < slide) {
        const ratio = progress / slide;
        currX = startX + (targetX - startX) * (1 - (1 - ratio) * (1 - ratio));
      } else if (progress > total - slide && t.category !== "death") {
        const ratio = (total - progress) / slide;
        currX = startX + (targetX - startX) * (ratio * ratio);
      }

      toastGfx.position.set(Math.floor(currX), Math.floor(t.currY));

      // card background: card_bg (12, 12, 12), border card_border (32, 32, 32), width=3
      const bg = new PIXI.Graphics();
      bg.rect(0, 0, toastW, toastH);
      bg.fill({ color: COLORS.cardBg });
      bg.stroke({ color: COLORS.cardBorder, width: 3 });

      // accent bar on left edge: 6px wide
      bg.rect(0, 0, 6, toastH);
      bg.fill({ color: t.accentColor });
      toastGfx.addChild(bg);

      // icon positioning
      if (icSprite) {
        const icX = -protrusion;
        const icY = Math.floor((toastH - icSprite.height) / 2);

        // outline border behind icon
        const icBorder = new PIXI.Graphics();
        icBorder.rect(icX - 2, icY - 2, icSprite.width + 4, icSprite.height + 4);
        icBorder.fill({ color: 0x000000 });
        icBorder.stroke({ color: COLORS.cardBorder, width: 2 });
        toastGfx.addChild(icBorder);

        icSprite.position.set(icX, icY);
        toastGfx.addChild(icSprite);

        txt.anchor.set(0, 0.5);
        txt.position.set(icSprite.width - protrusion + 16, Math.floor(toastH / 2));
      } else {
        txt.anchor.set(0.5);
        txt.position.set(Math.floor(toastW / 2), Math.floor(toastH / 2));
      }

      toastGfx.addChild(txt);
      this.container.addChild(toastGfx);
    });
  }

  clear() {
    this.activeToasts = [];
    this.container.removeChildren();
  }
}

export const toasts = new ToastManager();
