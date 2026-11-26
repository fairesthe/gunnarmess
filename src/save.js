// --------------------
// persistent save file manager using browser localStorage
// --------------------

const SAVE_KEY = "gunnarmess_save_data";

const DEFAULT_SAVE = {
  sfx_volume: 100,
  music_volume: 70,
  fullscreen: false,
  show_fps: false,
  selected_minigames: [],
  selected_messes: []
};

class SaveManager {
  constructor() {
    this.data = this.load();
  }

  load() {
    try {
      const raw = localStorage.getItem(SAVE_KEY);
      if (raw) {
        return { ...DEFAULT_SAVE, ...JSON.parse(raw) };
      }
    } catch (e) {
      console.warn("failed to read localStorage save:", e);
    }
    return { ...DEFAULT_SAVE };
  }

  save() {
    try {
      localStorage.setItem(SAVE_KEY, JSON.stringify(this.data));
    } catch (e) {
      console.warn("failed to write localStorage save:", e);
    }
  }

  get(key, defaultValue = null) {
    return this.data[key] !== undefined ? this.data[key] : defaultValue;
  }

  set(key, value) {
    this.data[key] = value;
    this.save();
  }

  deleteSave() {
    this.data = { ...DEFAULT_SAVE };
    try {
      localStorage.removeItem(SAVE_KEY);
    } catch (e) {
      console.warn("failed to delete localStorage save:", e);
    }
  }
}

export const save = new SaveManager();
