"""
PoyrazAI CLI — Terminal Kullanıcı Arayüzü (TUI v4.0 Premium)
Claude Code & Antigravity seviyesinde %100 yerel otonom kodlama arayüzü.
Yeni Özellik: Aynı Yerel Wi-Fi Ağındaki Telefondan Canlı Yönetim (QR Kod & Mobil Hub)
"""

import sys
import os
import io
import time
import argparse
from pathlib import Path

# Windows console encoding fix
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.markdown import Markdown
from rich.table import Table
from rich.text import Text
from rich.columns import Columns
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
import qrcode

from poyraz_cli.agent import PoyrazAgent, AgentEvent
from poyraz_cli.completer import PoyrazCompleter
from poyraz_cli.llm import LLMClient
from poyraz_cli.mcp_manager import MCPManager
from poyraz_cli.repo_map import RepoMap
from poyraz_cli.rules import RuleManager
from poyraz_cli.server import WebRemoteHub, get_local_ip
from poyraz_cli.skills import SkillManager
from poyraz_cli.vision import VisionEngine
from poyraz_cli.voice import VoiceEngine
from poyraz_cli.web_search import search_web, fetch_url


console = Console()


def get_qr_ascii(url: str) -> str:
    """URL için terminale uygun ASCII QR Kod üretir."""
    qr = qrcode.QRCode(border=1)
    qr.add_data(url)
    f = io.StringIO()
    qr.print_ascii(out=f, invert=True)
    return f.getvalue().strip()


def print_banner(brain: str, editor: str, project_dir: Path, mobile_url: str):
    """Canlı PoyrazAI v4.0 Premium Başlık Paneli ve QR Kod."""
    banner_text = Text()
    banner_text.append("⚡ POYRAZ-CLI v4.0 PREMIUM", style="bold cyan")
    banner_text.append(" — Otonom Yerel Kodlama Ajanı\n", style="bold white")
    banner_text.append("═" * 58 + "\n", style="dim cyan")
    banner_text.append("🧠 Brain (Mimar): ", style="bold magenta")
    banner_text.append(f"{brain}   ", style="white")
    banner_text.append("⚡ Editor (Hızlı): ", style="bold green")
    banner_text.append(f"{editor}\n", style="white")
    banner_text.append("📁 Proje Dizini: ", style="bold yellow")
    banner_text.append(f"{project_dir.resolve()}\n", style="white")
    banner_text.append("📱 Mobil Web Hub: ", style="bold cyan")
    banner_text.append(f"{mobile_url} ", style="bold underline white")
    banner_text.append("(Aynı Wi-Fi'daki telefondan aç)\n", style="dim white")
    banner_text.append("💡 Komutlar: /undo, /cd <yol>, /rules, /image, /voice, /qr, /skill, /help", style="dim white")

    # QR Kod Metni
    qr_str = get_qr_ascii(mobile_url)
    qr_panel = Panel(Text(qr_str, style="cyan"), title="📲 Telefondan Tara", border_style="cyan", padding=(0, 1))
    info_panel = Panel(banner_text, title="🚀 Sistem Durumu", border_style="cyan", padding=(1, 2))

    console.print(Columns([info_panel, qr_panel], expand=True))


def print_help():
    """Yardım tablosunu gösterir."""
    table = Table(title="Poyraz-CLI v4.0 Premium Komut Rehberi", border_style="cyan")
    table.add_column("Komut", style="bold yellow", width=22)
    table.add_column("Açıklama", style="white")

    table.add_row("/undo", "En son yapılan kod değişikliğini anında geri alır (Snapshot Rollback)")
    table.add_row("/cd <yol>", "Aktif proje çalışma dizinini değiştirir")
    table.add_row("/rules [init]", "Projeye özel kuralları (.poyrazrules) görüntüler veya şablon oluşturur")
    table.add_row("/qr / /remote", "Mobil kontrol merkezi QR kodunu ve Wi-Fi adresini ekrana basar")
    table.add_row("/image <resim> [istek]", "Görseli/UI taslağını analiz eder ve koda dönüştürür (Vision)")
    table.add_row("/voice", "Mikrofonu açıp sesli komut dinler (Jarvis sesli kodlama modu)")
    table.add_row("/skill list / run <ad>", "Özel yetenekleri/makroları listeler veya çalıştırır")
    table.add_row("/mcp", "MCP sunucularını listeler ve yapılandırmasını gösterir")
    table.add_row("/map", "Projenin AST kod mimari haritasını çıkarır")
    table.add_row("/search <sorgu>", "DuckDuckGo üzerinden internette araştırma yapar")
    table.add_row("/fetch <url>", "Bir web sayfasının içeriğini okur ve özetler")
    table.add_row("/test <komut>", "Otonom doğrulama için test komutunu ayarlar (örn: pytest)")
    table.add_row("/model", "Kullanılan Brain ve Editor modellerini görüntüler")
    table.add_row("/clear", "Terminal ekranını temizler")
    table.add_row("/exit / /quit", "Uygulamadan çıkar")
    console.print(table)


