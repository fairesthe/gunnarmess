// --------------------
// leaderboard scene (1:1 with python game/leaderboard.py)
// --------------------

import * as PIXI from "pixi.js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, COLORS, FONT_SIZES, PLAYER_COLORS } from "../constants.js";
import { assets, CHAR_MANIFEST } from "../assets.js";
import { sound } from "../sound.js";
import { input } from "../input.js";

const RANK_COLORS = [
  0xffd700, // #1 gold
  0xc0c0c0, // #2 silver
  0xcd7f32, // #3 bronze
  0x555555  // #4 grey
];

export class LeaderboardScene {
  constructor(app, players, scores, currentRound, totalRounds, winnerSlot, onNext) {
    this.app = app;
    this.players = players;
    this.scores = scores;
    this.currentRound = currentRound;
    this.totalRounds = totalRounds;
    this.winnerSlot = winnerSlot;
    this.onNext = onNext;

    this.container = new PIXI.Container();
    this.timer = 0.0;
    this.autoAdvanceTime = 3.5;
    this.cards = [];

    this.init();
  }

  init() {
    const centerX = CANVAS_WIDTH / 2;

    // title
    const title = new PIXI.Text({
      text: "LEADERBOARD",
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

    // round progress
    const roundText = new PIXI.Text({
      text: `ROUND ${this.currentRound} / ${this.totalRounds}`,
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.btn,
        fill: 0xffeb32,
        align: "center",
        padding: 6
      }
    });
    roundText.roundPixels = true;
    roundText.anchor.set(0.5);
    roundText.position.set(centerX, 136);
    this.container.addChild(roundText);

    // sort standings by score descending
    const standings = this.players.map((p, idx) => ({
      slotIdx: idx,
      player: p,
      score: this.scores[idx] || 0
    }));
    standings.sort((a, b) => b.score - a.score);

    const cardW = 880;
    const cardH = 92;
    const cardGap = 16;
    const startY = 186;

    standings.forEach((entry, rank) => {
      const slot = entry.slotIdx;
      const isWinner = (this.winnerSlot !== null && this.winnerSlot === slot);
      const cy = startY + rank * (cardH + cardGap);

      const card = new PIXI.Container();
      card.position.set(centerX, cy + cardH / 2);

      const bg = new PIXI.Graphics();
      const borderCol = isWinner ? PLAYER_COLORS[slot % PLAYER_COLORS.length] : COLORS.cardBorder;
      const borderW = isWinner ? 5 : 3;
      bg.rect(-cardW / 2, -cardH / 2, cardW, cardH);
      bg.fill({ color: isWinner ? 0x141414 : COLORS.cardBg });
      bg.stroke({ color: borderCol, width: borderW });

      // left rank ribbon
      const rankCol = RANK_COLORS[Math.min(rank, RANK_COLORS.length - 1)];
      const ribbonW = isWinner ? 94 : 88;
      bg.rect(-cardW / 2, -cardH / 2, ribbonW, cardH);
      bg.fill({ color: rankCol });
      card.addChild(bg);

      const rankText = new PIXI.Text({
        text: `#${rank + 1}`,
        style: {
          fontFamily: "dogicapixel",
          fontSize: FONT_SIZES.btn,
          fill: COLORS.bgDark,
          padding: 4
        }
      });
      rankText.roundPixels = true;
      rankText.anchor.set(0.5);
      rankText.position.set(-cardW / 2 + ribbonW / 2, 0);
      card.addChild(rankText);

      // character portrait
      const charInfo = assets.getCharacter(entry.player.charIdx || 0);
      if (charInfo && charInfo.texture) {
        const sprite = new PIXI.Sprite(charInfo.texture);
        sprite.anchor.set(0.5);
        sprite.width = isWinner ? 76 : 70;
        sprite.height = isWinner ? 76 : 70;
        sprite.position.set(-cardW / 2 + 154, 0);
        card.addChild(sprite);
      }

      // player tag
      const tagStr = entry.player.type === "bot" ? `BOT ${slot + 1}` : `PLAYER ${slot + 1}`;
      const tagText = new PIXI.Text({
        text: tagStr,
        style: {
          fontFamily: "dogicapixel",
          fontSize: FONT_SIZES.medium,
          fill: COLORS.textMain,
          padding: 4
        }
      });
      tagText.roundPixels = true;
      tagText.anchor.set(0, 0.5);
      tagText.position.set(-cardW / 2 + 220, 0);
      card.addChild(tagText);

      // score
      const scoreText = new PIXI.Text({
        text: `${entry.score} PTS`,
        style: {
          fontFamily: "dogicapixel",
          fontSize: FONT_SIZES.btn,
          fill: isWinner ? 0xffeb32 : COLORS.textMain,
          padding: 4
        }
      });
      scoreText.roundPixels = true;
      scoreText.anchor.set(1, 0.5);
      scoreText.position.set(cardW / 2 - 36, 0);
      card.addChild(scoreText);

      this.container.addChild(card);
      if (isWinner) {
        this.winnerCard = card;
      }
    });

    // continue hint
    const hint = new PIXI.Text({
      text: "press any key or click to continue",
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.tiny,
        fill: COLORS.textMuted,
        padding: 4
      }
    });
    hint.roundPixels = true;
    hint.anchor.set(0.5);
    hint.position.set(centerX, CANVAS_HEIGHT - 60);
    this.container.addChild(hint);

    this.container.eventMode = "static";
    this.container.cursor = "pointer";
    this.container.on("pointerdown", () => this.advance());
  }

  advance() {
    if (this._done) return;
    this._done = true;
    sound.play("ui_select");
    if (this.onNext) this.onNext();
  }

  update(dt) {
    this.timer += dt;
    if (this.winnerCard) {
      const pulse = 1.0 + 0.025 * Math.sin(this.timer * 7.5);
      this.winnerCard.scale.set(pulse);
    }

    if (this.timer >= this.autoAdvanceTime || input.nav.select) {
      this.advance();
    }
  }
}
