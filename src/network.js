// --------------------
// serverless webrtc networking with peerjs and cloudflare stun
// --------------------

import { Peer } from "peerjs";

export class NetworkManager {
  constructor(onMessageCallback, onPeerJoinCallback) {
    this.peer = null;
    this.connections = new Map(); // peerId -> DataConnection
    this.isHost = false;
    this.roomCode = null;
    this.onMessage = onMessageCallback || (() => {});
    this.onPeerJoin = onPeerJoinCallback || (() => {});
  }

  // generate clean 4-character room code
  generateRoomCode() {
    const chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
    let code = "";
    for (let i = 0; i < 4; i++) {
      code += chars.charAt(Math.floor(Math.random() * chars.length));
    }
    return code;
  }

  // initialize host peer
  initHost(onReady) {
    this.isHost = true;
    this.roomCode = this.generateRoomCode();
    const peerId = `gunnarmess-${this.roomCode}`;

    this.peer = new Peer(peerId, {
      config: {
        iceServers: [
          { urls: "stun:stun.cloudflare.com:3478" },
          { urls: "stun:stun.l.google.com:19302" }
        ]
      }
    });

    this.peer.on("open", (id) => {
      console.log("host peer open with room code:", this.roomCode);
      if (onReady) onReady(this.roomCode);
    });

    this.peer.on("connection", (conn) => {
      this.setupConnection(conn);
    });

    this.peer.on("error", (err) => {
      console.error("peerjs host error:", err);
    });
  }

  // initialize client peer and connect to host
  joinRoom(code, role = "client", onConnected, onError) {
    this.isHost = false;
    this.roomCode = code.toUpperCase().trim();
    const targetPeerId = `gunnarmess-${this.roomCode}`;

    this.peer = new Peer({
      config: {
        iceServers: [
          { urls: "stun:stun.cloudflare.com:3478" },
          { urls: "stun:stun.l.google.com:19302" }
        ]
      }
    });

    let settled = false;
    const timeoutId = setTimeout(() => {
      if (!settled) {
        settled = true;
        if (onError) onError(new Error("connection timeout"));
      }
    }, 8000);

    this.peer.on("open", () => {
      console.log("client peer open, connecting to host:", targetPeerId);
      const conn = this.peer.connect(targetPeerId, {
        metadata: { role } // "client" or "controller"
      });

      conn.on("open", () => {
        if (settled) return;
        settled = true;
        clearTimeout(timeoutId);
        console.log("connected to host:", targetPeerId);
        this.setupConnection(conn);
        if (onConnected) onConnected(conn);
      });

      conn.on("error", (err) => {
        if (settled) return;
        settled = true;
        clearTimeout(timeoutId);
        console.error("connection error:", err);
        if (onError) onError(err);
      });
    });

    this.peer.on("error", (err) => {
      if (settled) return;
      settled = true;
      clearTimeout(timeoutId);
      console.error("client peer error:", err);
      if (onError) onError(err);
    });
  }

  setupConnection(conn) {
    this.connections.set(conn.peer, conn);

    conn.on("data", (data) => {
      this.onMessage(conn.peer, data);
    });

    conn.on("close", () => {
      this.connections.delete(conn.peer);
      console.log("peer disconnected:", conn.peer);
    });

    this.onPeerJoin(conn);
  }

  // broadcast to all connected peers
  broadcast(data, filterRole = null) {
    for (const [_, conn] of this.connections) {
      if (conn.open) {
        if (!filterRole || conn.metadata?.role === filterRole) {
          conn.send(data);
        }
      }
    }
  }

  // send to specific peer or host
  send(data) {
    for (const [_, conn] of this.connections) {
      if (conn.open) {
        conn.send(data);
      }
    }
  }
}
