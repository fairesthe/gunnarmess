// --------------------
// bot ai steering and dash logic (1:1 with python ai.py)
// --------------------

function seek(pos, targetPos) {
  const dx = targetPos.x - pos.x;
  const dy = targetPos.y - pos.y;
  const dist = Math.hypot(dx, dy);
  if (dist < 0.001) return [{ x: 0, y: 0 }, 0];
  return [{ x: dx / dist, y: dy / dist }, dist];
}

function flee(pos, dangerPos) {
  const dx = pos.x - dangerPos.x;
  const dy = pos.y - dangerPos.y;
  const dist = Math.hypot(dx, dy);
  if (dist < 0.001) return [{ x: 0, y: 0 }, 0];
  return [{ x: dx / dist, y: dy / dist }, dist];
}

export function calculateSteering(botEntry, alivePlayers, minigameMod, messMod = null) {
  const bx = botEntry.position.x;
  const by = botEntry.position.y;
  const bpos = { x: bx, y: by };

  if (botEntry.wanderAng === undefined) botEntry.wanderAng = Math.random() * Math.PI * 2;
  if (botEntry.turnBias === undefined) botEntry.turnBias = Math.random() < 0.5 ? -1.0 : 1.0;

  if (Math.random() < 0.12) botEntry.turnBias = -botEntry.turnBias;
  botEntry.wanderAng += (Math.random() * 1.2 - 0.6) * botEntry.turnBias;

  let fleeX = 0;
  let fleeY = 0;
  let dangerLevel = 0;

  const hazards = [];
  if (minigameMod && typeof minigameMod.getAiHazards === "function") {
    hazards.push(...minigameMod.getAiHazards());
  }
  if (messMod && typeof messMod.getAiHazards === "function") {
    hazards.push(...messMod.getAiHazards());
  }

  for (const h of hazards) {
    const hType = h.type || "point";
    if (hType === "point") {
      const rad = h.radius || 260;
      const weightMult = h.weight || 2.0;
      const [fDir, dist] = flee(bpos, h.pos);
      if (dist < rad && dist > 0.001) {
        const w = (rad - dist) / rad;
        fleeX += fDir.x * w * weightMult;
        fleeY += fDir.y * w * weightMult;
        dangerLevel = Math.max(dangerLevel, h.dangerLevel !== undefined ? h.dangerLevel : w);
      }
    } else if (hType === "right_edge") {
      const limitX = h.x || 1400;
      if (bx > limitX) {
        const w = Math.min(2.5, (bx - limitX) / 100.0);
        fleeX -= 1.8 * w;
        if (by < 350) fleeY += 0.8;
        else if (by > 750) fleeY -= 0.8;
        dangerLevel = Math.max(dangerLevel, 1.2);
      }
    } else if (hType === "left_edge") {
      const limitX = h.x || 320;
      if (bx < limitX) {
        const w = Math.min(2.5, (limitX - bx) / 100.0);
        fleeX += 1.8 * w;
        dangerLevel = Math.max(dangerLevel, 1.2);
      }
    }
  }

  if (dangerLevel > 0.4) {
    const mag = Math.hypot(fleeX, fleeY);
    if (mag > 0.001) return { x: fleeX / mag, y: fleeY / mag };
  }

  let seekX = 0;
  let seekY = 0;
  let targetPos = null;

  if (minigameMod && typeof minigameMod.getAiTarget === "function") {
    targetPos = minigameMod.getAiTarget(botEntry, alivePlayers);
  }

  if (!targetPos) {
    const opponents = alivePlayers.filter(o => o !== botEntry && o.alive);
    if (opponents.length > 0) {
      if (Math.random() < 0.20) {
        targetPos = { x: 320 + Math.random() * 1280, y: 220 + Math.random() * 640 };
      } else {
        const choice = opponents[Math.floor(Math.random() * opponents.length)];
        targetPos = {
          x: choice.position.x + (Math.random() * 80 - 40),
          y: choice.position.y + (Math.random() * 80 - 40)
        };
      }
    }
  }

  if (targetPos) {
    const [sDir] = seek(bpos, targetPos);
    seekX = sDir.x;
    seekY = sDir.y;
  }

  const turnSign = botEntry.turnBias;
  const jitterX = (Math.random() * 0.9 - 0.45) + Math.cos(botEntry.wanderAng) * 0.35;
  const jitterY = (Math.random() * 0.9 - 0.45) + Math.sin(botEntry.wanderAng) * 0.35;

  const angle = botEntry.body.angle || 0;
  const dotHeading = seekX * Math.cos(angle) + seekY * Math.sin(angle);
  if (dotHeading < -0.3) {
    seekX += -seekY * turnSign * 0.75;
    seekY += seekX * turnSign * 0.75;
  }

  const finalX = seekX + fleeX * 0.4 + jitterX;
  const finalY = seekY + fleeY * 0.4 + jitterY;
  const fMag = Math.hypot(finalX, finalY);
  if (fMag > 0.001) return { x: finalX / fMag, y: finalY / fMag };
  return { x: 1, y: 0 };
}

export function shouldBotDash(botEntry, alivePlayers, minigameMod, messMod = null) {
  if (botEntry.dashTimer > 0) return false;

  if (minigameMod && typeof minigameMod.shouldBotDash === "function") {
    const res = minigameMod.shouldBotDash(botEntry, alivePlayers, messMod);
    if (res !== null && res !== undefined) return Boolean(res);
  }

  // fallback tactical ram if near an opponent
  const bx = botEntry.position.x;
  const by = botEntry.position.y;
  const bdir = botEntry.botDir || { x: 0, y: 0 };
  for (const other of alivePlayers) {
    if (other === botEntry || !other.alive) continue;
    const dist = Math.hypot(other.position.x - bx, other.position.y - by);
    if (dist > 50 && dist < 210) {
      const dx = (other.position.x - bx) / dist;
      const dy = (other.position.y - by) / dist;
      if ((bdir.x * dx + bdir.y * dy) > 0.8 && Math.random() < 0.06) {
        return true;
      }
    }
  }
  return false;
}

export function updateBotInput(botEntry, alivePlayers, minigameMod, dt, messMod = null) {
  botEntry.botTimer = (botEntry.botTimer || 0) - dt;
  if (botEntry.botTimer <= 0) {
    botEntry.botTimer = 0.12 + Math.random() * 0.12;
    botEntry.botDir = calculateSteering(botEntry, alivePlayers, minigameMod, messMod);
  }
  const dir = botEntry.botDir || { x: 0, y: 0 };
  const dash = shouldBotDash(botEntry, alivePlayers, minigameMod, messMod);
  return { dx: dir.x, dy: dir.y, dash };
}
