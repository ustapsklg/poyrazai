# PoyrazAI — Yerel Kodlama Asistanı Proje Raporu ve Dokümantasyonu (v3.5)

Bu belge, **Google Antigravity & Claude Code benzeri otonom çalışan, limitsiz, gizli ve kişiselleştirilmiş yerel yapay zeka kodlama asistanı (PoyrazAI & Poyraz-CLI v3.5)** projesinin tüm kurulum, mimari, donanım optimizasyonu, saf terminal (TUI) ajanı, AST Repo Haritalama, RAG, Görsel/Sesli Kodlama ve otonom döngü detaylarını içerir.

---

## 1. Donanım & Performans Analizi

| Bileşen | Özellik | Rol / Etki |
|---|---|---|
| **Ekran Kartı (GPU)** | AMD Radeon RX 7800 XT (**16GB GDDR6**) | Modelin tüm katmanları GPU VRAM'e yüklendi |
| **İşlemci (CPU)** | AMD Ryzen 5 7600 (6C / 12T) | Arka plan embedding ve sistem yönetimi |
| **Inference Motoru** | Ollama Windows (`v0.32.14`) / vLLM WSL2 | GPU hızlandırmalı yerel LLM sunucusu |
| **Temel Model (Brain)** | `poyrazai:latest` (Qwen 2.5 Coder 14B) | Mimari analiz, planlama, 64k Context |
| **Hızlı Model (Editor)** | `qwen2.5-coder:7b` (4.7 GB) | Hızlı kod yazımı, SEARCH/REPLACE diff (70+ tok/s) |
| **Reasoning Model** | `deepseek-r1:latest` (9.5 GB) | Derin düşünce zincirleri (`<think>...</think>`) |
| **Dil / Genel Model** | `glm4:latest` (6.3 GB) | Türkçe ve genel sohbet |
| **Embedding Model** | `nomic-embed-text` (274 MB) | RAG yerel kod vektörleme |

### ⚡ Canlı Benchmark Sonuçları
* **Üretim Hızı:** **`40.72 tokens/s`** (14B Brain) / **`70+ tokens/s`** (7B Editor) 🔥
* **Context Window:** **65,536 Token (64k)** (Büyük kod tabanlarını tek seferde analiz edebilir)
* **VRAM Kullanımı:** ~10.5 GB (16GB kapasitenin içinde rahatça çalışır, sıfır sistem RAM taşması)

---

## 2. Poyraz-CLI v3.5 Saf Terminal Mimarisi

