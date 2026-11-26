// --------------------
// player setup scene (1:1 with python menus.py lines 428-560)
// --------------------

import * as PIXI from "pixi.js";
import QRCode from "qrcode";
import { CANVAS_WIDTH, CANVAS_HEIGHT, COLORS, FONT_SIZES } from "../constants.js";
import { assets, CHAR_MANIFEST } from "../assets.js";
import { sound } from "../sound.js";
import { input } from "../input.js";
import { playerRegistry } from "../players.js";

export class SetupScene {
  constructor(app, network, onStartGame, onBack, onSelect = null) {
    this.app = app;
    this.network = network;
    this.onStartGame = onStartGame;
    this.onBack = onBack;
    this.onSelect = onSelect;
    this.container = new PIXI.Container();
    this.swayTimer = 0.0;
    this.rounds = 5;

    this.selectedNavIdx = -1; // controller navigation index
    this.slotsContainer = new PIXI.Container();
    this.buttonsContainer = new PIXI.Container();
    this.qrContainer = new PIXI.Container();
    this.popupContainer = new PIXI.Container();
    this.portraits = [];
    this.cardTargets = []; // { container, targetX, targetY } for smooth outward animation

    this.popupActive = false;
    this.popupAnimTimer = 0;
    this.joinCode = "";
    this.joinError = "";

    this.hintContainer = new PIXI.Container();
    this.container.addChild(this.hintContainer);
    this.container.addChild(this.slotsContainer);
    this.container.addChild(this.buttonsContainer);
    this.container.addChild(this.qrContainer);
    this.container.addChild(this.popupContainer);

    this.onPopupKeyDown = (e) => {
      if (!this.popupActive) return;
      if (e.key === "Escape") {
        this.closeJoinPopup();
      } else if (e.key === "Backspace") {
        this.joinCode = this.joinCode.slice(0, -1);
        this.joinError = "";
        this.renderJoinPopup();
      } else if (e.key === "Enter") {
        this.submitJoinCode();
      } else if (/^[a-zA-Z0-9]$/.test(e.key) && this.joinCode.length < 6) {
        this.joinCode += e.key.toUpperCase();
        this.joinError = "";
        this.renderJoinPopup();
      }
    };
    window.addEventListener("keydown", this.onPopupKeyDown);

    playerRegistry.onPlayersChanged = () => {
      this.renderSlots();
      this.renderButtons();
      if (this.network.isHost) {
        this.network.broadcast({ type: "lobby_sync", players: playerRegistry.getPlayers() });
      }
    };

    this.init();
  }