def main():
    parser = argparse.ArgumentParser(description="PoyrazAI Autonomous CLI")
    parser.add_argument("project_dir", nargs="?", default=".", help="Çalışma dizini")
    parser.add_argument("--brain", default=os.getenv("POYRAZAI_BRAIN_MODEL", "poyrazai:latest"), help="Brain / Mimar modeli")
    parser.add_argument("--editor", default=os.getenv("POYRAZAI_EDITOR_MODEL", "qwen2.5-coder:7b"), help="Editor / Hızlı kodlama modeli")
    parser.add_argument("--backend", default=os.getenv("POYRAZAI_BACKEND", "ollama"), choices=["ollama", "vllm"], help="LLM motoru")
    parser.add_argument("--base-url", default=os.getenv("POYRAZAI_BASE_URL", "http://localhost:11434"), help="API sunucu adresi")
    parser.add_argument("--test-cmd", default=os.getenv("POYRAZAI_TEST_CMD", ""), help="Doğrulama test komutu")
    parser.add_argument("--port", type=int, default=int(os.getenv("POYRAZAI_MOBILE_PORT", "7860")), help="Mobil Web Hub portu")
    args = parser.parse_args()

    project_dir = Path(args.project_dir).resolve()
    llm = LLMClient(base_url=args.base_url, backend=args.backend)

    if not llm.is_available():
        console.print(f"[bold red]HATA:[/bold red] {args.backend.upper()} sunucusuna bağlanılamadı ({args.base_url}).")
        console.print("[yellow]İpucu: PoyrazAI_Baslat.bat dosyasını çalıştırdığınızdan emin olun.[/yellow]")
        sys.exit(1)

    agent = PoyrazAgent(
        project_dir=project_dir,
        brain_model=args.brain,
        editor_model=args.editor,
        llm_client=llm,
        test_command=args.test_cmd,
    )

    # Mobil Web Hub Sunucusunu Başlat
    mobile_hub = WebRemoteHub(agent_instance=agent, port=args.port)
    mobile_hub.start_background()
    mobile_url = f"http://{mobile_hub.local_ip}:{args.port}"

    completer = PoyrazCompleter(project_dir)
    skill_mgr = SkillManager(project_dir)
    mcp_mgr = MCPManager(project_dir)
    vision_engine = VisionEngine(base_url=args.base_url)
    voice_engine = VoiceEngine()

    print_banner(agent.brain_model, agent.editor_model, project_dir, mobile_url)

    history_file = Path.home() / ".poyraz_cli_history"
    session = PromptSession(history=FileHistory(str(history_file)), completer=completer)

    while True:
        try:
            console.print()
            user_input = session.prompt("poyraz-ai > ").strip()

            if not user_input:
                continue

            # ── Temel Çıkış / Yardım / Ekran ────────────────────
            if user_input.lower() in {"/exit", "/quit", "exit", "quit"}:
                console.print("[bold cyan]PoyrazAI kapatılıyor. İyi kodlamalar![/bold cyan]")
                break

            elif user_input.lower() == "/help":
                print_help()
                continue

            elif user_input.lower() == "/clear":
                console.clear()
                print_banner(agent.brain_model, agent.editor_model, agent.project_dir, mobile_url)
                continue

            elif user_input.lower() in {"/qr", "/remote"}:
                qr_str = get_qr_ascii(mobile_url)
                console.print(Panel(Text(qr_str, style="cyan"), title=f"📱 Mobil Hub: {mobile_url}", border_style="cyan"))
                continue

            # ── 1. /undo (Geri Alma) ────────────────────────────
            elif user_input.lower() == "/undo":
                ok, msg = agent.undo()
                console.print(f"[{'bold green' if ok else 'bold red'}]{'⏪ ' if ok else '✖ '}{msg}[/]")
                continue

            # ── 2. /cd (Dizin Değiştirme) ───────────────────────
            elif user_input.startswith("/cd "):
                new_path_str = user_input[4:].strip().strip('"')
                new_path = Path(new_path_str).resolve()
                if new_path.exists() and new_path.is_dir():
                    agent.set_project_dir(new_path)
                    completer.set_project_dir(new_path)
                    skill_mgr = SkillManager(new_path)
                    console.print(f"[bold green]✔ Çalışma dizini değiştirildi:[/bold green] {new_path}")
                else:
                    console.print(f"[bold red]HATA:[/bold red] Klasör bulunamadı: {new_path_str}")
                continue

            # ── 3. /rules (Proje Kuralları) ─────────────────────
            elif user_input.startswith("/rules"):
                sub = user_input[6:].strip()
                if sub == "init":
                    rf = agent.rule_mgr.init_rules()
                    console.print(f"[bold green]✔ .poyrazrules dosyası oluşturuldu:[/bold green] {rf}")
                else:
                    rules = agent.rule_mgr.get_rules()
                    if rules:
                        console.print(Panel(rules, title="Aktif Proje Kuralları", border_style="yellow"))
                    else:
                        console.print("[dim yellow]Projeye ait özel kural bulunamadı. Oluşturmak için: /rules init[/dim yellow]")
                continue

            # ── 4. /image (Vision / Image-to-Code) ───────────────
            elif user_input.startswith("/image "):
                parts = user_input[7:].strip().split(maxsplit=1)
                img_path = Path(parts[0].strip('"'))
                prompt = parts[1] if len(parts) > 1 else "Bu görseldeki UI arayüzünü veya çizimi analiz et ve çalışan kodunu yaz."
                console.print(f"[magenta]👁️ Görsel analiz ediliyor ({img_path.name})...[/magenta]")
                res = vision_engine.analyze_image(img_path, prompt=prompt)
                console.print(Panel(Markdown(res), title=f"Vision Analizi: {img_path.name}", border_style="magenta"))
                continue

            # ── 5. /voice (Sesli Kodlama - Jarvis Modu) ──────────
            elif user_input.lower() == "/voice":
                if not voice_engine.is_available():
                    console.print("[bold red]Ses modülü hazır değil. Kurulum için: pip install SpeechRecognition[/bold red]")
                    continue
                ok, text = voice_engine.listen(duration_limit=10)
                if ok:
                    console.print(f"[bold green]🎙️ Algılanan Komut:[/bold green] \"{text}\"")
                    user_input = text
                else:
                    console.print(f"[yellow]⚠️ {text}[/yellow]")
                    continue

            # ── 6. /skill (Yetenek Yönetimi) ────────────────────
            elif user_input.startswith("/skill"):
                sub_parts = user_input[6:].strip().split(maxsplit=2)
                sub_cmd = sub_parts[0] if sub_parts else "list"

                if sub_cmd == "list":
                    skills = skill_mgr.list_skills()
                    table = Table(title="Kayıtlı PoyrazAI Yetenekleri (Skills)", border_style="green")
                    table.add_column("Yetenek Adı", style="bold yellow")
                    table.add_column("Açıklama", style="white")
                    for s in skills:
                        table.add_row(s["name"], s["description"])
                    console.print(table)
                    continue

                elif sub_cmd == "run" and len(sub_parts) > 1:
                    skill_name = sub_parts[1]
                    skill = skill_mgr.get_skill(skill_name)
                    if not skill:
                        console.print(f"[bold red]Yetenek bulunamadı:[/bold red] {skill_name}")
                        continue
                    extra = sub_parts[2] if len(sub_parts) > 2 else ""
                    console.print(f"[bold cyan]⚡ Yetenek Çalıştırılıyor:[/bold cyan] {skill['name']} ({skill['description']})")
                    user_input = f"{skill['prompt']} {extra}"

                elif sub_cmd == "add" and len(sub_parts) > 2:
                    name = sub_parts[1]
                    prompt = sub_parts[2]
                    skill_mgr.add_skill(name, name, prompt)
                    console.print(f"[bold green]✔ Yeni yetenek eklendi:[/bold green] {name}")
                    continue

            # ── 7. /mcp (Model Context Protocol) ────────────────
            elif user_input.startswith("/mcp"):
                servers = mcp_mgr.list_servers()
                table = Table(title="Bağlı MCP Sunucuları", border_style="blue")
                table.add_column("Sunucu", style="bold cyan")
                table.add_column("Komut", style="white")
                table.add_column("Durum", style="green")
                for s_name, s_data in servers.items():
                    cmd_str = f"{s_data.get('command', '')} {' '.join(s_data.get('args', []))}"
                    status = "Devre Dışı" if s_data.get("disabled") else "Aktif"
                    table.add_row(s_name, cmd_str[:60], status)
                console.print(table)
                continue

            # ── 8. /map (AST Kod Haritası) ──────────────────────
            elif user_input.lower() == "/map":
                console.print("[dim]AST Repo Haritası çıkarılıyor...[/dim]")
                rmap = RepoMap(agent.project_dir).build_map()
                console.print(Panel(Syntax(rmap, "yaml", theme="monokai"), title="Proje AST Haritası", border_style="yellow"))
                continue

            # ── 9. /search & /fetch ─────────────────────────────
            elif user_input.startswith("/search "):
                query = user_input[8:].strip()
                console.print(f"[cyan]🌐 DuckDuckGo'da aranıyor:[/cyan] \"{query}\"...")
                results = search_web(query, max_results=4)
                for i, r in enumerate(results, 1):
                    console.print(f"[bold yellow]{i}. {r['title']}[/bold yellow] ([blue]{r['url']}[/blue])")
                    console.print(f"   {r['snippet']}\n")
                continue

            elif user_input.startswith("/fetch "):
                url = user_input[7:].strip()
                console.print(f"[cyan]🌐 Sayfa okunuyor:[/cyan] {url}...")
                content = fetch_url(url, max_chars=4000)
                console.print(Panel(content, title=f"Sayfa: {url}", border_style="blue"))
                continue

            # ── 10. /test & /model ──────────────────────────────
            elif user_input.startswith("/test "):
                agent.test_command = user_input[6:].strip()
                console.print(f"[green]✔ Test komutu ayarlandı:[/green] {agent.test_command}")
                continue

            elif user_input.lower() == "/model":
                models = llm.list_models()
                console.print(f"[cyan]Mevcut Modeller:[/cyan] {', '.join(models)}")
                console.print(f"[magenta]Brain Model:[/magenta] {agent.brain_model}")
                console.print(f"[green]Editor Model:[/green] {agent.editor_model}")
                continue

            # ── OTONOM AJAN ÇALIŞTIRMA ──────────────────────────
            is_coding = agent.is_coding_intent(user_input)
            start_time = time.time()

            if is_coding:
                console.rule("[bold cyan]Otonom Kodlama Döngüsü Başlatıldı[/bold cyan]")
            else:
                console.print()

            def on_event(phase: str, msg: str):
                if phase == AgentEvent.PHASE_CHAT:
                    pass
                elif phase == AgentEvent.PHASE_AST:
                    console.print(f"[dim yellow]🗺️  {msg}[/dim yellow]")
                elif phase == AgentEvent.PHASE_ARCHITECT:
                    console.print(f"[bold magenta]🧠 {msg}[/bold magenta]")
                elif phase == AgentEvent.PHASE_EDITOR:
                    console.print(f"[bold green]⚡ {msg}[/bold green]")
                elif phase == AgentEvent.PHASE_SANDBOX:
                    console.print(f"[cyan]🔍 {msg}[/cyan]")
                elif phase == AgentEvent.PHASE_CORRECTION:
                    console.print(f"[bold red]🔧 {msg}[/bold red]")
                elif phase == AgentEvent.PHASE_DONE:
                    elapsed = time.time() - start_time
                    console.print(f"[bold green]✨ {msg}[/bold green] [dim]({elapsed:.1f}s)[/dim]")

            def on_chat_token(token: str):
                console.print(token, end="", style="bold white")

            # Ajanı çalıştır
            agent.run(
                user_prompt=user_input,
                on_event=on_event,
                on_chat=on_chat_token,
            )
            console.print()

        except KeyboardInterrupt:
            console.print("\n[yellow]İşlem iptal edildi.[/yellow]")
            continue
        except EOFError:
            break
        except Exception as e:
            console.print(f"[bold red]Hata oluştu:[/bold red] {e}")


if __name__ == "__main__":
    main()
