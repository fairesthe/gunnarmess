// --------------------
// player management system matching python core.py (lines 300-385)
// --------------------

import { CHAR_MANIFEST } from "./assets.js";
import { toasts } from "./toasts.js";
import { sound } from "./sound.js";

class PlayerRegistry {
  constructor() {
    this.players = [];
    this.onPlayersChanged = null;
  }

  getPlayers() {
    return this.players;
  }

  clear() {
    this.players = [];
    if (this.onPlayersChanged) this.onPlayersChanged();
  }

  reorderPlayers() {
    // keep humans in front so humans always own P1 over bots
    const humans = this.players.filter(p => p.type !== "bot");
    const bots = this.players.filter(p => p.type === "bot");
    this.players = [...humans, ...bots];
    this.resolveDefaultNames();
  }

  resolveDefaultNames() {
    let humanNum = 1;
    let botNum = 1;
    for (const p of this.players) {
      if (p.type === "bot") {
        if (!p.customName) p.name = `CPU${botNum}`;
        botNum++;
      } else {
        if (!p.customName) p.name = `P${humanNum}`;
        humanNum++;
      }
    }
  }

  addPlayer(devType, devId) {
    if (this.players.length >= 8) return false;

    // prevent duplicate device
    const exists = this.players.some(p => p.type === devType && p.id === devId);
    if (exists) return false;

    const humanCount = this.players.filter(p => p.type !== "bot").length;
    const initialCharIdx = 0;

    this.players.push({
      type: devType, // "keyboard" | "controller" | "bot" | "remote"
      id: devId,
      charIdx: initialCharIdx,
      tag: `P${this.players.length + 1}`,
      name: "",
      customName: false
    });

    this.reorderPlayers();

    // show toast matching python core.py: show_toast(f"P{len(players)} joined ({devType})", icon)
    const iconAlias = devType === "controller" ? "icon_controller" : "icon_keyboard";
    const playerNum = this.players.findIndex(p => p.type === devType && p.id === devId) + 1;
    toasts.showToast(`P${playerNum} joined (${devType})`, iconAlias);

    if (this.onPlayersChanged) this.onPlayersChanged();
    return true;
  }

  addBot() {
    if (this.players.length >= 8) return false;
    const botNum = this.players.filter(p => p.type === "bot").length + 1;
    this.players.push({
      type: "bot",
      id: `bot_${botNum}`,
      charIdx: 0, // random
      tag: `BOT ${botNum}`,
      name: "",
      customName: false
    });

    this.reorderPlayers();
    toasts.showToast(`P${this.players.length} joined (bot)`, "icon_cpu");

    if (this.onPlayersChanged) this.onPlayersChanged();
    return true;
  }

  removePlayerAt(index) {
    if (index >= 0 && index < this.players.length) {
      this.players.splice(index, 1);
      this.reorderPlayers();
      if (this.onPlayersChanged) this.onPlayersChanged();
    }
  }

  cycleCharacterByDevice(devType, devId, delta) {
    const p = this.players.find(pl => pl.type === devType && pl.id === devId);
    if (p) {
      p.charIdx = ((p.charIdx + delta) % CHAR_MANIFEST.length + CHAR_MANIFEST.length) % CHAR_MANIFEST.length;
      if (this.onPlayersChanged) this.onPlayersChanged();
    }
  }

  cycleCharacterByIndex(index, delta) {
    if (index >= 0 && index < this.players.length) {
      const p = this.players[index];
      p.charIdx = ((p.charIdx + delta) % CHAR_MANIFEST.length + CHAR_MANIFEST.length) % CHAR_MANIFEST.length;
      if (this.onPlayersChanged) this.onPlayersChanged();
    }
  }

  isPlayerOne(devType, devId) {
    return this.players.length > 0 && this.players[0].type === devType && this.players[0].id === devId;
  }
}

export const playerRegistry = new PlayerRegistry();
