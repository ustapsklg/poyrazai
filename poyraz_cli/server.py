"""
PoyrazAI Mobile Web Remote & Hub Server
Aynı yerel Wi-Fi ağına bağlı akıllı telefonlardan (iOS/Android) ve tarayıcılardan
PoyrazAI ajanını uzaktan yönetmeyi sağlar:
  - Canlı Terminal & Düşünce Akışı (WebSocket)
  - Telefondan Türkçe Sesli Kodlama (HTML5 Web Speech)
  - Telefondan Kamera ile Fotoğraf / UI Çizimi Çekip Koda Dönüştürme
  - Tek Dokunuşla /undo, /map, /cd, /skill ve Model Değiştirme
"""

import asyncio
import base64
import json
import os
import socket
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
import uvicorn


def get_local_ip() -> str:
    """Bilgisayarın yerel ağdaki (Wi-Fi/LAN) IP adresini tespit eder."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


class WebRemoteHub:
    """Mobil Web Arayüzü ve WebSocket Yöneticisi."""

    def __init__(self, agent_instance=None, port: int = 7860):
        self.agent = agent_instance
        self.port = port
        self.local_ip = get_local_ip()
        self.active_websockets: List[WebSocket] = []
        self.app = FastAPI(title="PoyrazAI Mobile Hub")
        self.server_thread: Optional[threading.Thread] = None

        # CORS
        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

        self._setup_routes()

    def set_agent(self, agent_instance):
        self.agent = agent_instance

    def _setup_routes(self):
        app = self.app

        @app.get("/", response_class=HTMLResponse)
        async def get_index():
            return self._render_mobile_ui()

        @app.websocket("/ws")
        async def websocket_endpoint(websocket: WebSocket):
            await websocket.accept()
            self.active_websockets.append(websocket)
            try:
                # İlk bağlantıda durum gönder
                if self.agent:
                    await websocket.send_json({
                        "type": "status",
                        "brain": self.agent.brain_model,
                        "editor": self.agent.editor_model,
                        "project_dir": str(self.agent.project_dir),
                    })
                while True:
                    data = await websocket.receive_text()
                    msg = json.loads(data)
                    action = msg.get("action")

                    if action == "prompt" and self.agent:
                        prompt_text = msg.get("text", "")
                        # Arka planda çalıştır ve canlı yayınla
                        threading.Thread(
                            target=self._execute_agent_prompt,
                            args=(prompt_text,),
                            daemon=True,
                        ).start()

                    elif action == "undo" and self.agent:
                        ok, res_msg = self.agent.undo()
                        await self.broadcast({
                            "type": "event",
                            "phase": "undo",
                            "message": f"{'✔ ' if ok else '✖ '}{res_msg}",
                        })

                    elif action == "cd" and self.agent:
                        new_path = Path(msg.get("path", "")).resolve()
                        if new_path.exists() and new_path.is_dir():
                            self.agent.set_project_dir(new_path)
                            await self.broadcast({
                                "type": "status",
                                "brain": self.agent.brain_model,
                                "editor": self.agent.editor_model,
                                "project_dir": str(self.agent.project_dir),
                            })
                            await self.broadcast({
                                "type": "event",
                                "phase": "done",
                                "message": f"Dizin değiştirildi: {new_path}",
                            })

            except WebSocketDisconnect:
                if websocket in self.active_websockets:
                    self.active_websockets.remove(websocket)
            except Exception:
                if websocket in self.active_websockets:
                    self.active_websockets.remove(websocket)

        @app.post("/api/upload_image")
        async def upload_image(file: UploadFile = File(...), prompt: str = Form("Bu görseldeki UI arayüzünü koda dönüştür.")):
            """Telefondan çekilen fotoğrafı kaydeder ve Vision modeline analiz ettirir."""
            if not self.agent:
                return JSONResponse({"error": "Ajan hazır değil"}, status_code=500)

            upload_dir = self.agent.project_dir / ".poyraz_uploads"
            upload_dir.mkdir(exist_ok=True)
            saved_path = upload_dir / file.filename

            content = await file.read()
            with open(saved_path, "wb") as f:
                f.write(content)

            from poyraz_cli.vision import VisionEngine
            vision = VisionEngine(base_url=self.agent.llm.base_url)
            analysis = vision.analyze_image(saved_path, prompt=prompt)

            await self.broadcast({
                "type": "event",
                "phase": "vision",
                "message": f"📷 Görsel Analizi ({file.filename}):\n{analysis}",
            })

            return {"status": "ok", "filename": file.filename, "analysis": analysis}

    def _execute_agent_prompt(self, user_prompt: str):
        """Web/Telefondan gelen promptu çalıştırır ve WebSocket'e aktarır."""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        def on_event(phase: str, msg: str):
            asyncio.run(self.broadcast({"type": "event", "phase": phase, "message": msg}))

        def on_thought(token: str):
            asyncio.run(self.broadcast({"type": "thought_token", "token": token}))

        def on_diff(token: str):
            asyncio.run(self.broadcast({"type": "diff_token", "token": token}))

        def on_chat(token: str):
            asyncio.run(self.broadcast({"type": "chat_token", "token": token}))

        try:
            self.agent.run(
                user_prompt=user_prompt,
                on_event=on_event,
                on_thought=on_thought,
                on_diff=on_diff,
                on_chat=on_chat,
            )
        except Exception as e:
            asyncio.run(self.broadcast({"type": "event", "phase": "error", "message": f"Hata: {str(e)}"}))

    async def broadcast(self, message: Dict[str, Any]):
        """Tüm bağlı mobil cihazlara anlık WebSocket paketi fırlatır."""
        to_remove = []
        for ws in self.active_websockets:
            try:
                await ws.send_json(message)
            except Exception:
                to_remove.append(ws)
        for ws in to_remove:
            if ws in self.active_websockets:
                self.active_websockets.remove(ws)

    def start_background(self):
        """Sunucuyu arka planda sessizce başlatır."""
        def run_server():
            uvicorn.run(self.app, host="0.0.0.0", port=self.port, log_level="error")

        self.server_thread = threading.Thread(target=run_server, daemon=True)
        self.server_thread.start()

    def _render_mobile_ui(self) -> str:
        """Fütüristik, Cam Efektli (Glassmorphic) & Türkçe Mobil Web Arayüzü."""
        return """<!DOCTYPE html>
<html lang="tr" class="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>PoyrazAI — Mobil Kontrol Merkezi</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <style>
        body { background: #0b0f19; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #f3f4f6; }
        .glass { background: rgba(17, 24, 39, 0.75); backdrop-filter: blur(16px); border: 1px solid rgba(255, 255, 255, 0.08); }
        .glow-cyan { box-shadow: 0 0 25px rgba(6, 182, 212, 0.25); }
        .glow-pulse { animation: pulse 2s infinite; }
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }
        ::-webkit-scrollbar { width: 4px; }
        ::-webkit-scrollbar-thumb { background: #374151; border-radius: 4px; }
    </style>
</head>
<body class="h-screen flex flex-col justify-between overflow-hidden select-none">

    <!-- Üst Bar (Header) -->
    <header class="glass px-4 py-3 flex items-center justify-between z-20">
        <div class="flex items-center space-x-3">
            <div class="w-9 h-9 rounded-xl bg-gradient-to-tr from-cyan-500 to-blue-600 flex items-center justify-center shadow-lg shadow-cyan-500/30">
                <i class="fa-solid fa-bolt text-white text-lg"></i>
            </div>
            <div>
                <h1 class="text-base font-bold tracking-wide flex items-center gap-1.5">
                    PoyrazAI <span class="text-[10px] px-1.5 py-0.5 rounded-full bg-cyan-500/20 text-cyan-400 font-mono border border-cyan-500/30">v3.5</span>
                </h1>
                <p id="status-bar" class="text-xs text-gray-400 truncate max-w-[200px]">Bağlanıyor...</p>
            </div>
        </div>
        <div class="flex items-center space-x-2">
            <span id="conn-dot" class="w-2.5 h-2.5 rounded-full bg-yellow-500 glow-pulse"></span>
            <button onclick="triggerUndo()" class="w-9 h-9 rounded-xl glass flex items-center justify-center text-red-400 active:scale-95 transition-all" title="Geri Al (/undo)">
                <i class="fa-solid fa-rotate-left text-sm"></i>
            </button>
        </div>
    </header>

    <!-- Ana Terminal / Sohbet Akışı -->
    <main id="terminal-feed" class="flex-1 p-4 overflow-y-auto space-y-3 text-sm font-mono z-10">
        <div class="glass p-3.5 rounded-2xl border border-cyan-500/20 text-xs text-gray-300">
            <p class="text-cyan-400 font-bold mb-1 flex items-center gap-1.5">
                <i class="fa-solid fa-satellite-dish"></i> Poyraz Mobil Hub Aktif
            </p>
            <p>Aynı Wi-Fi ağından bilgisayarındaki yapay zekayı yönetiyorsun. Sesle konuşabilir, fotoğraf yükleyebilir veya komut verebilirsin.</p>
        </div>
    </main>

    <!-- Hızlı Aksiyon Çubuğu (Quick Actions) -->
    <div class="px-4 py-2 flex space-x-2 overflow-x-auto no-scrollbar z-20">
        <button onclick="sendQuick('/undo')" class="glass px-3 py-1.5 rounded-full text-xs font-semibold text-red-400 whitespace-nowrap active:scale-95 transition">
            <i class="fa-solid fa-rotate-left mr-1"></i> /undo
        </button>
        <button onclick="sendQuick('/map')" class="glass px-3 py-1.5 rounded-full text-xs font-semibold text-yellow-400 whitespace-nowrap active:scale-95 transition">
            <i class="fa-solid fa-diagram-project mr-1"></i> AST Map
        </button>
        <button onclick="sendQuick('/rules')" class="glass px-3 py-1.5 rounded-full text-xs font-semibold text-cyan-400 whitespace-nowrap active:scale-95 transition">
            <i class="fa-solid fa-scroll mr-1"></i> Kurallar
        </button>
        <button onclick="sendQuick('/skill list')" class="glass px-3 py-1.5 rounded-full text-xs font-semibold text-purple-400 whitespace-nowrap active:scale-95 transition">
            <i class="fa-solid fa-wand-magic-sparkles mr-1"></i> Skills
        </button>
        <button onclick="clearTerminal()" class="glass px-3 py-1.5 rounded-full text-xs font-semibold text-gray-400 whitespace-nowrap active:scale-95 transition">
            <i class="fa-solid fa-trash-can mr-1"></i> Temizle
        </button>
    </div>

    <!-- Alt Giriş Paneli (Input & Ses & Kamera) -->
    <footer class="glass p-3 z-20">
        <div class="flex items-center space-x-2">
            <!-- Kamera / Fotoğraf Yükleme Butonu -->
            <label class="w-11 h-11 rounded-2xl glass flex items-center justify-center text-purple-400 cursor-pointer active:scale-95 transition">
                <i class="fa-solid fa-camera text-base"></i>
                <input type="file" id="camera-input" accept="image/*" capture="environment" class="hidden" onchange="handleImageUpload(event)">
            </label>

            <!-- Metin Giriş Kutusu -->
            <input type="text" id="prompt-input" placeholder="Komut veya mesaj yaz... (@dosya)" 
                   class="flex-1 bg-gray-900/80 border border-gray-700/60 rounded-2xl px-4 py-2.5 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-cyan-500 transition"
                   onkeydown="if(event.key === 'Enter') sendPrompt()">

            <!-- Mikrofon Butonu (Web Speech) -->
            <button id="mic-btn" onclick="toggleVoice()" class="w-11 h-11 rounded-2xl glass flex items-center justify-center text-cyan-400 active:scale-95 transition">
                <i id="mic-icon" class="fa-solid fa-microphone text-base"></i>
            </button>

            <!-- Gönder Butonu -->
            <button onclick="sendPrompt()" class="w-11 h-11 rounded-2xl bg-gradient-to-tr from-cyan-500 to-blue-600 flex items-center justify-center text-white shadow-lg shadow-cyan-500/30 active:scale-95 transition">
                <i class="fa-solid fa-arrow-up text-base"></i>
            </button>
        </div>
    </footer>

    <!-- WebSocket & UI Mantığı -->
    <script>
        const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${wsProtocol}//${window.location.host}/ws`;
        let ws;
        const feed = document.getElementById('terminal-feed');
        const statusBar = document.getElementById('status-bar');
        const connDot = document.getElementById('conn-dot');
        const promptInput = document.getElementById('prompt-input');

        function connectWS() {
            ws = new WebSocket(wsUrl);
            ws.onopen = () => {
                connDot.className = 'w-2.5 h-2.5 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399]';
                statusBar.innerText = 'Çevrimiçi (Bağlandı)';
            };
            ws.onclose = () => {
                connDot.className = 'w-2.5 h-2.5 rounded-full bg-red-500 glow-pulse';
                statusBar.innerText = 'Bağlantı koptu, yeniden deneniyor...';
                setTimeout(connectWS, 2000);
            };
            ws.onmessage = (e) => {
                const data = JSON.parse(e.data);
                handleServerMessage(data);
            };
        }

        function handleServerMessage(data) {
            if (data.type === 'status') {
                statusBar.innerText = `${data.brain} | ${data.project_dir.split('\\\\').pop()}`;
            } else if (data.type === 'event') {
                appendLog(data.phase, data.message);
            } else if (data.type === 'chat_token' || data.type === 'thought_token' || data.type === 'diff_token') {
                appendStreamToken(data.token);
            }
        }

        let currentStreamEl = null;

        function appendStreamToken(token) {
            if (!currentStreamEl) {
                currentStreamEl = document.createElement('div');
                currentStreamEl.className = 'glass p-3 rounded-2xl text-xs leading-relaxed text-gray-200 border-l-2 border-cyan-400';
                feed.appendChild(currentStreamEl);
            }
            currentStreamEl.innerText += token;
            feed.scrollTop = feed.scrollHeight;
        }

        function appendLog(phase, text) {
            currentStreamEl = null;
            const logEl = document.createElement('div');
            let color = 'text-cyan-400 border-cyan-500/30';
            if (phase === 'error') color = 'text-red-400 border-red-500/30';
            if (phase === 'done') color = 'text-emerald-400 border-emerald-500/30';
            if (phase === 'undo') color = 'text-yellow-400 border-yellow-500/30';

            logEl.className = `glass p-3 rounded-2xl text-xs leading-relaxed ${color} border`;
            logEl.innerHTML = text.replace(/\\n/g, '<br>');
            feed.appendChild(logEl);
            feed.scrollTop = feed.scrollHeight;
        }

        function sendPrompt() {
            const text = promptInput.value.trim();
            if (!text || !ws || ws.readyState !== WebSocket.OPEN) return;

            appendLog('user', `🧑 <b>Sen:</b> ${text}`);
            ws.send(JSON.stringify({ action: 'prompt', text: text }));
            promptInput.value = '';
        }

        function sendQuick(cmd) {
            promptInput.value = cmd;
            sendPrompt();
        }

        function triggerUndo() {
            if (ws && ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({ action: 'undo' }));
            }
        }

        function clearTerminal() {
            feed.innerHTML = '';
        }

        // HTML5 Web Speech (Telefondan Türkçe Ses Tanıma)
        let recognition = null;
        let isListening = false;
        if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
            const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
            recognition = new SpeechRec();
            recognition.lang = 'tr-TR';
            recognition.continuous = false;
            recognition.interimResults = false;

            recognition.onresult = (event) => {
                const transcript = event.results[0][0].transcript;
                promptInput.value = transcript;
                sendPrompt();
                toggleVoice();
            };
            recognition.onerror = () => toggleVoice();
            recognition.onend = () => { if (isListening) toggleVoice(); };
        }

        function toggleVoice() {
            const micBtn = document.getElementById('mic-btn');
            const micIcon = document.getElementById('mic-icon');
            if (!recognition) {
                alert('Tarayıcınız ses tanımayı desteklemiyor.');
                return;
            }
            if (!isListening) {
                recognition.start();
                isListening = true;
                micBtn.className = 'w-11 h-11 rounded-2xl bg-red-500/20 text-red-400 border border-red-500/40 glow-pulse flex items-center justify-center';
                micIcon.className = 'fa-solid fa-microphone-lines text-base';
            } else {
                recognition.stop();
                isListening = false;
                micBtn.className = 'w-11 h-11 rounded-2xl glass flex items-center justify-center text-cyan-400';
                micIcon.className = 'fa-solid fa-microphone text-base';
            }
        }

        // Fotoğraf / UI Taslağı Yükleme
        async function handleImageUpload(e) {
            const file = e.target.files[0];
            if (!file) return;

            appendLog('vision', `📷 Fotoğraf yükleniyor: ${file.name}...`);
            const formData = new FormData();
            formData.append('file', file);
            formData.append('prompt', 'Bu görseldeki arayüzü veya çizimi detaylıca analiz et ve kodunu yaz.');

            try {
                const res = await fetch('/api/upload_image', { method: 'POST', body: formData });
                const json = await res.json();
                appendLog('done', `✔ Analiz Tamamlandı!`);
            } catch (err) {
                appendLog('error', `Yükleme hatası: ${err}`);
            }
        }

        window.onload = connectWS;
    </script>
</body>
</html>
"""
