"""
PoyrazAI V2 — ReAct-style Agent (Metin Tabanlı Tool Calling)
Native function calling gerektirmez, her yerel LLM ile calisir.
Dongu: Thought -> Action -> Action Input -> Observation -> ... -> Final Answer
"""

import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_ollama import ChatOllama

from agent.tools import TOOLS, TOOL_MAP

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))


# ─────────────────────────────────────────────────────────────────────────────
# Sistem Promptu (ReAct formati)
# ─────────────────────────────────────────────────────────────────────────────

def _build_system_prompt(workspace: str) -> str:
    tool_list = "\n".join(
        f"  - {t.name}: {t.description.splitlines()[0].strip()}"
        for t in TOOLS
    )

    # prompts/system_prompt.md'den yükle
    prompt_path = _PROJECT_ROOT / "prompts" / "system_prompt.md"
    if prompt_path.exists():
        base_prompt = prompt_path.read_text(encoding="utf-8")
    else:
        base_prompt = "Sen PoyrazAI — güçlü, otonom bir yerel AI yazılım mühendisisin."

    return f"""{base_prompt}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
KULLANILABILIR ARAÇLAR (BU OTURUMDA)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{tool_list}

ÇALIŞMA FORMATI (bu formatı kesinlikle kullan):

Thought: [Ne yapacağını açıkla — kısa, net]
Action: [arac_adi]
Action Input: {{"param1": "deger1"}}

Aracın çıktısını gördükten sonra devam et. Görev tamamlandığında:
Thought: [Son değerlendirme]
Final Answer: [Kullanıcıya net, Türkçe, anlaşılır cevap]

KURALLAR:
- Her adımda SADECE BİR araç çağır
- Action Input geçerli JSON olmalı
- workspace parametresini gerektiren araçlarda şu değeri kullan: {workspace}
- todo_write/todo_read araçlarını çok adımlı görevlerde kullan
- Türkçe yanıtla
- Final Answer ile bitir
"""



# ─────────────────────────────────────────────────────────────────────────────
# ReAct Parser
# ─────────────────────────────────────────────────────────────────────────────

def _parse_action(text: str) -> Optional[Dict[str, Any]]:
    """Model ciktisinden Action ve Action Input'u parse eder."""
    action_match = re.search(r"Action:\s*([a-zA-Z_]+)", text)
    if not action_match:
        return None
    tool_name = action_match.group(1).strip()

    # JSON blogu bul (Action Input: {...} veya ```json ... ```)
    args: Dict[str, Any] = {}
    json_match = re.search(
        r"Action Input:\s*(\{.*?\})",
        text,
        re.DOTALL,
    )
    if json_match:
        raw = json_match.group(1).strip()
        try:
            args = json.loads(raw)
        except json.JSONDecodeError:
            # Kismen hatali JSON — duzeltmeye calis
            raw_fixed = re.sub(r"'", '"', raw)
            try:
                args = json.loads(raw_fixed)
            except Exception:
                args = {}

    return {"tool": tool_name, "args": args}


def _extract_thought(text: str) -> str:
    """Modelin 'Thought:' satirini cikarir."""
    m = re.search(r"Thought:\s*(.+?)(?:\n|$)", text)
    return m.group(1).strip() if m else ""


def _extract_final_answer(text: str) -> str:
    """'Final Answer:' kismini cikarir."""
    for marker in ("Final Answer:", "FINAL_ANSWER:"):
        idx = text.find(marker)
        if idx >= 0:
            return text[idx + len(marker):].strip()
    return text.strip()


def _has_final_answer(text: str) -> bool:
    return "Final Answer:" in text or "FINAL_ANSWER:" in text


# ─────────────────────────────────────────────────────────────────────────────
# Ana Stream Fonksiyonu (Streamlit icin)
# ─────────────────────────────────────────────────────────────────────────────

