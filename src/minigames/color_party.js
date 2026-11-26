// --------------------
// color party minigame (1:1 with python minigames/color_party.py)
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, SCREEN_BOUNDS, FONT_SIZES } from "../constants.js";
import { sound } from "../sound.js";

const PALETTE = [
  { rgb: [0, 0, 0], name: "black" },
  { rgb: [107, 114, 128], name: "grey" },
  { rgb: [255, 255, 255], name: "white" },
  { rgb: [254, 215, 170], name: "tan" },
  { rgb: [120, 53, 15], name: "brown" },
  { rgb: [239, 68, 68], name: "red" },
  { rgb: [249, 115, 22], name: "orange" },
  { rgb: [234, 179, 8], name: "yellow" },
  { rgb: [132, 204, 22], name: "lime" },
  { rgb: [22, 163, 74], name: "green" },
  { rgb: [6, 182, 212], name: "cyan" },
  { rgb: [37, 99, 235], name: "blue" },
  { rgb: [147, 51, 234], name: "purple" },
  { rgb: [236, 72, 153], name: "pink" }
];

function getClosestPaletteName(r, g, b) {
  let bestDist = 999999;
  let bestName = "color";
  for (const p of PALETTE) {
    const dr = r - p.rgb[0];
    const dg = g - p.rgb[1];
    const db = b - p.rgb[2];
    const dist = dr * dr + dg * dg + db * db;
    if (dist < bestDist) {
      bestDist = dist;
      bestName = p.name;
    }
  }
  return bestDist > 3200 ? "color" : bestName;
}

const MAP_COUNT = 13;

export class ColorPartyMinigame {
  constructor(app, world, players) {
    this.app = app;
    this.world = world;
    this.players = players;

    this.name = "color party";
    this.description = "stand on the target color before time runs out or fall into the abyss";

    this.roundDuration = 60.0;
    this.roundTime = 0.0;
    this.state = "countdown"; // "countdown" | "dropped"
    this.timer = 0.0;
    this.maxTimer = 4.5;
    this.cycleCount = 0;

    this.targetColorRgb = [255, 255, 255];
    this.targetColorName = "white";
    this.targetColorHex = 0xffffff;

    this.container = new PIXI.Container();
    this.backdropSprite = new PIXI.Sprite();
    this.mapSprite = new PIXI.Sprite();
    this.droppedSprite = new PIXI.Sprite();
    this.borderGfx = new PIXI.Graphics();
    this.hudContainer = new PIXI.Container();

    this.container.addChild(this.backdropSprite);
    this.container.addChild(this.mapSprite);
    this.container.addChild(this.droppedSprite);
    this.container.addChild(this.borderGfx);
    this.container.addChild(this.hudContainer);

    // offscreen canvas for pixel sampling and dropped-tile masking
    this.mapCanvas = document.createElement("canvas");
    this.mapCanvas.width = CANVAS_WIDTH;
    this.mapCanvas.height = CANVAS_HEIGHT;
    this.mapCtx = this.mapCanvas.getContext("2d", { willReadFrequently: true });
    this.currentPixels = null;

    this.loadedMaps = [];
    this.ready = false;

    this.initHud();
    this.loadAssets();
  }

  async loadAssets() {
    // load hole backdrop
    try {
      const holeTex = await PIXI.Assets.load("./resources/minigames/color_party/hole.png");
      holeTex.source.scaleMode = "nearest";
      this.backdropSprite.texture = holeTex;
      this.backdropSprite.width = CANVAS_WIDTH;
      this.backdropSprite.height = CANVAS_HEIGHT;
    } catch (e) {
      // fallback dark abyss
    }

    // load safe / unsafe icons
    try {
      const safeTex = await PIXI.Assets.load("./resources/minigames/color_party/safe.png");
      safeTex.source.scaleMode = "nearest";
      this.safeIcon.texture = safeTex;
      const unsafeTex = await PIXI.Assets.load("./resources/minigames/color_party/unsafe.png");
      unsafeTex.source.scaleMode = "nearest";
      this.unsafeIcon.texture = unsafeTex;
    } catch (e) {}

    // load all 13 map images
    for (let i = 1; i <= MAP_COUNT; i++) {
      try {
        const img = new Image();
        img.src = `./resources/minigames/color_party/maps/map${i}.png`;
        await new Promise((res, rej) => {
          img.onload = res;
          img.onerror = rej;
        });
        this.loadedMaps.push(img);
      } catch (e) {}
    }

    this.ready = true;
    this.nextRound();
  }

