// --------------------
// victory zoom post-processing camera effect in pixi.js
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, COLORS } from "./constants.js";

export class VictorySlowdown {
  constructor(app, stageContainer) {
    this.app = app;
    this.stageContainer = stageContainer;
    this.active = false;
    this.timer = 0.0;
    this.maxDuration = 2.8;
    this.winner = null;

    this.badgeContainer = new PIXI.Container();
    this.badgeBg = new PIXI.Graphics();
    this.badgeText = new PIXI.Text({
      text: "P1 WON!",
      style: {
        fontFamily: "dogicapixel",
        fontSize: 36,
        fill: COLORS.readyGreen,
        align: "center"
      }
    });
    this.badgeText.anchor.set(0.5);

    this.badgeContainer.addChild(this.badgeBg);
    this.badgeContainer.addChild(this.badgeText);
    this.badgeContainer.visible = false;
    this.app.stage.addChild(this.badgeContainer);
  }

  start(winnerSlotIdx, winnerPosition, onComplete) {
    this.active = true;
    this.timer = 0.0;
    this.winner = winnerSlotIdx;
    this.targetPos = winnerPosition || { x: CANVAS_WIDTH / 2, y: CANVAS_HEIGHT / 2 };
    this.onComplete = onComplete;
    this.badgeContainer.visible = true;

    const winnerName = winnerSlotIdx !== null ? `P${winnerSlotIdx + 1} WON!` : "DRAW!";
    this.badgeText.text = winnerName;

    const centerX = CANVAS_WIDTH / 2;
    const badgeW = 640;
    const badgeH = 120;
    this.badgeBg.clear();
    this.badgeBg.rect(-badgeW / 2, -badgeH / 2, badgeW, badgeH);
    this.badgeBg.fill({ color: COLORS.cardBg });
    this.badgeBg.stroke({ color: COLORS.readyGreen, width: 6 });

    this.badgeContainer.position.set(centerX, 120);
  }

  update(dt) {
    if (!this.active) return;
    this.timer += dt;

    // smooth ease-in zoom towards winner
    const zoomRatio = Math.min(1.0, this.timer / 1.0);
    const ease = 1.0 - Math.pow(1.0 - zoomRatio, 2);
    const zoom = 1.0 + 1.25 * ease;

    // scale stage container anchored on winner position
    this.stageContainer.scale.set(zoom);
    this.stageContainer.pivot.set(this.targetPos.x, this.targetPos.y);
    this.stageContainer.position.set(CANVAS_WIDTH / 2, CANVAS_HEIGHT / 2);

    if (this.timer >= this.maxDuration) {
      this.reset();
      if (this.onComplete) this.onComplete();
    }
  }

  reset() {
    this.active = false;
    this.badgeContainer.visible = false;
    this.stageContainer.scale.set(1.0);
    this.stageContainer.pivot.set(0, 0);
    this.stageContainer.position.set(0, 0);
  }
}