def stream_graph(
    task: str,
    workspace: str = ".",
    model: str | None = None,
    base_url: str | None = None,
    max_steps: int = 15,
) -> Generator[Dict[str, Any], None, None]:
    """
    ReAct ajanini adim adim stream eder.
    Her yield: {"type": str, "content": str, "step": int}

    type degerleri:
      "start"       -- baslangic
      "thought"     -- modelin dusuncesi
      "tool_call"   -- arac cagrisi
      "tool_result" -- arac sonucu
      "answer"      -- final cevap
      "error"       -- hata
    """
    if model is None:
        model = os.getenv("POYRAZAI_BRAIN_MODEL", "poyrazai:latest")
    if base_url is None:
        base_url = os.getenv("POYRAZAI_BASE_URL", "http://localhost:11434")
    llm = ChatOllama(
        model=model,
        base_url=base_url,
        temperature=0.1,
    )

    system_msg = SystemMessage(content=_build_system_prompt(workspace))
    messages: List = [system_msg, HumanMessage(content=task)]

    yield {
        "type": "start",
        "content": f"Gorev baslatildi — model: {model}, max adim: {max_steps}",
        "step": 0,
    }

    for step in range(1, max_steps + 1):
        # LLM'i cagir
        try:
            response: AIMessage = llm.invoke(messages)
        except Exception as e:
            yield {"type": "error", "content": f"LLM hatasi: {e}", "step": step}
            return

        text = response.content if isinstance(response.content, str) else ""

        # Thought'u goster
        thought = _extract_thought(text)
        if thought:
            yield {"type": "thought", "content": f"Dusunce: {thought}", "step": step}

        # Final Answer mi?
        if _has_final_answer(text):
            answer = _extract_final_answer(text)
            yield {"type": "answer", "content": answer, "step": step}
            return

        # Action parse et
        action = _parse_action(text)
        if not action:
            # Arac cagrisi yok ve Final Answer da yok — direkt cevap
            if text.strip():
                yield {"type": "answer", "content": text.strip(), "step": step}
            else:
                yield {"type": "error", "content": "Model bos yanit dondu.", "step": step}
            return

        tool_name = action["tool"]
        tool_args = action["args"]

        # Araci goster
        args_str = json.dumps(tool_args, ensure_ascii=False)
        yield {
            "type": "tool_call",
            "content": f"`{tool_name}` cagiriliyor\n```json\n{args_str}\n```",
            "step": step,
        }

        # Araci calistir
        tool_fn = TOOL_MAP.get(tool_name)
        if tool_fn is None:
            observation = f"HATA: '{tool_name}' adli arac bulunamadi. Gecerli araclar: {list(TOOL_MAP.keys())}"
        else:
            # workspace parametresini ekle (arac destekliyorsa)
            import inspect
            sig = inspect.signature(tool_fn.func if hasattr(tool_fn, 'func') else tool_fn)
            if "workspace" in sig.parameters and "workspace" not in tool_args:
                tool_args["workspace"] = workspace
            try:
                observation = tool_fn.invoke(tool_args)
            except Exception as e:
                observation = f"Arac hatasi: {e}"

        # Sonucu goster (cok uzunsa kirp)
        obs_display = observation if len(observation) <= 1500 else observation[:1500] + "\n...(ciktı kırpıldı)"
        yield {
            "type": "tool_result",
            "content": obs_display,
            "step": step,
        }

        # Konusma gecmisine ekle
        messages.append(AIMessage(content=text))
        messages.append(HumanMessage(content=f"Observation: {observation}"))

    # Max adim asimdi
    yield {
        "type": "error",
        "content": f"Maksimum adim sayisina ulasildi ({max_steps}). Lutfen daha dar bir gorev tanimlayin.",
        "step": max_steps,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Geriye donuk uyumluluk (eski build_graph cagrilarini kirma)
# ─────────────────────────────────────────────────────────────────────────────

def build_graph(**kwargs):
    """Eski cagrilarla uyumluluk icin — artik kullanilmiyor."""
    raise NotImplementedError(
        "build_graph() kaldirildi. Dogrudan stream_graph() kullanin."
    )
