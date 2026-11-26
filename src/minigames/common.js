// --------------------
// shared minigame helpers: pixel texture loading, backgrounds, timer bar, crates
// --------------------

import * as PIXI from "pixi.js";
import Matter from "matter-js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, SCREEN_BOUNDS, COLORS, FONT_SIZES } from "../constants.js";

const { Bodies, World } = Matter;

export async function loadPixelTexture(url) {
  try {
    const tex = await PIXI.Assets.load(url);
    tex.source.scaleMode = "nearest";
    return tex;
  } catch (e) {
    return null;
  }
}

export async function setupMinigameBackground(container, folderName) {
  const bgSprite = new PIXI.Sprite();
  bgSprite.width = CANVAS_WIDTH;
  bgSprite.height = CANVAS_HEIGHT;
  container.addChildAt(bgSprite, 0);

  const tex = await loadPixelTexture(`./resources/minigames/${folderName}/background.png`);
  if (tex) {
    bgSprite.texture = tex;
  } else {
    const fallback = new PIXI.Graphics();
    fallback.rect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
    fallback.fill({ color: 0x16181e });
    container.addChildAt(fallback, 0);
  }
  return bgSprite;
}

export class TimerBarHud {
  constructor(parentContainer) {
    this.container = new PIXI.Container();
    this.gfx = new PIXI.Graphics();
    this.container.addChild(this.gfx);

    this.icon = new PIXI.Sprite();
    this.icon.width = 28;
    this.icon.height = 28;
    this.icon.anchor.set(0.5);
    this.container.addChild(this.icon);

    loadPixelTexture("./resources/ui/timer_icon.png").then(tex => {
      if (tex) this.icon.texture = tex;
    });

    parentContainer.addChild(this.container);
  }

  update(remaining, total) {
    const w = 420;
    const h = 14;
    const x = CANVAS_WIDTH / 2 - w / 2;
    const y = 26;
    const ratio = Math.max(0, Math.min(1, remaining / Math.max(0.001, total)));

    this.gfx.clear();
    this.gfx.rect(x, y, w, h);
    this.gfx.fill({ color: 0x14161d });
    this.gfx.stroke({ color: 0x333845, width: 2 });

    if (ratio > 0) {
      this.gfx.rect(x + 2, y + 2, Math.floor((w - 4) * ratio), h - 4);
      this.gfx.fill({ color: ratio < 0.25 ? COLORS.dangerRed : COLORS.readyGreen });
    }

    this.icon.position.set(x - 24, y + h / 2);
  }
}

export async function spawnArenaCrates(world, container, count = 6) {
  const crateTex = await loadPixelTexture("./resources/minigames/crate.png");
  const crates = [];
  for (let i = 0; i < count; i++) {
    const cx = SCREEN_BOUNDS.left + 160 + Math.random() * (SCREEN_BOUNDS.right - SCREEN_BOUNDS.left - 320);
    const cy = SCREEN_BOUNDS.top + 160 + Math.random() * (SCREEN_BOUNDS.bottom - SCREEN_BOUNDS.top - 320);
    const body = Bodies.rectangle(cx, cy, 56, 56, {
      restitution: 0.75,
      frictionAir: 0.06,
      density: 0.002,
      inertia: Infinity // lock crate rotation 1:1 with python pymunk
    });
    World.add(world, body);

    let sprite = null;
    if (crateTex) {
      sprite = new PIXI.Sprite(crateTex);
      sprite.anchor.set(0.5);
      sprite.width = 56;
      sprite.height = 56;
      container.addChild(sprite);
    }
    crates.push({ body, sprite });
  }
  return crates;
}

export function syncCrateSprites(crates) {
  for (const c of crates) {
    if (c.sprite) {
      c.sprite.position.set(c.body.position.x, c.body.position.y);
      c.sprite.rotation = c.body.angle;
    }
  }
}
