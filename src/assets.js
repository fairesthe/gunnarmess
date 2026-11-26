// --------------------
// art assets and character roster loader
// --------------------

import * as PIXI from "pixi.js";

export const CHAR_MANIFEST = [
  { id: "random", name: "random", file: "./resources/characters/random.png", color: 0xdcdcdc },
  { id: "apple", name: "apple", file: "./resources/characters/apple.png", color: 0xeb4141 },
  { id: "banana", name: "banana", file: "./resources/characters/banana.png", color: 0xf5cf31 },
  { id: "strawberry", name: "strawberry", file: "./resources/characters/strawberry.png", color: 0xe63946 },
  { id: "ice_cream", name: "ice cream", file: "./resources/characters/ice_cream.png", color: 0xf3a4b2 },
  { id: "popcorn", name: "popcorn", file: "./resources/characters/popcorn.png", color: 0xf0e68c }
];

class AssetManager {
  constructor() {
    this.textures = {};
    this.loaded = false;
  }

  async loadAll() {
    if (this.loaded) return;

    // ensure font is ready before any text rendering
    if (document.fonts) {
      await document.fonts.ready;
    }

    const assetList = [
      { alias: "pre_splash", src: "./resources/pre-splash.png" },
      { alias: "splash", src: "./resources/splash.png" },
      { alias: "title", src: "./resources/title.png" },
      { alias: "control_chart", src: "./resources/control_chart.png" },
      { alias: "spinner", src: "./resources/spinner.png" },
      { alias: "icon_keyboard", src: "./resources/icons/keyboard.png" },
      { alias: "icon_controller", src: "./resources/icons/controller.png" },
      { alias: "icon_cpu", src: "./resources/icons/cpu.png" },
      { alias: "death", src: "./resources/death.png" }
    ];

    CHAR_MANIFEST.forEach(c => {
      assetList.push({ alias: `char_${c.id}`, src: c.file });
    });

    for (const a of assetList) {
      try {
        const tex = await PIXI.Assets.load(a.src);
        // ensure crisp nearest-neighbor sampling on pixel art
        tex.source.scaleMode = "nearest";
        this.textures[a.alias] = tex;
      } catch (e) {
        console.warn(`failed to load asset ${a.alias}:`, e);
      }
    }

    this.loaded = true;
  }

  getTexture(alias) {
    return this.textures[alias] || null;
  }

  getCharacter(idx) {
    const safeIdx = ((idx % CHAR_MANIFEST.length) + CHAR_MANIFEST.length) % CHAR_MANIFEST.length;
    const charDef = CHAR_MANIFEST[safeIdx];
    return {
      ...charDef,
      texture: this.getTexture(`char_${charDef.id}`)
    };
  }
}

export const assets = new AssetManager();
