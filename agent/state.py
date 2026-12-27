"""
PoyrazAI V2 — Agent State Tanımı
LangGraph'ın StateGraph'ı için paylaşılan durum nesnesi.
"""
from typing import Annotated, Any, Dict, List, Optional
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """Ajan döngüsü boyunca taşınan paylaşılan durum."""

    # Mesaj geçmişi — add_messages reducer ile otomatik birleştirme
    messages: Annotated[list, add_messages]

    # Kullanıcının çalışma klasörü
    workspace: str

    # Son araç çağrısının çıktısı (log gösterimi için)
    last_tool_output: str

    # Toplam döngü adımı sayısı (sonsuz döngüyü önler)
    step_count: int

    # Maksimum izin verilen adım sayısı
    max_steps: int

    # Hata mesajı (varsa)
    error: Optional[str]
