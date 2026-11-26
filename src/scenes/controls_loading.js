// --------------------
// pre-game control chart loading screen (1:1 with python main.py)
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, COLORS } from "../constants.js";
import { assets } from "../assets.js";
import { input } from "../input.js";

export class ControlsLoadingScene {
  constructor(app, onFinish) {
    this.app = app;
    this.onFinish = onFinish;
    this.container = new PIXI.Container();
    this.timer = 5.0;
    this.done = false;
    this.init();
  }

  init() {
    const bg = new PIXI.Graphics();
    bg.rect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
    bg.fill({ color: COLORS.bgDark });
    this.container.addChild(bg);

    const chartTex = assets.getTexture("control_chart");
    if (chartTex) {
      const chart = new PIXI.Sprite(chartTex);
      chart.width = CANVAS_WIDTH;
      chart.height = CANVAS_HEIGHT;
      this.container.addChild(chart);
    }

    const spinTex = assets.getTexture("spinner");
    if (spinTex) {
      this.spinner = new PIXI.Sprite(spinTex);
      this.spinner.anchor.set(0.5);
      this.spinner.width = 56;
      this.spinner.height = 56;
      this.spinner.position.set(CANVAS_WIDTH - 64, CANVAS_HEIGHT - 64);
      this.container.addChild(this.spinner);
    }

    this.container.eventMode = "static";
    this.container.cursor = "pointer";
    this.container.on("pointerdown", () => this.finish());
  }

  finish() {
    if (this.done) return;
    this.done = true;
    if (this.onFinish) this.onFinish();
  }

  update(dt) {
    this.timer -= dt;
    if (this.spinner) {
      this.spinner.rotation += dt * 6.0;
    }
    if (this.timer <= 0 || input.nav.select) {
      this.finish();
    }
  }
}
