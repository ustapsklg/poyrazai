"""
PoyrazAI V2 — Streamlit Web Arayüzü
Workspace seçici + görev promptu + canlı log penceresi + /undo
"""

import os
import sys
import threading
import queue
import time
from pathlib import Path

import streamlit as st

# Proje kök dizinini path'e ekle
_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

# ─────────────────────────────────────────────────────────────────────────────
# Sayfa Yapılandırması
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="PoyrazAI V2",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────────────────
# Özel CSS (Karanlık tema + glassmorphism)
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    /* Ana arka plan */
    .stApp { background: #0b0f19; }
    
    /* Sidebar */
    [data-testid="stSidebar"] { background: #111827; border-right: 1px solid #1f2937; }
    
    /* Log kutusu */
    .log-container {
        background: #0f172a;
        border: 1px solid #1e3a5f;
        border-radius: 12px;
        padding: 16px;
        font-family: 'JetBrains Mono', 'Consolas', monospace;
        font-size: 13px;
        height: 480px;
        overflow-y: auto;
        line-height: 1.6;
    }
    
    /* Log satır renkleri */
    .log-start    { color: #06b6d4; }
    .log-tool     { color: #a78bfa; }
    .log-result   { color: #6ee7b7; }
    .log-think    { color: #f3f4f6; }
    .log-done     { color: #34d399; font-weight: bold; }
    .log-error    { color: #f87171; font-weight: bold; }
    
    /* Gönder butonu */
    .stButton > button {
        background: linear-gradient(135deg, #0891b2, #2563eb);
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
        padding: 0.5rem 2rem;
        width: 100%;
    }
    .stButton > button:hover { opacity: 0.9; }

    /* Başlık */
    h1 { color: #06b6d4 !important; }
    
    /* Step badge */
    .step-badge {
        display: inline-block;
        background: #1e3a5f;
        color: #60a5fa;
        border-radius: 4px;
        padding: 1px 6px;
        font-size: 11px;
        margin-right: 6px;
    }

    /* Todo paneli */
    .todo-container {
        background: #0f172a;
        border: 1px solid #1e3a5f;
        border-radius: 10px;
        padding: 12px 14px;
        margin-top: 4px;
    }
    .todo-item {
        display: flex;
        align-items: flex-start;
        gap: 8px;
        padding: 5px 0;
        font-size: 12.5px;
        border-bottom: 1px solid #1f2937;
        line-height: 1.4;
    }
    .todo-item:last-child { border-bottom: none; }
    .todo-completed { color: #34d399; }
    .todo-in_progress { color: #fbbf24; }
    .todo-pending { color: #6b7280; }
    .todo-icon { flex-shrink: 0; width: 16px; }
    .todo-progress-bar {
        background: #1f2937;
        border-radius: 999px;
        height: 6px;
        margin: 8px 0 4px 0;
        overflow: hidden;
    }
    .todo-progress-fill {
        height: 100%;
        border-radius: 999px;
        background: linear-gradient(90deg, #0891b2, #2563eb);
        transition: width 0.4s ease;
    }
    .todo-summary {
        font-size: 11px;
        color: #4b5563;
        margin-top: 4px;
    }
</style>
""", unsafe_allow_html=True)



# ─────────────────────────────────────────────────────────────────────────────
# Session State Başlatma
# ─────────────────────────────────────────────────────────────────────────────
if "log_entries" not in st.session_state:
    st.session_state.log_entries = []

if "is_running" not in st.session_state:
    st.session_state.is_running = False

if "task_history" not in st.session_state:
    st.session_state.task_history = []


# ─────────────────────────────────────────────────────────────────────────────
# Todo Paneli Render (sidebar için)
# ─────────────────────────────────────────────────────────────────────────────

def render_todo_panel(workspace: Path) -> str:
    """Workspace'deki .poyraz_todo.md dosyasını okuyup HTML olarak döner."""
    todo_file = workspace / ".poyraz_todo.md"
    if not todo_file.exists():
        return ""

    try:
        content = todo_file.read_text(encoding="utf-8")
    except Exception:
        return ""

    lines = content.splitlines()
    items = []
    for line in lines:
        line = line.strip()
        if not line.startswith("- "):
            continue
        # İkon ve durumu belirle
        if line.startswith("- ✅"):
            status = "completed"
            icon = "✅"
        elif line.startswith("- 🔄"):
            status = "in_progress"
            icon = "🔄"
        else:
            status = "pending"
            icon = "⬜"

        # İkon ve metni ayır
        text = line[2:].replace("✅", "").replace("🔄", "").replace("⬜", "").strip()
        # **[id]** formatını temizle
        import re
        text = re.sub(r"\*\*\[\d+\]\*\*\s*", "", text)
        items.append((icon, status, text))

    if not items:
        return ""

    total = len(items)
    done  = sum(1 for _, s, _ in items if s == "completed")
    pct   = int(done / total * 100) if total > 0 else 0

    rows_html = ""
    for icon, status, text in items:
        rows_html += (
            f'<div class="todo-item">'
            f'<span class="todo-icon">{icon}</span>'
            f'<span class="todo-{status}">{text}</span>'
            f'</div>'
        )

    html = (
        f'<div class="todo-container">'
        f'{rows_html}'
        f'<div class="todo-progress-bar">'
        f'<div class="todo-progress-fill" style="width:{pct}%"></div>'
        f'</div>'
        f'<div class="todo-summary">{done}/{total} tamamlandı'
        + (f' — {sum(1 for _,s,_ in items if s=="in_progress")} devam ediyor' if any(s=="in_progress" for _,s,_ in items) else '')
        + f'</div>'
        f'</div>'
    )
    return html


# ─────────────────────────────────────────────────────────────────────────────
# Sidebar — Ayarlar
# ─────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ⚡ PoyrazAI V2")
    st.markdown("*Otonom Yerel Kodlama Ajanı*")
    st.divider()

    # Workspace Seçici
    st.markdown("### 📁 Çalışma Dizini")
    workspace_input = st.text_input(
        "Klasör yolu",
        value=str(_ROOT),
        placeholder="C:\\path\\to\\your\\project",
        label_visibility="collapsed",
    )
    workspace = Path(workspace_input).resolve() if workspace_input else _ROOT

    if not workspace.exists():
        st.error("❌ Klasör bulunamadı!")
    else:
        st.success(f"✔ `{workspace.name}`")

    st.divider()

    # ── Todo Paneli ──────────────────────────────────────────────────────────
    todo_html = render_todo_panel(workspace)
    if todo_html:
        st.markdown("### 📋 Görev İlerlemesi")
        st.markdown(todo_html, unsafe_allow_html=True)
        st.divider()

    # Model Ayarları
    st.markdown("### 🧠 Model Ayarları")
    brain_model = st.text_input(
        "Brain Modeli",
        value=os.getenv("POYRAZAI_BRAIN_MODEL", "poyrazai:latest"),
        help="Ollama'daki model adı (ollama list ile görebilirsin)",
    )
    base_url = st.text_input(
        "Ollama URL",
        value=os.getenv("POYRAZAI_BASE_URL", "http://localhost:11434"),
    )
    max_steps = st.slider(
        "Maksimum Adım",
        min_value=3,
        max_value=30,
        value=15,
        help="Ajanın kaç araç çağrısı yapabileceği üst limiti",
    )

    st.divider()

    # Undo Butonu
    st.markdown("### ↩️ Geri Alma")
    if st.button("⏪ Son Değişikliği Geri Al", use_container_width=True):
        try:
            from poyraz_cli.snapshot import SnapshotManager
            snap_mgr = SnapshotManager(workspace)
            ok, msg = snap_mgr.undo()
            if ok:
                st.success(f"✔ {msg}")
            else:
                st.warning(f"⚠️ {msg}")
        except Exception as e:
            st.error(f"Hata: {e}")

    st.divider()

    # Görev Geçmişi
    if st.session_state.task_history:
        st.markdown("### 📜 Son Görevler")
        for i, t in enumerate(reversed(st.session_state.task_history[-5:])):
            st.markdown(f"`{i+1}.` {t[:60]}{'...' if len(t) > 60 else ''}")


# ─────────────────────────────────────────────────────────────────────────────
# Ana Panel
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("# ⚡ PoyrazAI V2 — Otonom Ajan")
st.markdown("Görevi tanımla, ajan araçları kullanarak adım adım tamamlasın.")

col1, col2 = st.columns([4, 1])
with col1:
    task = st.text_area(
        "Görev Açıklaması",
        placeholder=(
            "Örn: Bu projedeki tüm Python dosyalarını listele, "
            "her birinin kaç satır olduğunu söyle ve bir özet rapor yaz."
        ),
        height=120,
        label_visibility="visible",
    )

with col2:
    st.markdown("<br><br>", unsafe_allow_html=True)
    run_btn = st.button(
        "▶ Çalıştır",
        disabled=st.session_state.is_running or not task.strip(),
        use_container_width=True,
    )
    clear_btn = st.button("🗑 Temizle", use_container_width=True)

if clear_btn:
    st.session_state.log_entries = []
    st.rerun()


# ─────────────────────────────────────────────────────────────────────────────
# Log Penceresi
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("### 📟 Canlı İşlem Logu")
log_placeholder = st.empty()


def render_log(entries: list) -> str:
    """Log girdilerini renkli HTML'e dönüştürür."""
    if not entries:
        return '<div class="log-container"><span style="color:#4b5563;">Henüz bir görev çalıştırılmadı...</span></div>'

    lines = []
    for entry in entries:
        t = entry.get("type", "think")
        step = entry.get("step", 0)
        content = entry.get("content", "")

        # Markdown-benzeri kod bloklarını basit şekilde işle
        content_html = (
            content
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("\n", "<br>")
            .replace("**", "<b>", 1)
            .replace("**", "</b>", 1)
        )

        step_badge = f'<span class="step-badge">#{step}</span>' if step > 0 else ""

        css_class = {
            "start":       "log-start",
            "tool_call":   "log-tool",
            "tool_result": "log-result",
            "thinking":    "log-think",
            "thought":     "log-think",
            "answer":      "log-done",
            "done":        "log-done",
            "error":       "log-error",
            "todo_result": "log-tool",
        }.get(t, "log-think")

        lines.append(f'<div class="{css_class}">{step_badge}{content_html}</div>')

    html = '<div class="log-container">' + "".join(lines) + "</div>"
    return html


log_placeholder.markdown(render_log(st.session_state.log_entries), unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Ajan Çalıştırma
# ─────────────────────────────────────────────────────────────────────────────
def run_agent_in_thread(task: str, workspace: str, model: str, base_url: str, max_steps: int, result_queue: queue.Queue):
    """Ajanı arka plan thread'inde çalıştırır ve olayları kuyruğa koyar."""
    try:
        from agent.graph import stream_graph
        for event in stream_graph(
            task=task,
            workspace=workspace,
            model=model,
            base_url=base_url,
            max_steps=max_steps,
        ):
            result_queue.put(event)
    except Exception as e:
        result_queue.put({"type": "error", "content": f"Thread hatasi: {e}", "step": 0})
    finally:
        result_queue.put(None)  # Bitiş sinyali


if run_btn and task.strip() and not st.session_state.is_running:
    st.session_state.is_running = True
    st.session_state.log_entries = []
    st.session_state.task_history.append(task.strip())

    event_queue: queue.Queue = queue.Queue()

    thread = threading.Thread(
        target=run_agent_in_thread,
        args=(task.strip(), str(workspace), brain_model, base_url, max_steps, event_queue),
        daemon=True,
    )
    thread.start()

    # Kuyruğu dinle ve logu güncelle
    while True:
        try:
            event = event_queue.get(timeout=120)
        except queue.Empty:
            st.session_state.log_entries.append({
                "type": "error",
                "content": "Zaman asimi - ajan 120 saniye icinde yanit vermedi.",
                "step": 0,
            })
            break

        if event is None:
            break

        st.session_state.log_entries.append(event)
        log_placeholder.markdown(render_log(st.session_state.log_entries), unsafe_allow_html=True)

        # "answer", "done" veya "error" gelince dur
        if event.get("type") in ("done", "error", "answer"):
            time.sleep(0.5)
            break

    st.session_state.is_running = False
    st.rerun()


# ─────────────────────────────────────────────────────────────────────────────
# Alt Bilgi
# ─────────────────────────────────────────────────────────────────────────────
st.divider()
st.markdown(
    '<div style="text-align:center; color:#4b5563; font-size:12px;">'
    "PoyrazAI V2 — LangGraph + Ollama + Streamlit &nbsp;|&nbsp; "
    "Tüm işlemler yerel bilgisayarında çalışır."
    "</div>",
    unsafe_allow_html=True,
)
