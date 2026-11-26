// --------------------
// sound manager using howler with title and shuffled game music
// --------------------

import { Howl } from "howler";
import { save } from "./save.js";
import { toasts } from "./toasts.js";

const TITLE_TRACK = {
  title: "Dichroic - DM Dokuro",
  src: "./resources/music/title/Dichroic - DM Dokuro.mp3",
  icon: "./resources/music/title/Dichroic - DM Dokuro.png"
};

const GAME_TRACKS = [
  "Black & Blue - DM Dokuro",
  "Black & Green - DM Dokuro",
  "Black & Purple - DM Dokuro",
  "Green - DM Dokuro",
  "Lavender - DM Dokuro",
  "White & Aqua - DM Dokuro"
].map(name => ({
  title: name,
  src: `./resources/music/game music/${name}.mp3`,
  icon: `./resources/music/game music/${name}.png`
}));

class SoundManager {
  constructor() {
    this.sfx = {};
    this.currentMusic = null;
    this.musicMode = null; // "menu" | "game"
    this.shuffledQueue = [];
    this.queueIdx = 0;

    this.sfxVolume = save.get("sfx_volume", 100) / 100.0;
    this.musicVolume = save.get("music_volume", 70) / 100.0;

    this.soundDefs = {
      ui_click: "./resources/sounds/ui-click.wav",
      ui_select: "./resources/sounds/ui_select.wav",
      ready: "./resources/sounds/ready.wav",
      smack: "./resources/sounds/smack.wav",
      whoosh: "./resources/sounds/whoosh.wav",
      explosion: "./resources/sounds/explosion.wav",
      clang: "./resources/sounds/clang.mp3"
    };

    for (const [name, path] of Object.entries(this.soundDefs)) {
      this.sfx[name] = new Howl({ src: [path], volume: this.sfxVolume });
    }
  }

  setSfxVolume(vol) {
    this.sfxVolume = Math.max(0, Math.min(1.0, vol));
    for (const howl of Object.values(this.sfx)) {
      howl.volume(this.sfxVolume);
    }
  }

  setMusicVolume(vol) {
    this.musicVolume = Math.max(0, Math.min(1.0, vol));
    if (this.currentMusic) {
      this.currentMusic.volume(this.musicVolume);
    }
  }

  play(name) {
    if (this.sfx[name]) {
      this.sfx[name].volume(this.sfxVolume);
      this.sfx[name].play();
    }
  }

  shuffleGameTracks() {
    this.shuffledQueue = [...GAME_TRACKS];
    for (let i = this.shuffledQueue.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [this.shuffledQueue[i], this.shuffledQueue[j]] = [this.shuffledQueue[j], this.shuffledQueue[i]];
    }
    this.queueIdx = 0;
  }

  setMusicMode(mode, showToast = true) {
    if (this.musicMode === mode && this.currentMusic && this.currentMusic.playing()) {
      return;
    }
    this.musicMode = mode;

    if (mode === "menu") {
      this.playTrack(TITLE_TRACK, true, showToast);
    } else if (mode === "game") {
      if (this.shuffledQueue.length === 0) this.shuffleGameTracks();
      this.playNextGameTrack(showToast);
    }
  }

  playNextGameTrack(showToast = true) {
    if (this.shuffledQueue.length === 0) this.shuffleGameTracks();
    const track = this.shuffledQueue[this.queueIdx % this.shuffledQueue.length];
    this.queueIdx = (this.queueIdx + 1) % this.shuffledQueue.length;
    if (this.queueIdx === 0) this.shuffleGameTracks();

    this.playTrack(track, false, showToast, () => {
      if (this.musicMode === "game") {
        this.playNextGameTrack(true);
      }
    });
  }

  playTrack(track, loop, showToast = true, onEnd = null) {
    if (this.currentMusic) {
      this.currentMusic.stop();
      this.currentMusic.unload();
    }
    this.currentMusic = new Howl({
      src: [track.src],
      html5: true,
      loop,
      volume: this.musicVolume,
      onend: onEnd || undefined
    });
    this.currentMusic.play();
  }

  stopMusic() {
    this.musicMode = null;
    if (this.currentMusic) {
      this.currentMusic.stop();
      this.currentMusic.unload();
      this.currentMusic = null;
    }
  }
}

export const sound = new SoundManager();
