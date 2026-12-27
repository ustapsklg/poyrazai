# PoyrazAI V2 - Otonom Ajan Sistemi Yol Haritası (Agentic System Roadmap)

Bu belge, mevcut statik yerel yapay zeka (LocalAI) sistemini, kullanıcının müdahalesine gerek kalmadan arka planda kendi kendine çalışan, hatalarını kendi çözen ve web tabanlı bir arayüzle yönetilen tam otonom bir yapıya (CrewAI veya OpenHands tabanlı) dönüştürmek için oluşturulmuş uygulama planıdır. Diğer yapay zeka asistanlarının süreci anlaması ve kaldığı yerden devam edebilmesi için tasarlanmıştır.

## 🎯 Proje Hedefi
Kullanıcının "Şu klasöre git ve şu işi hallet" komutu verebileceği, yapay zekanın arka planda (terminal komutları çalıştırarak, kod yazarak, hataları düzelterek) işlemi otonom olarak tamamlayacağı bir arayüz ve sistem inşa etmek.

## 📋 Yapılacaklar Listesi (To-Do List)

### Aşama 1: Temizlik ve Hazırlık (Clean Slate)
- [x] Proje kökündeki eski `.bat` ve `.ps1` (kurulum ve başlatma) betiklerinin incelenmesi.
- [x] Kullanılmayacak olan eski araçların, betiklerin ve gereksiz klasörlerin (Örn: eski Ollama/OpenWebUI setup scriptleri) silinmesi veya bir `archive` klasörüne taşınarak ortamın temizlenmesi.
- [x] Projenin yeni bağımlılıklarını yönetecek `requirements.txt` oluşturuldu. (langgraph, langchain-ollama kuruldu)

### Aşama 2: Çekirdek Otonom Sistem Kurulumu (Core Agent Framework)
- [x] **LangGraph** tabanlı gerçek ajan döngüsü seçildi ve entegre edildi (`agent/graph.py`).
- [x] Ollama (yerel) modelleri `langchain-ollama` üzerinden ajana bağlandı.
- [x] 7 araç tanımlandı: dosya okuma/yazma, terminal komutu, web arama, AST harita, /undo (`agent/tools.py`).

### Aşama 3: Kullanıcı Arayüzü Geliştirme (UI/UX)
- [x] **Streamlit** ile tam web arayüzü tasarlandı (`streamlit_app.py`).
- [x] Arayüze "Çalışma Klasörü Seç (Workspace Folder)" modülü eklendi (sidebar).
- [x] Arayüze "Görev Açıklaması (Prompt)" metin kutusu eklendi.
- [x] Ajanın arka planda ne yaptığını gerçek zamanlı gösteren renkli log penceresi eklendi.

### Aşama 4: Entegrasyon ve Test (Integration & Testing)
- [x] Streamlit arayüzü LangGraph ajanına (`agent/graph.py`) doğrudan bağlandı.
- [x] Kullanıcının seçtiği klasör `workspace` parametresi olarak ajana iletiliyor.
- [x] `start_ui.bat` tek tıkla başlatıcı oluşturuldu. Graf derleme ve 7 araç import testi geçti.

## 🛠️ Teknik Gereksinimler
- Python 3.11+
- Agent Framework: OpenHands veya CrewAI
- UI Framework: Streamlit / Gradio / Taipy (Python tabanlı hızlı UI için)
- LLM Provider: Ollama (yerel) veya ilgili API anahtarları.

---
*Not: Bu dosya projenin ilerlemesini takip etmek için güncellenecektir. Görevi devralan yapay zeka, bu listedeki tamamlanan adımlara [x] işareti koyarak ilerlemelidir.*
