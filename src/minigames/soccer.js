// --------------------
// soccer minigame (1:1 with python minigames/soccer.py - first to 3 goals!)
// --------------------

import * as PIXI from "pixi.js";
import Matter from "matter-js";
import { CANVAS_WIDTH, CANVAS_HEIGHT, SCREEN_BOUNDS, FONT_SIZES } from "../constants.js";
import { setupMinigameBackground, loadPixelTexture } from "./common.js";
import { sound } from "../sound.js";

const { Bodies, Body, World } = Matter;

export class SoccerMinigame {
  constructor(app, world, players) {
    this.app = app;
    this.world = world;
    this.players = players;
    this.name = "soccer";
    this.description = "kick the soccer ball into the goal!";

    this.targetScore = 3;
    this.scores = {};
    this.players.forEach(p => { this.scores[p.slotIdx] = 0; });
    this.lastKicker = 0;

    this.ball = Bodies.circle(CANVAS_WIDTH / 2, CANVAS_HEIGHT / 2, 42, {
      restitution: 0.92,
      frictionAir: 0.015,
      density: 0.0018
    });
    World.add(world, this.ball);

    this.container = new PIXI.Container();
    setupMinigameBackground(this.container, "soccer");

    this.ballSprite = new PIXI.Sprite();
    this.ballSprite.anchor.set(0.5);
    this.ballSprite.width = 84;
    this.ballSprite.height = 84;

    this.leftGoal = new PIXI.Sprite();
    this.rightGoal = new PIXI.Sprite();
    this.leftGoal.anchor.set(0, 0.5);
    this.rightGoal.anchor.set(1, 0.5);
    this.leftGoal.position.set(SCREEN_BOUNDS.left, CANVAS_HEIGHT / 2);
    this.rightGoal.position.set(SCREEN_BOUNDS.right, CANVAS_HEIGHT / 2);
    this.rightGoal.scale.x = -1;

    this.hudText = new PIXI.Text({
      text: "FIRST TO 3 GOALS",
      style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.small, fill: 0xffffff, padding: 4 }
    });
    this.hudText.roundPixels = true;
    this.hudText.anchor.set(0.5);
    this.hudText.position.set(CANVAS_WIDTH / 2, 30);

    this.container.addChild(this.leftGoal, this.rightGoal, this.ballSprite, this.hudText);

    loadPixelTexture("./resources/minigames/soccer/ball.png").then(t => { if (t) this.ballSprite.texture = t; });
    loadPixelTexture("./resources/minigames/soccer/goal.png").then(t => {
      if (t) {
        this.leftGoal.texture = t;
        this.rightGoal.texture = t;
        this.leftGoal.width = t.width * 4.5;
        this.leftGoal.height = t.height * 4.5;
        this.rightGoal.width = t.width * 4.5;
        this.rightGoal.height = t.height * 4.5;
      }
    });
  }

  getAiTarget() {
    return { x: this.ball.position.x, y: this.ball.position.y };
  }

  update(dt) {
    // track last player to touch ball
    this.players.forEach(p => {
      if (p.alive && Math.hypot(p.position.x - this.ball.position.x, p.position.y - this.ball.position.y) < p.radius + 46) {
        this.lastKicker = p.slotIdx;
      }
    });

    this.ballSprite.position.set(this.ball.position.x, this.ball.position.y);
    this.ballSprite.rotation += Math.hypot(this.ball.velocity.x, this.ball.velocity.y) * 0.02;

    const goalTop = CANVAS_HEIGHT / 2 - 130;
    const goalBottom = CANVAS_HEIGHT / 2 + 130;
    if (this.ball.position.y > goalTop && this.ball.position.y < goalBottom) {
      if (this.ball.position.x < SCREEN_BOUNDS.left + 48 || this.ball.position.x > SCREEN_BOUNDS.right - 48) {
        const scorer = this.lastKicker;
        this.scores[scorer] = (this.scores[scorer] || 0) + 1;
        sound.play("ready");
        Body.setPosition(this.ball, { x: CANVAS_WIDTH / 2, y: CANVAS_HEIGHT / 2 });
        Body.setVelocity(this.ball, { x: 0, y: 0 });
        this.hudText.text = `P${scorer + 1} SCORED! (${this.scores[scorer]}/${this.targetScore})`;
        if (this.scores[scorer] >= this.targetScore) {
          return scorer;
        }
      }
    }
    return null;
  }
}
