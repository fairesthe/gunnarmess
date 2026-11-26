// --------------------
// modular minigame registry (all 13 minigames)
// --------------------

import { ColorPartyMinigame } from "./color_party.js";
import { ArenaMinigame } from "./arena.js";
import { PaintItAllMinigame } from "./paint_it_all.js";
import { PotatoMinigame } from "./potato.js";
import { SoccerMinigame } from "./soccer.js";
import { KingOfTheCrownMinigame } from "./king_of_the_crown.js";
import { SlicedMinigame } from "./sliced.js";
import { BombBlowerMinigame } from "./bomb_blower.js";
import { CaptureMinigame } from "./capture.js";
import { GiantFoodMessMinigame } from "./giant_food_mess.js";
import { ShotDogMinigame } from "./shot_dog.js";
import { KetchupLaserMinigame } from "./ketchup_laser.js";
import { ZachAttackMinigame } from "./zach_attack.js";
import { ClubSwingMinigame } from "./club_swing.js";

export const MINIGAMES = [
  { id: "color_party", name: "color party", create: (app, w, p) => new ColorPartyMinigame(app, w, p) },
  { id: "arena", name: "edge push", create: (app, w, p) => new ArenaMinigame(app, w, p) },
  { id: "paint_it_all", name: "paint it all", create: (app, w, p) => new PaintItAllMinigame(app, w, p) },
  { id: "potato", name: "hot potato", create: (app, w, p) => new PotatoMinigame(app, w, p) },
  { id: "soccer", name: "soccer", create: (app, w, p) => new SoccerMinigame(app, w, p) },
  { id: "king_of_the_crown", name: "king of the crown", create: (app, w, p) => new KingOfTheCrownMinigame(app, w, p) },
  { id: "sliced", name: "sliced", create: (app, w, p) => new SlicedMinigame(app, w, p) },
  { id: "bomb_blower", name: "bomb blower", create: (app, w, p) => new BombBlowerMinigame(app, w, p) },
  { id: "capture", name: "capture", create: (app, w, p) => new CaptureMinigame(app, w, p) },
  { id: "giant_food_mess", name: "giant food mess", create: (app, w, p) => new GiantFoodMessMinigame(app, w, p) },
  { id: "shot_dog", name: "shot dog", create: (app, w, p) => new ShotDogMinigame(app, w, p) },
  { id: "ketchup_laser", name: "the big ketchup laser", create: (app, w, p) => new KetchupLaserMinigame(app, w, p) },
  { id: "zach_attack", name: "zach attack", create: (app, w, p) => new ZachAttackMinigame(app, w, p) },
  { id: "club_swing", name: "club swing", create: (app, w, p) => new ClubSwingMinigame(app, w, p) }
];

export function getRandomMinigame(disabledNames = []) {
  const pool = MINIGAMES.filter(m => !disabledNames.includes(m.name));
  const list = pool.length > 0 ? pool : MINIGAMES;
  return list[Math.floor(Math.random() * list.length)];
}