Hiçbir web arayüzü, tarayıcı veya VS Code eklentisi olmadan **doğrudan terminalde (CMD / PowerShell)** yaşayan otonom ajan:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           POYRAZ-CLI v3.5 MİMARİSİ                              │
├──────────────────────┬──────────────────────────────────────────────────────────┤
│   SAF TERMİNAL (TUI) │  Rich + Prompt-Toolkit ile Gözlemlenebilir CLI           │
│                      │  - Canlı <thinking> Düşünce Akışı                        │
│                      │  - Renkli SEARCH/REPLACE Diff Önizleme                   │
│                      │  - @dosya & /komut Akıllı Otomatik Tamamlama             │
├──────────────────────┼──────────────────────────────────────────────────────────┤
│   GÖLGE SNAPSHOT     │  - Her diff öncesi otomatik anlık yedek (.poyraz_snapshots)│
│   & /undo ROLLBACK   │  - /undo komutu ile tek tıkla eski stabil koda geri dönüş│
├──────────────────────┼──────────────────────────────────────────────────────────┤
│   CANLI DİZİN (/cd)  │  - /cd <yol> ile terminali kapatmadan proje değiştirme   │
│   & PROJE KURALLARI  │  - .poyrazrules / POYRAZ.md kural enjeksiyonu (/rules)   │
├──────────────────────┼──────────────────────────────────────────────────────────┤
│   MULTIMODAL VISION  │  - /image <dosya> [istek] ile UI taslaklarını ve şemaları│
│   & SESLİ KODLAMA    │    doğrudan koda dönüştürme                              │
│                      │  - /voice ile mikrofonu açıp sesli Türkçe komut dinleme  │
├──────────────────────┼──────────────────────────────────────────────────────────┤
│   SKILLS & MCP       │  - /skill (add-tests, game-ui, arduino-pinout vb. makrolar│
│                      │  - /mcp ile Model Context Protocol sunucu bağlantısı     │
├──────────────────────┼──────────────────────────────────────────────────────────┤
│   AST REPO MAP       │  Python `ast` + Multi-Language Regex Ayrıştırıcı         │
│   (Kod Ağacı)        │  - Sadece Class, Method, Function İmzalarını Haritalar   │
│                      │  - Ham metin yerine 1024-2048 Tokenlik Kompakt Özet Sunar│
├──────────────────────┼──────────────────────────────────────────────────────────┤
│   ÇİFT MODEL AYRIMI  │  • Mimar (Architect): Qwen 14B / DeepSeek-R1 (Planlama)  │
│   (Architect/Editor) │  • Kodlayıcı (Editor): Qwen 7B (SEARCH/REPLACE Diff)     │
├──────────────────────┼──────────────────────────────────────────────────────────┤
│   GÖZLEMLENEBİLİR    │  [İstek] ➔ [AST Haritası] ➔ [Architect Planı]            │
│   SANDBOX DÖNGÜSÜ    │      ➔ [Editor Diff Yazımı] ➔ [Sentaks / Test Kontrolü]  │
│                      │      └── (Hata Varsa?) ➔ [Otonom Self-Correction]        │
└──────────────────────┴──────────────────────────────────────────────────────────┘
```

---

## 3. Dizin Yapısı & Dosya Haritası

```
<project-root>\
├── poyraz_cli\                     # 🌟 Saf Terminal Otonom Ajan Paketi
│   ├── __init__.py
│   ├── main.py                     # Rich TUI interaktif terminal arayüzü (v3.5)
│   ├── completer.py                # @dosya ve /komut akıllı tamamlayıcı
│   ├── snapshot.py                 # Gölge yedekleme ve /undo motoru
│   ├── rules.py                    # .poyrazrules proje kuralları yöneticisi
│   ├── skills.py                   # Özel yetenekler ve makrolar yöneticisi
│   ├── mcp_manager.py              # MCP sunucu ve araç yöneticisi
│   ├── vision.py                   # Multimodal Görsel Analiz (Image-to-Code)
│   ├── voice.py                    # Sesli Kodlama (Speech-to-Text)
│   ├── repo_map.py                 # AST kod ağacı ve imza çıkarıcı
│   ├── agent.py                    # 5 Aşamalı otonom durum makinesi
│   ├── llm.py                      # Ollama ve vLLM streaming API istemcisi
│   ├── diff_applier.py             # SEARCH/REPLACE diff ayrıştırıcı
│   ├── sandbox.py                  # Pyflakes sentaks ve test doğrulama motoru
│   └── web_search.py               # Gömülü DuckDuckGo arama ve URL okuyucu
├── poyraz.bat                      # 🚀 Tek kelimelik başlatıcı ("poyraz")
├── PoyrazAI_Terminal_Modu.bat      # Aider tabanlı alternatif terminal başlatıcısı
├── models\                         # Modelfile tanımları
├── prompts\                        # Claude Code seviyesi sistem promptu
├── mcp\                            # MCP sunucuları (VS Code Cline için)
├── rag\                            # ChromaDB vektör tabanı ve RAG araçları
├── docs\                           # vLLM WSL2 ROCm kurulum dokümanları
├── PoyrazAI_Baslat.bat             # WebUI & Ollama servis başlatıcısı
└── PoyrazAI_Durdur.bat             # VRAM sıfırlayıp servisleri kapatan script
```

---

## 4. Poyraz-CLI v3.5 Kullanım Kılavuzu

Terminalde `poyraz` yazdığınızda doğrudan aktif olan komutlar:

| Komut | Kullanım Amacı |
|---|---|
| `/undo` | En son kod değişikliğini anında geri alır (Snapshot Rollback) |
| `/cd <yol>` | Çalışma dizinini terminali kapatmadan anında değiştirir |
| `/rules [init]` | Proje kural dosyasını (.poyrazrules) görüntüler veya oluşturur |
| `@dosya.py` | Prompt yazarken @ yazarak ilgili dosyayı bağlama ekler |
| `/image <yol>` | UI/UX taslağını veya ekran görüntüsünü analiz edip kodlar |
| `/voice` | Mikrofonu açar ve konuşulan Türkçe komutları dinler |
| `/skill list/run` | Özel tanımlanmış yetenek makrolarını çalıştırır |
| `/mcp` | Model Context Protocol sunucularını listeler |
| `/map` | Projenin AST sınıf ve fonksiyon haritasını gösterir |
| `/search <soru>` | DuckDuckGo ile internette araştırma yapar |
| `/fetch <url>` | Web sayfasını okur ve özetler |
| `/test <komut>` | Otonom doğrulama için test komutu ayarlar (örn: `/test pytest`) |
