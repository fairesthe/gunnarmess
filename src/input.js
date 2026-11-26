// --------------------
// unified input manager: keyboard + gamepad + navigation state matching python main.py
// --------------------

class InputManager {
  constructor() {
    this.keys = new Set();
    this.justPressedKeys = new Set();
    this.mouseCanvasPos = { x: 0, y: 0 };
    this.isMouseDown = false;
    this.mouseClicked = false;
    this.inputMode = "mouse"; // "mouse" | "keyboard" | "controller"
    this.canvasElement = null;

    // navigation state polled each frame
    this.nav = {
      up: false,
      down: false,
      left: false,
      right: false,
      select: false,
      back: false,
      inputMode: "mouse"
    };

    this.onAnyKey = null;

    window.addEventListener("keydown", (e) => {
      if (!this.keys.has(e.code)) {
        this.justPressedKeys.add(e.code);
      }
      this.keys.add(e.code);

      // switch input mode to keyboard/controller navigation
      if (["ArrowUp", "KeyW", "ArrowDown", "KeyS", "ArrowLeft", "KeyA", "ArrowRight", "KeyD", "Enter", "Space"].includes(e.code)) {
        this.inputMode = "controller";
      }

      if (this.onAnyKey) {
        this.onAnyKey(e.code);
      }
    });

    window.addEventListener("keyup", (e) => {
      this.keys.delete(e.code);
    });

    window.addEventListener("pointermove", (e) => {
      if (this.canvasElement) {
        const rect = this.canvasElement.getBoundingClientRect();
        if (rect.width > 0 && rect.height > 0) {
          const scaleX = 1920 / rect.width;
          const scaleY = 1080 / rect.height;
          this.mouseCanvasPos.x = (e.clientX - rect.left) * scaleX;
          this.mouseCanvasPos.y = (e.clientY - rect.top) * scaleY;
        }
      }
      // mouse movement switches back to mouse mode if moved significantly
      this.inputMode = "mouse";
    });

    window.addEventListener("pointerdown", (e) => {
      this.isMouseDown = true;
      this.mouseClicked = true;
      this.inputMode = "mouse";
    });

    window.addEventListener("pointerup", () => {
      this.isMouseDown = false;
    });
  }

  setCanvas(canvas) {
    this.canvasElement = canvas;
  }

  // convert browser window client coordinates directly to 1920x1080 canvas coordinates
  clientToCanvas(clientX, clientY) {
    if (!this.canvasElement) return { x: clientX, y: clientY };
    const rect = this.canvasElement.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return { x: 0, y: 0 };
    const scaleX = 1920 / rect.width;
    const scaleY = 1080 / rect.height;
    return {
      x: (clientX - rect.left) * scaleX,
      y: (clientY - rect.top) * scaleY
    };
  }

  // tick navigation each frame
  tick() {
    this.nav.up = this.justPressedKeys.has("KeyW") || this.justPressedKeys.has("ArrowUp");
    this.nav.down = this.justPressedKeys.has("KeyS") || this.justPressedKeys.has("ArrowDown");
    this.nav.left = this.justPressedKeys.has("KeyA") || this.justPressedKeys.has("ArrowLeft");
    this.nav.right = this.justPressedKeys.has("KeyD") || this.justPressedKeys.has("ArrowRight");
    this.nav.select = this.justPressedKeys.has("Enter") || this.justPressedKeys.has("Space");
    this.nav.back = this.justPressedKeys.has("Escape") || this.justPressedKeys.has("Backspace");

    // poll gamepads
    const gamepads = navigator.getGamepads ? navigator.getGamepads() : [];
    for (let i = 0; i < gamepads.length; i++) {
      const gp = gamepads[i];
      if (gp && gp.connected) {
        if (gp.buttons[12]?.pressed) { this.nav.up = true; this.inputMode = "controller"; }
        if (gp.buttons[13]?.pressed) { this.nav.down = true; this.inputMode = "controller"; }
        if (gp.buttons[14]?.pressed) { this.nav.left = true; this.inputMode = "controller"; }
        if (gp.buttons[15]?.pressed) { this.nav.right = true; this.inputMode = "controller"; }
        if (gp.buttons[0]?.pressed) { this.nav.select = true; this.inputMode = "controller"; }
        if (gp.buttons[1]?.pressed) { this.nav.back = true; this.inputMode = "controller"; }
      }
    }

    this.nav.inputMode = this.inputMode;
    this.justPressedKeys.clear();
    this.mouseClicked = false;
  }

  isKeyDown(code) {
    return this.keys.has(code);
  }

  isKeyJustPressed(code) {
    return this.justPressedKeys.has(code);
  }

  getPlayerInput(slotIdx) {
    let dx = 0;
    let dy = 0;
    let dash = false;

    if (slotIdx === 0) {
      if (this.isKeyDown("KeyW") || this.isKeyDown("ArrowUp")) dy -= 1;
      if (this.isKeyDown("KeyS") || this.isKeyDown("ArrowDown")) dy += 1;
      if (this.isKeyDown("KeyA") || this.isKeyDown("ArrowLeft")) dx -= 1;
      if (this.isKeyDown("KeyD") || this.isKeyDown("ArrowRight")) dx += 1;
      if (this.isKeyDown("Space") || this.isKeyDown("Enter")) dash = true;
    } else if (slotIdx === 1) {
      if (this.isKeyDown("KeyI")) dy -= 1;
      if (this.isKeyDown("KeyK")) dy += 1;
      if (this.isKeyDown("KeyJ")) dx -= 1;
      if (this.isKeyDown("KeyL")) dx += 1;
      if (this.isKeyDown("Slash") || this.isKeyDown("Period")) dash = true;
    }

    const gamepads = navigator.getGamepads ? navigator.getGamepads() : [];
    const gp = gamepads[slotIdx];
    if (gp && gp.connected) {
      const deadzone = 0.22;
      const ax = gp.axes[0] || 0;
      const ay = gp.axes[1] || 0;
      if (Math.abs(ax) > deadzone) dx = ax;
      if (Math.abs(ay) > deadzone) dy = ay;

      if (gp.buttons[12]?.pressed) dy = -1;
      if (gp.buttons[13]?.pressed) dy = 1;
      if (gp.buttons[14]?.pressed) dx = -1;
      if (gp.buttons[15]?.pressed) dx = 1;

      if (gp.buttons[0]?.pressed || gp.buttons[7]?.pressed || gp.buttons[5]?.pressed) {
        dash = true;
      }
    }

    const len = Math.hypot(dx, dy);
    if (len > 1.0) {
      dx /= len;
      dy /= len;
    }

    return { dx, dy, dash };
  }
}

export const input = new InputManager();