  init() {
    const centerX = CANVAS_WIDTH / 2;

    const title = new PIXI.Text({
      text: "lobby",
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
    title.position.set(centerX, 140);
    this.container.addChild(title);

    this.renderSlots();
    this.renderButtons();
    this.setupOnlineRoom();
  }

  renderJoinLobbyButton() {
    if (!this.network.isHost) return;
    const btn = new PIXI.Container();
    // positioned to the right of the back button, behind popupContainer
    btn.position.set(CANVAS_WIDTH / 2 + 315, CANVAS_HEIGHT - 60);

    const bg = new PIXI.Graphics();
    const drawBg = (col, borderCol, borderW) => {
      bg.clear();
      bg.rect(-145, -30, 290, 60);
      bg.fill({ color: col });
      bg.stroke({ color: borderCol, width: borderW });
    };
    drawBg(COLORS.btnNormal, COLORS.cardBorder, 3);
    btn.addChild(bg);

    const label = new PIXI.Text({
      text: "join online lobby...",
      style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.tiny, fill: COLORS.textMain, padding: 4 }
    });
    label.roundPixels = true;
    label.anchor.set(0.5);
    btn.addChild(label);

    btn.eventMode = "static";
    btn.cursor = "pointer";
    btn.on("pointerover", () => drawBg(COLORS.btnHover, COLORS.btnActive, 3));
    btn.on("pointerout", () => drawBg(COLORS.btnNormal, COLORS.cardBorder, 3));
    btn.on("pointerdown", () => {
      sound.play("ui_select");
      this.openJoinPopup();
    });

    this.buttonsContainer.addChild(btn);
  }

  openJoinPopup() {
    this.popupActive = true;
    this.popupAnimTimer = 0;
    this.joinCode = "";
    this.joinError = "";
    this.renderJoinPopup();
  }

  closeJoinPopup() {
    this.popupActive = false;
    this.popupContainer.removeChildren();
  }

  submitJoinCode() {
    const code = this.joinCode.trim().toUpperCase();
    if (code.length < 4) {
      this.joinError = "enter a valid 4-letter code";
      sound.play("ui_click");
      this.renderJoinPopup();
      return;
    }

    if (this.network.isHost && code === this.network.roomCode) {
      this.joinError = "cannot join your own room";
      sound.play("ui_click");
      this.renderJoinPopup();
      return;
    }

    this.joinError = "";
    this.network.joinRoom(
      code,
      "client",
      () => {
        sound.play("ready");
        // send local human players (excluding bots) to host
        const localHumans = playerRegistry.getPlayers()
          .filter(p => p.type !== "bot")
          .map(p => ({ charIdx: p.charIdx, tag: p.tag }));
        this.network.send({ type: "join_players", players: localHumans });
        this.closeJoinPopup();
        this.renderQrCode(code);
      },
      () => {
        this.joinError = "invalid code or room not found";
        sound.play("ui_click");
        this.renderJoinPopup();
      }
    );
  }

  renderJoinPopup() {
    this.popupContainer.removeChildren();
    if (!this.popupActive) return;

    // darkened backdrop
    const dim = new PIXI.Graphics();
    dim.rect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
    dim.fill({ color: 0x000000, alpha: 0.72 });
    dim.eventMode = "static";
    this.popupContainer.addChild(dim);

    // fly-down card
    this.popupCard = new PIXI.Container();
    const progress = Math.min(1.0, this.popupAnimTimer / 0.25);
    const ease = 1.0 - Math.pow(1.0 - progress, 3);
    const cardY = -200 + (CANVAS_HEIGHT / 2 + 200) * ease;
    this.popupCard.position.set(CANVAS_WIDTH / 2, Math.floor(cardY));

    const w = 540;
    const h = 320;
    const bg = new PIXI.Graphics();
    bg.rect(-w / 2, -h / 2, w, h);
    bg.fill({ color: COLORS.cardBg });
    bg.stroke({ color: COLORS.btnActive, width: 4 });
    this.popupCard.addChild(bg);

    const title = new PIXI.Text({
      text: "join online lobby",
      style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.btn, fill: COLORS.textMain, padding: 4 }
    });
    title.roundPixels = true;
    title.anchor.set(0.5);
    title.position.set(0, -108);
    this.popupCard.addChild(title);

    // code input box
    const inputBox = new PIXI.Graphics();
    inputBox.rect(-180, -52, 360, 64);
    inputBox.fill({ color: 0x060608 });
    inputBox.stroke({ color: COLORS.cardBorder, width: 3 });
    this.popupCard.addChild(inputBox);

    const codeTxt = new PIXI.Text({
      text: this.joinCode.length > 0 ? this.joinCode : "ENTER CODE",
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.btn,
        fill: this.joinCode.length > 0 ? COLORS.readyGreen : COLORS.textMuted,
        padding: 4
      }
    });
    codeTxt.roundPixels = true;
    codeTxt.anchor.set(0.5);
    codeTxt.position.set(0, -20);
    this.popupCard.addChild(codeTxt);