  initHud() {
    const centerX = CANVAS_WIDTH / 2;

    this.cardContainer = new PIXI.Container();
    this.cardContainer.position.set(centerX, 50);

    this.cardBg = new PIXI.Graphics();
    this.cardContainer.addChild(this.cardBg);

    this.cardText = new PIXI.Text({
      text: "WHITE",
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.medium,
        fill: 0xffffff,
        align: "center",
        padding: 4
      }
    });
    this.cardText.roundPixels = true;
    this.cardText.anchor.set(0.5);
    this.cardContainer.addChild(this.cardText);

    this.safeIcon = new PIXI.Sprite();
    this.safeIcon.width = 32;
    this.safeIcon.height = 32;
    this.safeIcon.anchor.set(0.5);
    this.safeIcon.position.set(130, 0);
    this.safeIcon.visible = false;
    this.cardContainer.addChild(this.safeIcon);

    this.unsafeIcon = new PIXI.Sprite();
    this.unsafeIcon.width = 32;
    this.unsafeIcon.height = 32;
    this.unsafeIcon.anchor.set(0.5);
    this.unsafeIcon.position.set(130, 0);
    this.unsafeIcon.visible = false;
    this.cardContainer.addChild(this.unsafeIcon);

    this.timerGfx = new PIXI.Graphics();
    this.hudContainer.addChild(this.cardContainer);
    this.hudContainer.addChild(this.timerGfx);

