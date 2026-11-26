// --------------------
// core constants and colors exactly matching python core.py
// --------------------

export const CANVAS_WIDTH = 1920;
export const CANVAS_HEIGHT = 1080;

// arena play area boundaries
export const SCREEN_BOUNDS = {
  left: 60,
  right: CANVAS_WIDTH - 60,
  top: 60,
  bottom: CANVAS_HEIGHT - 60
};

// exact oled black palette from core.py
export const COLORS = {
  bgDark: 0x000000,      // (0, 0, 0)
  cardBg: 0x0c0c0c,      // (12, 12, 12)
  cardBorder: 0x202020,  // (32, 32, 32)
  btnNormal: 0x121212,   // (18, 18, 18)
  btnHover: 0x242424,    // (36, 36, 36)
  btnActive: 0xffffff,   // (255, 255, 255)
  textMain: 0xffffff,    // (255, 255, 255)
  textMuted: 0x888888,   // (136, 136, 136)
  dangerRed: 0xeb4141,   // (235, 65, 65)
  readyGreen: 0x41d75f   // (65, 215, 95)
};

// exact font sizes from core.py
export const FONT_SIZES = {
  title: 56,
  large: 40,
  btn: 32,
  medium: 28,
  small: 22,
  tiny: 14
};

// exact player colors from game/players.py lines 11-16
export const PLAYER_COLORS = [
  0x4ba0ff, // (75, 160, 255)
  0xff5f5f, // (255, 95, 95)
  0x50e178, // (80, 225, 120)
  0xffcd4b  // (255, 205, 75)
];