    // red error message
    if (this.joinError) {
      const errTxt = new PIXI.Text({
        text: this.joinError,
        style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.tiny, fill: COLORS.dangerRed, padding: 4 }
      });
      errTxt.roundPixels = true;
      errTxt.anchor.set(0.5);
      errTxt.position.set(0, 36);
      this.popupCard.addChild(errTxt);
    }

    // join & cancel buttons
    const makePopupBtn = (label, bx, onClick) => {
      const b = new PIXI.Container();
      b.position.set(bx, 96);
      const bbg = new PIXI.Graphics();
      const drawB = (c, bc, bw) => {
        bbg.clear();
        bbg.rect(-105, -28, 210, 56);
        bbg.fill({ color: c });
        bbg.stroke({ color: bc, width: bw });
      };
      drawB(COLORS.btnNormal, COLORS.cardBorder, 3);
      b.addChild(bbg);
      const lbl = new PIXI.Text({
        text: label,
        style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.small, fill: COLORS.textMain, padding: 4 }
      });
      lbl.roundPixels = true;
      lbl.anchor.set(0.5);
      b.addChild(lbl);
      b.eventMode = "static";
      b.cursor = "pointer";
      b.on("pointerover", () => drawB(COLORS.btnHover, COLORS.btnActive, 3));
      b.on("pointerout", () => drawB(COLORS.btnNormal, COLORS.cardBorder, 3));
      b.on("pointerdown", onClick);
      this.popupCard.addChild(b);
    };

    makePopupBtn("join", -120, () => this.submitJoinCode());
    makePopupBtn("cancel", 120, () => {
      sound.play("ui_select");
      this.closeJoinPopup();
    });

    this.popupContainer.addChild(this.popupCard);
  }

  showJoiningBox() {
    this.hideJoiningBox();
    const box = new PIXI.Container();
    box.position.set(CANVAS_WIDTH / 2, CANVAS_HEIGHT / 2 - 40);
    const bg = new PIXI.Graphics();
    bg.rect(-200, -44, 400, 88);
    bg.fill({ color: COLORS.cardBg });
    bg.stroke({ color: COLORS.cardBorder, width: 4 });
    box.addChild(bg);

    const txt = new PIXI.Text({
      text: "joining lobby...",
      style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.small, fill: COLORS.textMain, padding: 4 }
    });
    txt.roundPixels = true;
    txt.anchor.set(0.5);
    box.addChild(txt);

    this.container.addChild(box);
    this.joiningBox = box;
  }

  hideJoiningBox() {
    if (this.joiningBox) {
      this.joiningBox.destroy({ children: true });
      this.joiningBox = null;
    }
  }

  setRoomError(msg) {
    this.hideJoiningBox();
    if (this.roomErrorText) {
      this.roomErrorText.destroy();
      this.roomErrorText = null;
    }
    if (!msg) return;
    const t = new PIXI.Text({
      text: msg,
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.small,
        fill: COLORS.dangerRed,
        align: "center",
        padding: 4
      }
    });
    t.roundPixels = true;
    t.anchor.set(0.5);
    t.position.set(CANVAS_WIDTH / 2, 60);
    this.container.addChild(t);
    this.roomErrorText = t;
  }

  requestLeave() {
    if (this.popupActive) return;
    this.popupActive = true;
    this.leavePopupActive = true;
    this.popupAnimTimer = 0;

    this.popupContainer.removeChildren();

    const overlay = new PIXI.Graphics();
    overlay.rect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
    overlay.fill({ color: 0x000000, alpha: 0.65 });
    overlay.eventMode = "static";
    this.popupContainer.addChild(overlay);

    const card = new PIXI.Container();
    card.position.set(CANVAS_WIDTH / 2, -200);
    this.popupCard = card;

    const cardW = 560;
    const cardH = 260;
    const bg = new PIXI.Graphics();
    bg.rect(-cardW / 2, -cardH / 2, cardW, cardH);
    bg.fill({ color: COLORS.cardBg });
    bg.stroke({ color: COLORS.cardBorder, width: 4 });
    card.addChild(bg);

    const title = new PIXI.Text({
      text: "are you sure you want to\nleave this lobby?",
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.small,
        fill: COLORS.textMain,
        align: "center",
        lineHeight: 32,
        padding: 4
      }
    });
    title.roundPixels = true;
    title.anchor.set(0.5);
    title.position.set(0, -45);
    card.addChild(title);

    const makeBtn = (label, bx, col, borderCol, onClick) => {
      const b = new PIXI.Container();
      b.position.set(bx, 60);
      const bBg = new PIXI.Graphics();
      bBg.rect(-100, -26, 200, 52);
      bBg.fill({ color: col });
      bBg.stroke({ color: borderCol, width: 3 });
      b.addChild(bBg);

      const bTxt = new PIXI.Text({
        text: label,
        style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.small, fill: COLORS.textMain, padding: 4 }
      });
      bTxt.roundPixels = true;
      bTxt.anchor.set(0.5);
      b.addChild(bTxt);

      b.eventMode = "static";
      b.cursor = "pointer";
      b.on("pointerdown", () => {
        sound.play("ui_select");
        onClick();
      });
      card.addChild(b);
    };

    makeBtn("leave", -115, COLORS.dangerRed, 0xffffff, () => {
      this.closeLeavePopup();
      if (this.network.peer) {
        this.network.peer.destroy();
        this.network.peer = null;
      }
      this.network.roomCode = null;
      this.network.isHost = true;
      this.network.connections = [];
      playerRegistry.clear();
      if (window.location.search) {
        window.history.replaceState({}, "", window.location.pathname);
      }
      if (this.onBack) this.onBack();
    });
    makeBtn("cancel", 115, COLORS.btnNormal, COLORS.cardBorder, () => {
      this.closeLeavePopup();
    });

    this.popupContainer.addChild(card);
  }

  closeLeavePopup() {
    this.popupActive = false;
    this.leavePopupActive = false;
    this.popupCard = null;
    this.popupContainer.removeChildren();
  }

  async setupOnlineRoom() {
    if (!this.network.roomCode && !this.network.peer) {
      this.network.initHost((code) => {
        this.renderQrCode(code);
      });
    } else if (this.network.roomCode) {
      this.renderQrCode(this.network.roomCode);
    }
  }

  async renderQrCode(code) {
    this.qrContainer.removeChildren();
    const rightX = CANVAS_WIDTH - 180;
    const topY = 40;

    const joinUrl = `${window.location.origin}/?room=${code}`;
    const controllerUrl = `${window.location.origin}/?controller=${code}`;

    try {
      const qrDataUrl = await QRCode.toDataURL(controllerUrl, {
        width: 120,
        margin: 1,
        color: { dark: "#ffffffff", light: "#0c0c0cff" }
      });

      const qrTexture = await PIXI.Assets.load(qrDataUrl);
      qrTexture.source.scaleMode = "nearest";
      const qrSprite = new PIXI.Sprite(qrTexture);
      qrSprite.position.set(rightX - 60, topY + 36);
      this.qrContainer.addChild(qrSprite);
    } catch (e) {
      console.error("qr code generation failed:", e);
    }

    const badgeText = new PIXI.Text({
      text: `ROOM: ${code}`,
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.small,
        fill: COLORS.textMuted,
        padding: 4
      }
    });
    badgeText.roundPixels = true;
    badgeText.anchor.set(0.5, 0);
    badgeText.position.set(rightX, topY + 8);
    this.qrContainer.addChild(badgeText);

    const copyBtn = new PIXI.Container();
    copyBtn.position.set(rightX, topY + 186);

    const copyBg = new PIXI.Graphics();
    copyBg.rect(-80, -16, 160, 32);
    copyBg.fill({ color: COLORS.btnNormal });
    copyBg.stroke({ color: COLORS.cardBorder, width: 2 });
    copyBtn.addChild(copyBg);

    const copyLabel = new PIXI.Text({
      text: "copy link",
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.tiny,
        fill: COLORS.textMain,
        padding: 4
      }
    });
    copyLabel.roundPixels = true;
    copyLabel.anchor.set(0.5);
    copyBtn.addChild(copyLabel);

    copyBtn.eventMode = "static";
    copyBtn.cursor = "pointer";

    copyBtn.on("pointerdown", () => {
      sound.play("ui_click");
      navigator.clipboard.writeText(joinUrl);
      copyLabel.text = "copied!";
      setTimeout(() => { copyLabel.text = "copy link"; }, 2000);
    });

    this.qrContainer.addChild(copyBtn);

    const scanHint = new PIXI.Text({
      text: "you can use your phone as a controller!",
      style: {
        fontFamily: "dogicapixel",
        fontSize: 10,
        fill: COLORS.textMuted,
        padding: 2
      }
    });
    scanHint.roundPixels = true;
    scanHint.anchor.set(0.5, 0);
    scanHint.position.set(rightX, topY + 220);
    this.qrContainer.addChild(scanHint);
  }

  openNameEditor(pData, nameBtn) {
    if (this._activeNameInput) {
      this._activeNameInput.remove();
      this._activeNameInput = null;
    }
    const canvas = this.app.canvas;
    const rect = canvas.getBoundingClientRect();
    const gPos = nameBtn.getGlobalPosition();
    const scaleX = rect.width / CANVAS_WIDTH;
    const scaleY = rect.height / CANVAS_HEIGHT;

    const inp = document.createElement("input");
    inp.type = "text";
    inp.maxLength = 12;
    inp.value = pData.name || "";
    inp.style.position = "fixed";
    inp.style.left = `${rect.left + (gPos.x - 90) * scaleX}px`;
    inp.style.top = `${rect.top + (gPos.y - 36) * scaleY}px`;
    inp.style.width = `${180 * scaleX}px`;
    inp.style.height = `${34 * scaleY}px`;
    inp.style.fontFamily = "dogicapixel, monospace";
    inp.style.fontSize = `${Math.max(12, Math.floor(20 * scaleY))}px`;
    inp.style.textAlign = "center";
    inp.style.background = "#181a20";
    inp.style.color = "#ffffff";
    inp.style.border = "2px solid #ffffff";
    inp.style.outline = "none";
    inp.style.zIndex = "9999";

    nameBtn.visible = false;
    const openedAt = performance.now();
    const finishEdit = (saveVal) => {
      inp.removeEventListener("blur", commit);
      if (saveVal !== null) {
        if (saveVal) {
          pData.name = saveVal;
          pData.customName = true;
        } else {
          pData.customName = false;
          playerRegistry.resolveDefaultNames();
        }
      }
      nameBtn.visible = true;
      inp.remove();
      this._activeNameInput = null;
      if (saveVal !== null) this.renderSlots();
    };
    const commit = () => {
      if (performance.now() - openedAt < 120) return;
      finishEdit(inp.value.trim());
    };

    inp.addEventListener("keydown", (e) => {
      e.stopPropagation();
      if (e.key === "Enter") finishEdit(inp.value.trim());
      else if (e.key === "Escape") finishEdit(null);
    });
    inp.addEventListener("blur", commit);

    document.body.appendChild(inp);
    this._activeNameInput = inp;
    setTimeout(() => {
      inp.focus();
      inp.select();
    }, 0);
  }

  renderSlots() {
    const players = playerRegistry.getPlayers();
    const n = players.length;

    const nextPrevCardX = {};
    const prevTargets = this.cardTargets || [];
    for (const item of prevTargets) {
      if (item.idx < n) {
        nextPrevCardX[item.idx] = item.container.position.x;
      }
    }
    this._prevCardX = nextPrevCardX;

    this.slotsContainer.removeChildren();
    this.portraits = [];
    this.cardTargets = [];

    if (n === 0) return;

    const centerX = CANVAS_WIDTH / 2;
    const gap = n <= 4 ? 40 : 24;
    const boxW = n <= 4 ? 280 : Math.floor(Math.max(190, (1720 - (n - 1) * gap) / n));
    const boxH = 340;
    const totalW = n * boxW + (n - 1) * gap;
    const startX = centerX - totalW / 2;
    const boxY = Math.floor(CANVAS_HEIGHT / 2) - Math.floor(boxH / 2) - 50;

    players.forEach((pData, idx) => {
      const label = `P${idx + 1}`;
      const targetBx = Math.floor(startX + idx * (boxW + gap));
      const startBx = this._prevCardX[idx] !== undefined ? this._prevCardX[idx] : Math.floor(centerX - boxW / 2);
      const slotBox = new PIXI.Container();
      slotBox.position.set(startBx, Math.floor(boxY));
      this.cardTargets.push({ container: slotBox, targetX: targetBx, idx });

      const isLocalOwned = this.network.isHost ? pData.type !== "remote" : (pData.peerId && pData.peerId === this.network.peer?.id);
      const displayName = pData.name || (pData.type === "bot" ? `CPU${idx + 1}` : label);
      const nameBtn = new PIXI.Container();
      nameBtn.position.set(Math.floor(boxW / 2), -12);

      const labelText = new PIXI.Text({
        text: displayName,
        style: {
          fontFamily: "dogicapixel",
          fontSize: FONT_SIZES.btn,
          fill: COLORS.textMain,
          padding: 6
        }
      });
      labelText.roundPixels = true;
      labelText.alpha = 0.75;
      labelText.anchor.set(0.5, 1);
      nameBtn.addChild(labelText);

      if (isLocalOwned) {
        nameBtn.eventMode = "static";
        nameBtn.cursor = "text";
        const underline = new PIXI.Graphics();
        const uw = Math.max(40, labelText.width - 8);
        underline.moveTo(-uw / 2, -2);
        underline.lineTo(uw / 2, -2);
        underline.stroke({ color: COLORS.textMain, width: 4, alpha: 0.75 });
        nameBtn.addChild(underline);
        nameBtn.hitArea = new PIXI.Rectangle(-Math.max(60, uw / 2 + 12), -44, Math.max(120, uw + 24), 48);

        nameBtn.on("pointerdown", (e) => {
          e.stopPropagation();
          this.openNameEditor(pData, nameBtn);
        });
      }
      slotBox.addChild(nameBtn);

      const cardBg = new PIXI.Graphics();
      cardBg.rect(0, 0, boxW, boxH);
      cardBg.fill({ color: COLORS.cardBg });
      cardBg.stroke({ color: COLORS.cardBorder, width: 4 });
      slotBox.addChild(cardBg);

      if (pData) {
        // red X kick button
        const kickBtn = new PIXI.Graphics();
        kickBtn.rect(boxW - 52, 16, 36, 36);
        kickBtn.fill({ color: COLORS.dangerRed });
        kickBtn.moveTo(boxW - 52 + 8, 16 + 8);
        kickBtn.lineTo(boxW - 16 - 9, 16 + 36 - 9);
        kickBtn.stroke({ color: 0xffffff, width: 4 });
        kickBtn.moveTo(boxW - 16 - 9, 16 + 8);
        kickBtn.lineTo(boxW - 52 + 8, 16 + 36 - 9);
        kickBtn.stroke({ color: 0xffffff, width: 4 });

        kickBtn.eventMode = "static";
        kickBtn.cursor = "pointer";
        kickBtn.on("pointerdown", () => {
          sound.play("ui_click");
          playerRegistry.removePlayerAt(idx);
        });
        slotBox.addChild(kickBtn);

        // device icon
        const devType = pData.type || "keyboard";
        let devTex = null;
        if (devType === "keyboard") devTex = assets.getTexture("icon_keyboard");
        else if (devType === "controller") devTex = assets.getTexture("icon_controller");
        else if (devType === "bot") devTex = assets.getTexture("icon_cpu");

        if (devTex) {
          const devSprite = new PIXI.Sprite(devTex);
          devSprite.position.set(16, 16);
          devSprite.width = 44;
          devSprite.height = 44;
          slotBox.addChild(devSprite);
        }

        // character portrait frame
        const frameX = Math.floor(boxW / 2 - 62);
        const frameY = 64;
        const frameGfx = new PIXI.Graphics();
        frameGfx.rect(frameX, frameY, 124, 124);
        frameGfx.fill({ color: COLORS.btnNormal });
        frameGfx.stroke({ color: COLORS.cardBorder, width: 2 });
        slotBox.addChild(frameGfx);

        // character sprite inside frame
        const charInfo = assets.getCharacter(pData.charIdx);
        if (charInfo && charInfo.texture) {
          const charSprite = new PIXI.Sprite(charInfo.texture);
          charSprite.anchor.set(0.5);
          charSprite.position.set(Math.floor(boxW / 2), 126);
          charSprite.width = 96;
          charSprite.height = 96;
          slotBox.addChild(charSprite);
          this.portraits.push({ sprite: charSprite, idx });
        }

        // character name
        const nameText = new PIXI.Text({
          text: charInfo ? charInfo.name : "none",
          style: {
            fontFamily: "dogicapixel",
            fontSize: FONT_SIZES.small,
            fill: COLORS.textMain,
            padding: 4
          }
        });
        nameText.roundPixels = true;
        nameText.anchor.set(0.5);
        nameText.position.set(Math.floor(boxW / 2), 230);
        slotBox.addChild(nameText);

        // arrows
        const leftArrow = new PIXI.Text({
          text: "<",
          style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.small, fill: COLORS.textMuted, padding: 4 }
        });
        leftArrow.roundPixels = true;
        leftArrow.position.set(16, 210);
        leftArrow.eventMode = "static";
        leftArrow.cursor = "pointer";
        leftArrow.on("pointerdown", () => {
          sound.play("ui_click");
          playerRegistry.cycleCharacterByIndex(idx, -1);
        });
        slotBox.addChild(leftArrow);

        const rightArrow = new PIXI.Text({
          text: ">",
          style: { fontFamily: "dogicapixel", fontSize: FONT_SIZES.small, fill: COLORS.textMuted, padding: 4 }
        });
        rightArrow.roundPixels = true;
        rightArrow.position.set(boxW - 36, 210);
        rightArrow.eventMode = "static";
        rightArrow.cursor = "pointer";
        rightArrow.on("pointerdown", () => {
          sound.play("ui_click");
          playerRegistry.cycleCharacterByIndex(idx, 1);
        });
        slotBox.addChild(rightArrow);

        // status text
        const isBot = devType === "bot";
        const statusText = new PIXI.Text({
          text: isBot ? "cpu" : "READY",
          style: {
            fontFamily: "dogicapixel",
            fontSize: FONT_SIZES.small,
            fill: isBot ? COLORS.textMuted : COLORS.readyGreen,
            padding: 4
          }
        });
        statusText.roundPixels = true;
        statusText.anchor.set(0.5);
        statusText.position.set(Math.floor(boxW / 2), boxH - 40);
        slotBox.addChild(statusText);
      } else {
        const emptyText = new PIXI.Text({
          text: "open",
          style: {
            fontFamily: "dogicapixel",
            fontSize: FONT_SIZES.small,
            fill: COLORS.textMuted,
            padding: 4
          }
        });
        emptyText.roundPixels = true;
        emptyText.anchor.set(0.5);
        emptyText.position.set(Math.floor(boxW / 2), Math.floor(boxH / 2));
        slotBox.addChild(emptyText);

        slotBox.eventMode = "static";
        slotBox.cursor = "pointer";
        slotBox.on("pointerdown", () => {
          sound.play("ui_click");
          playerRegistry.addPlayer("keyboard", "keyboard");
        });
      }

      this.slotsContainer.addChild(slotBox);
    });
  }

  renderButtons() {
    this.buttonsContainer.removeChildren();
    this.actionButtons = [];

    const centerX = CANVAS_WIDTH / 2;
    const currentH = CANVAS_HEIGHT;

    const boxY = Math.floor(CANVAS_HEIGHT / 2) - Math.floor(340 / 2) - 50;
    const rowY = boxY + 340 + 18;

    const players = playerRegistry.getPlayers();
    const targetHintY = players.length === 0 ? Math.floor(CANVAS_HEIGHT / 2) - 60 : rowY;
    if (this._hintY === undefined) this._hintY = targetHintY;
    this._hintTargetY = targetHintY;

    const hint = new PIXI.Text({
      text: "hit a key / button to join!",
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.small,
        fill: COLORS.textMuted,
        padding: 4
      }
    });
    hint.roundPixels = true;
    hint.anchor.set(0.5, 0);
    hint.position.set(centerX, this._hintY);
    this.hintContainer.removeChildren();
    this.hintContainer.addChild(hint);
    this.hintText = hint;

    const btnsY = rowY + 40;
    const roundsBtnW = 200;
    const selectBtnW = 190;
    const botBtnW = 180;
    const btnH = 48;
    const rowGap = 18;

    let totalSubW = roundsBtnW + rowGap + selectBtnW;
    if (players.length < 8) {
      totalSubW += rowGap + botBtnW;
    }
    const leftSubX = centerX - totalSubW / 2;

    // rounds button (nav 0)
    this.actionButtons.push(this.createOptionButton(
      `${this.rounds} rounds`,
      leftSubX + roundsBtnW / 2,
      btnsY + btnH / 2,
      roundsBtnW,
      btnH,
      () => {
        sound.play("ui_click");
        this.rounds = this.rounds === 5 ? 10 : (this.rounds === 10 ? 15 : 5);
        this.renderButtons();
      },
      this.selectedNavIdx === 0
    ));

    // custom button (nav 1)
    this.actionButtons.push(this.createOptionButton(
      "custom...",
      leftSubX + roundsBtnW + rowGap + selectBtnW / 2,
      btnsY + btnH / 2,
      selectBtnW,
      btnH,
      () => {
        sound.play("ui_select");
        if (this.onSelect) this.onSelect();
      },
      this.selectedNavIdx === 1
    ));

    // bot button (nav 2 if present)
    if (players.length < 8) {
      const botX = leftSubX + roundsBtnW + rowGap + selectBtnW + rowGap + botBtnW / 2;
      this.actionButtons.push(this.createOptionButton(
        "+ bot",
        botX,
        btnsY + btnH / 2,
        botBtnW,
        btnH,
        () => {
          sound.play("ui_click");
          playerRegistry.addBot();
        },
        this.selectedNavIdx === 2
      ));
    }

    // play button
    const canPlay = players.length >= 2;
    const playIdx = this.actionButtons.length;
    const isPlaySelected = this.selectedNavIdx === playIdx;
    const playY = btnsY + btnH + 22 + 38;
    const playBtn = new PIXI.Container();
    playBtn.position.set(centerX, playY);

    const playBg = new PIXI.Graphics();
    playBg.rect(-210, -38, 420, 76);
    playBg.fill({ color: COLORS.btnNormal });
    if (isPlaySelected) {
      playBg.stroke({ color: COLORS.btnActive, width: 4 });
    } else if (canPlay) {
      playBg.stroke({ color: COLORS.cardBorder, width: 4 });
    }
    playBtn.addChild(playBg);

    const playLabel = new PIXI.Text({
      text: "play",
      style: {
        fontFamily: "dogicapixel",
        fontSize: 26,
        fill: canPlay ? COLORS.textMain : COLORS.textMuted,
        padding: 6
      }
    });
    playLabel.roundPixels = true;
    playLabel.anchor.set(0.5);
    playBtn.addChild(playLabel);

    const triggerPlay = () => {
      if (canPlay) {
        sound.play("ui_select");
        if (this.onStartGame) this.onStartGame(playerRegistry.getPlayers());
      }
    };

    if (canPlay) {
      playBtn.eventMode = "static";
      playBtn.cursor = "pointer";
      playBtn.on("pointerover", () => {
        playBg.clear();
        playBg.rect(-260, -48, 520, 96);
        playBg.fill({ color: COLORS.btnHover });
        playBg.stroke({ color: COLORS.btnActive, width: 4 });
      });
      playBtn.on("pointerout", () => {
        playBg.clear();
        playBg.rect(-260, -48, 520, 96);
        playBg.fill({ color: COLORS.btnNormal });
        playBg.stroke({ color: COLORS.cardBorder, width: 4 });
      });
      playBtn.on("pointerdown", triggerPlay);
    }
    this.buttonsContainer.addChild(playBtn);
    this.actionButtons.push({ type: "play", action: triggerPlay });

    // back button
    const backIdx = this.actionButtons.length;
    const isBackSelected = this.selectedNavIdx === backIdx;
    const backY = currentH - 86 + 30;
    this.actionButtons.push(this.createOptionButton(
      "back",
      centerX,
      backY,
      300,
      60,
      () => {
        sound.play("ui_select");
        if (this.popupActive) {
        if (this.leavePopupActive) this.closeLeavePopup();
        else this.closeJoinPopup();
        return;
      }
      this.requestLeave();
      },
      isBackSelected
    ));

    this.renderJoinLobbyButton();
  }

  createOptionButton(text, x, y, width, height, onClick, isSelected = false) {
    const btn = new PIXI.Container();
    btn.position.set(Math.floor(x), Math.floor(y));

    const bg = new PIXI.Graphics();
    bg.rect(-width / 2, -height / 2, width, height);
    bg.fill({ color: COLORS.btnNormal });
    if (isSelected) {
      bg.stroke({ color: COLORS.btnActive, width: 4 });
    }
    btn.addChild(bg);

    const label = new PIXI.Text({
      text,
      style: {
        fontFamily: "dogicapixel",
        fontSize: FONT_SIZES.small,
        fill: COLORS.textMain,
        padding: 4
      }
    });
    label.roundPixels = true;
    label.anchor.set(0.5);
    btn.addChild(label);

    btn.eventMode = "static";
    btn.cursor = "pointer";

    btn.on("pointerover", () => {
      bg.clear();
      bg.rect(-width / 2, -height / 2, width, height);
      bg.fill({ color: COLORS.btnHover });
      bg.stroke({ color: COLORS.btnActive, width: 4 });
    });

    btn.on("pointerout", () => {
      bg.clear();
      bg.rect(-width / 2, -height / 2, width, height);
      bg.fill({ color: COLORS.btnNormal });
    });

    btn.on("pointerdown", onClick);

    this.buttonsContainer.addChild(btn);
    return { type: "btn", action: onClick };
  }

  update(dt) {
    this.swayTimer += dt;
    if (this.popupActive && this.popupAnimTimer < 0.25) {
      this.popupAnimTimer = Math.min(0.25, this.popupAnimTimer + dt);
      if (this.popupCard) {
        const progress = this.popupAnimTimer / 0.25;
        const ease = 1.0 - Math.pow(1.0 - progress, 3);
        this.popupCard.position.y = Math.floor(-200 + (CANVAS_HEIGHT / 2 + 200) * ease);
      }
    }
    if (this.popupActive) return;

    // smoothly animate player cards outward toward their centered target X
    if (!this._prevCardX) this._prevCardX = {};
    this.cardTargets.forEach(({ container, targetX, idx }) => {
      container.position.x += (targetX - container.position.x) * Math.min(1.0, dt * 12.0);
      this._prevCardX[idx] = container.position.x;
    });

    if (this.hintText && this._hintTargetY !== undefined) {
      this._hintY += (this._hintTargetY - this._hintY) * Math.min(1.0, dt * 12.0);
      this.hintText.position.y = this._hintY;
    }

    this.portraits.forEach(({ sprite, idx }) => {
      const swayDeg = Math.sin(this.swayTimer * 2.8 + idx * 1.1) * 5.0;
      sprite.rotation = (swayDeg * Math.PI) / 180;
    });

    // poll HTML5 gamepads for character cycling
    const gamepads = navigator.getGamepads ? navigator.getGamepads() : [];
    for (let i = 0; i < gamepads.length; i++) {
      const gp = gamepads[i];
      if (!gp || !gp.connected) continue;

      // d-pad / left stick for cycling character for this controller
      if (gp.axes[0] < -0.6 || gp.buttons[14]?.pressed) {
        if (!gp._stickHeld) {
          playerRegistry.cycleCharacterByDevice("controller", `pad_${i}`, -1);
          sound.play("ui_click");
          gp._stickHeld = true;
        }
      } else if (gp.axes[0] > 0.6 || gp.buttons[15]?.pressed) {
        if (!gp._stickHeld) {
          playerRegistry.cycleCharacterByDevice("controller", `pad_${i}`, 1);
          sound.play("ui_click");
          gp._stickHeld = true;
        }
      } else if (Math.abs(gp.axes[0]) < 0.2) {
        gp._stickHeld = false;
      }
    }

    // controller / keyboard navigation in setup menu
    if (input.nav.inputMode === "controller") {
      const totalButtons = this.actionButtons.length;

      // left / right cycles character for player 1 (keyboard)
      if (input.nav.left) {
        playerRegistry.cycleCharacterByDevice("keyboard", "keyboard", -1);
      } else if (input.nav.right) {
        playerRegistry.cycleCharacterByDevice("keyboard", "keyboard", 1);
      }

      if (input.nav.up) {
        if (this.selectedNavIdx === -1) this.selectedNavIdx = 0;
        else this.selectedNavIdx = (this.selectedNavIdx - 1 + totalButtons) % totalButtons;
        this.renderButtons();
      } else if (input.nav.down) {
        if (this.selectedNavIdx === -1) this.selectedNavIdx = 0;
        else this.selectedNavIdx = (this.selectedNavIdx + 1) % totalButtons;
        this.renderButtons();
      }

      if (input.nav.select && this.selectedNavIdx >= 0) {
        const btn = this.actionButtons[this.selectedNavIdx];
        if (btn && btn.action) btn.action();
      }

      if (input.nav.back) {
        if (this.popupActive) {
        if (this.leavePopupActive) this.closeLeavePopup();
        else this.closeJoinPopup();
        return;
      }
      this.requestLeave();
      }
    } else {
      if (this.selectedNavIdx !== -1) {
        this.selectedNavIdx = -1;
        this.renderButtons();
      }
    }
  }
}