    // arena boundary outline
    this.borderGfx.rect(
      SCREEN_BOUNDS.left,
      SCREEN_BOUNDS.top,
      SCREEN_BOUNDS.right - SCREEN_BOUNDS.left,
      SCREEN_BOUNDS.bottom - SCREEN_BOUNDS.top
    );
    this.borderGfx.stroke({ color: 0x333845, width: 4 });
  }

  nextRound() {
    if (!this.ready || this.loadedMaps.length === 0) return;

    this.cycleCount++;
    this.state = "countdown";
    this.maxTimer = Math.max(1.8, 4.5 - this.cycleCount * 0.35);
    this.timer = this.maxTimer;

    // pick random map and draw to offscreen canvas
    const mapImg = this.loadedMaps[Math.floor(Math.random() * this.loadedMaps.length)];
    this.mapCtx.imageSmoothingEnabled = false;
    this.mapCtx.clearRect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
    this.mapCtx.drawImage(mapImg, 0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);

    const imgData = this.mapCtx.getImageData(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
    this.currentPixels = imgData.data;

    // sample colors at step 4 matching color_party.py
    const counts = new Map();
    let totalSamples = 0;
    for (let y = 0; y < CANVAS_HEIGHT; y += 4) {
      for (let x = 0; x < CANVAS_WIDTH; x += 4) {
        const idx = (y * CANVAS_WIDTH + x) * 4;
        const a = this.currentPixels[idx + 3];
        if (a < 32) continue;
        const key = `${this.currentPixels[idx]},${this.currentPixels[idx + 1]},${this.currentPixels[idx + 2]}`;
        counts.set(key, (counts.get(key) || 0) + 1);
        totalSamples++;
      }
    }

    const validColors = [];
    for (const [key, cnt] of counts.entries()) {
      if (cnt / Math.max(1, totalSamples) >= 0.015) {
        validColors.push(key.split(",").map(Number));
      }
    }
    if (validColors.length === 0) validColors.push([255, 255, 255]);

    this.targetColorRgb = validColors[Math.floor(Math.random() * validColors.length)];
    const [tr, tg, tb] = this.targetColorRgb;
    this.targetColorName = getClosestPaletteName(tr, tg, tb);
    this.targetColorHex = (tr << 16) | (tg << 8) | tb;

    // full map texture
    this.mapSprite.texture = PIXI.Texture.from(this.mapCanvas);
    this.mapSprite.texture.source.update();
    this.mapSprite.visible = true;
    this.droppedSprite.visible = false;

    // build dropped-floor texture (only target color remains)
    const dropCanvas = document.createElement("canvas");
    dropCanvas.width = CANVAS_WIDTH;
    dropCanvas.height = CANVAS_HEIGHT;
    const dropCtx = dropCanvas.getContext("2d");
    const dropData = new ImageData(new Uint8ClampedArray(this.currentPixels), CANVAS_WIDTH, CANVAS_HEIGHT);
    const d = dropData.data;
    for (let i = 0; i < d.length; i += 4) {
      if (d[i] !== tr || d[i + 1] !== tg || d[i + 2] !== tb) {
        d[i + 3] = 0;
      }
    }
    dropCtx.putImageData(dropData, 0, 0);
    this.droppedSprite.texture = PIXI.Texture.from(dropCanvas);

    this.updateCard();
  }

  updateCard() {
    const cardW = 340;
    const cardH = 60;

    this.cardBg.clear();
    this.cardBg.rect(-cardW / 2, -cardH / 2, cardW, cardH);
    this.cardBg.fill({ color: 0x14161d });
    this.cardBg.stroke({ color: this.targetColorHex, width: 4 });

    this.cardBg.rect(-cardW / 2 + 16, -18, 36, 36);
    this.cardBg.fill({ color: this.targetColorHex });
    this.cardBg.stroke({ color: 0x000000, width: 2 });

    this.cardText.text = this.targetColorName.toUpperCase();
    this.cardText.style.fill = this.targetColorHex;
    this.cardText.position.set(10, 0);
  }

  isPointSafe(px, py) {
    if (!this.currentPixels) return true;
    const x = Math.max(0, Math.min(CANVAS_WIDTH - 1, Math.floor(px)));
    const y = Math.max(0, Math.min(CANVAS_HEIGHT - 1, Math.floor(py)));
    const idx = (y * CANVAS_WIDTH + x) * 4;
    const [tr, tg, tb] = this.targetColorRgb;
    return (
      this.currentPixels[idx] === tr &&
      this.currentPixels[idx + 1] === tg &&
      this.currentPixels[idx + 2] === tb
    );
  }

  dropTiles() {
    this.state = "dropped";
    this.timer = 1.6;
    sound.play("explosion");

    this.mapSprite.visible = false;
    this.droppedSprite.visible = true;

    this.players.forEach(p => {
      if (!p.alive) return;
      if (!this.isPointSafe(p.position.x, p.position.y)) {
        this.eliminatePlayer(p);
      }
    });
  }

  eliminatePlayer(player) {
    player.alive = false;
    sound.play("smack");
    player.body.collisionFilter.mask = 0;
  }

  update(dt) {
    if (!this.ready) return null;

    this.roundTime += dt;
    this.timer -= dt;

    // show safe/unsafe icon for P1
    const p1 = this.players[0];
    if (p1 && p1.alive) {
      const safe = this.isPointSafe(p1.position.x, p1.position.y);
      this.safeIcon.visible = safe;
      this.unsafeIcon.visible = !safe;
    } else {
      this.safeIcon.visible = false;
      this.unsafeIcon.visible = false;
    }

    if (this.state === "countdown") {
      if (this.timer <= 0) {
        this.dropTiles();
      }
    } else if (this.state === "dropped") {
      if (this.timer <= 0) {
        const alivePlayers = this.players.filter(p => p.alive);
        if (alivePlayers.length <= 1) {
          return alivePlayers[0] ? alivePlayers[0].slotIdx : "draw";
        }
        this.nextRound();
      }
    }

    this.renderHud();
    return null;
  }

  renderHud() {
    this.timerGfx.clear();
    const centerX = CANVAS_WIDTH / 2;
    const barW = 540;
    const barH = 12;
    const barY = 92;

    const ratio = Math.max(0, Math.min(1, this.timer / this.maxTimer));

    this.timerGfx.rect(centerX - barW / 2, barY, barW, barH);
    this.timerGfx.fill({ color: 0x14161d });
    this.timerGfx.stroke({ color: 0x313644, width: 2 });

    if (this.state === "countdown" && ratio > 0) {
      const fillW = Math.floor(barW * ratio);
      this.timerGfx.rect(centerX - barW / 2, barY, fillW, barH);
      this.timerGfx.fill({ color: this.targetColorHex });
    }
  }

  cleanup() {
    this.container.removeChildren();
  }
}
