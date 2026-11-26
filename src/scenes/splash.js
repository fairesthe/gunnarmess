// --------------------
// two-stage splash screen: pre-splash image (click to start) -> sine fade splash matching python main.py
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, COLORS, FONT_SIZES } from "../constants.js";
import { assets } from "../assets.js";
import { input } from "../input.js";

export class SplashScene {
  constructor(app, onFinish) {
    this.app = app;
    this.onFinish = onFinish;
    this.container = new PIXI.Container();

    // stage: "pre-splash" | "splash"
    this.stage = "pre-splash";

    // timings matching main.py lines 72-75:
    this.splashDuration = 3.0;
    this.splashTimer = this.splashDuration;
    this.splashSkipping = false;
    this.splashAlpha = 0.0;

    this.init();
  }

  init() {
    const centerX = CANVAS_WIDTH / 2;
    const centerY = CANVAS_HEIGHT / 2;

    // black background backing
    this.bg = new PIXI.Graphics();
    this.bg.rect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
    this.bg.fill({ color: 0x000000 });
    this.container.addChild(this.bg);

    // pre-splash container with custom pre-splash image
    this.preSplashContainer = new PIXI.Container();

    const preSplashTex = assets.getTexture("pre_splash");
    if (preSplashTex) {
      this.preSplashSprite = new PIXI.Sprite(preSplashTex);
      this.preSplashSprite.anchor.set(0.5);
      this.preSplashSprite.position.set(centerX, centerY);
      this.preSplashContainer.addChild(this.preSplashSprite);
    } else {
      // fallback text prompt if image is missing
      const promptText = new PIXI.Text({
        text: "CLICK OR PRESS ANY KEY TO START",
        style: {
          fontFamily: "dogicapixel",
          fontSize: FONT_SIZES.small,
          fill: COLORS.textMain,
          align: "center",
          padding: 4
        }
      });
      promptText.roundPixels = true;
      promptText.anchor.set(0.5);
      promptText.position.set(centerX, centerY);
      this.preSplashContainer.addChild(promptText);
    }
    this.container.addChild(this.preSplashContainer);

    // splash screen container
    this.splashContainer = new PIXI.Container();
    this.splashContainer.visible = false;
    this.splashContainer.alpha = 0.0;

    const splashTex = assets.getTexture("splash");
    if (splashTex) {
      this.splashSprite = new PIXI.Sprite(splashTex);
      this.splashSprite.anchor.set(0.5);
      // scale splash to 1920x1080 matching core.py line 103
      this.splashSprite.width = CANVAS_WIDTH;
      this.splashSprite.height = CANVAS_HEIGHT;
      this.splashSprite.position.set(centerX, centerY);
      this.splashContainer.addChild(this.splashSprite);
    }
    this.container.addChild(this.splashContainer);

    // interactive pre-splash click
    this.container.eventMode = "static";
    this.container.cursor = "pointer";
    this.container.on("pointerdown", () => this.handleTrigger());
  }

  handleTrigger() {
    if (this.stage === "pre-splash") {
      // first stage: instantaneous cut into the blacked out splash with no transition
      this.stage = "splash";
      this.container.cursor = "default";
      this.app.canvas.style.cursor = "default";
      this.preSplashContainer.visible = false;
      this.splashContainer.visible = true;
      this.splashContainer.alpha = 0.0;
      this.splashTimer = this.splashDuration;
      this.splashAlpha = 0.0;
    } else if (this.stage === "splash") {
      // skippable with rapid fade out matching python line 436: max(0.0, alpha - dt * 600.0)
      this.splashSkipping = true;
    }
  }

  update(dt) {
    if (this.stage === "pre-splash") {
      // any key or gamepad button also triggers
      if (input.nav.select || input.nav.up || input.nav.down || input.nav.left || input.nav.right) {
        this.handleTrigger();
      }
      return;
    }

    if (this.stage === "splash") {
      // any key skips
      if (input.nav.select || input.nav.up || input.nav.down || input.nav.left || input.nav.right) {
        this.splashSkipping = true;
      }

      if (this.splashSkipping) {
        // rapid fade out when skipped
        this.splashAlpha = Math.max(0.0, this.splashAlpha - (dt * 600.0));
        if (this.splashAlpha <= 0.0) {
          if (this.onFinish) this.onFinish();
        }
      } else {
        this.splashTimer -= dt;
        const progress = Math.max(0.0, Math.min(1.0, 1.0 - (this.splashTimer / this.splashDuration)));
        // slow sine fade in and fade out matching python line 443: 255.0 * sin(progress * pi)
        this.splashAlpha = 255.0 * Math.sin(progress * Math.PI);
        if (this.splashTimer <= 0) {
          if (this.onFinish) this.onFinish();
        }
      }

      // update container alpha (normalized 0.0 - 1.0)
      const alphaNormalized = Math.max(0.0, Math.min(1.0, this.splashAlpha / 255.0));
      this.splashContainer.alpha = alphaNormalized;
    }
  }
}
