"""
PoyrazAI Autonomous Agent State Machine (v3.5)
Tüm Gelişmiş Yeteneklerle Donatılmış Otonom Kodlama Ajanı:
  - Akıllı Niyet Yönlendirici (Sohbet vs Kodlama)
  - @dosya Bağlam Çıkarımı
  - .poyrazrules Kural Enjeksiyonu
  - Gölge Snapshot & Otonom Geri Alma (/undo)
  - AST Repo Map & 5 Aşamalı Sandbox Döngüsü
"""

import re
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from poyraz_cli.diff_applier import DiffApplier
from poyraz_cli.llm import LLMClient
from poyraz_cli.repo_map import RepoMap
from poyraz_cli.rules import RuleManager
from poyraz_cli.sandbox import Sandbox
from poyraz_cli.snapshot import SnapshotManager
from poyraz_cli.web_search import fetch_url, search_web


class AgentEvent:
    PHASE_CHAT = "chat_responding"
    PHASE_AST = "ast_mapping"
    PHASE_ARCHITECT = "architect_planning"
    PHASE_EDITOR = "editor_coding"
    PHASE_SANDBOX = "sandbox_verifying"
    PHASE_CORRECTION = "self_correcting"
    PHASE_DONE = "completed"


class PoyrazAgent:
    """Tam Donanımlı Otonom Ajan."""

    def __init__(
        self,
        project_dir: Path,
        brain_model: str = "poyrazai:latest",
        editor_model: str = "qwen2.5-coder:7b",
        llm_client: Optional[LLMClient] = None,
        test_command: str = "",
    ):
        self.set_project_dir(project_dir)
        self.brain_model = brain_model
        self.editor_model = editor_model
        self.llm = llm_client or LLMClient()
        self.test_command = test_command
        self.history: List[Dict[str, str]] = []

    def set_project_dir(self, new_dir: Path):
        """Aktif çalışma dizinini değiştirir ve modülleri yeniden bağlar."""
        self.project_dir = Path(new_dir).resolve()
        self.snapshot_mgr = SnapshotManager(self.project_dir)
        self.rule_mgr = RuleManager(self.project_dir)

    def undo(self) -> Tuple[bool, str]:
        """En son kod değişikliğini geri alır."""
        return self.snapshot_mgr.undo()

    def is_coding_intent(self, prompt: str) -> bool:
        """Kullanıcının bir kod değişikliği mi istediğini belirler."""
        p_lower = prompt.lower().strip()

        # @dosya belirtilmişse kesinlikle kod bağlamı vardır
        if "@" in prompt:
            return True

        greetings = {
            "selam", "merhaba", "selamlar", "slm", "mrb", "hey", "naber", "nasılsın",
            "iyi misin", "kimsin", "sen kimsin", "ne yapabilirsin", "yardım", "help",
            "teşekkürler", "sağol", "eyvallah", "günaydın", "iyi akşamlar", "iyi geceler",
        }
        if p_lower in greetings:
            return False

        coding_keywords = [
            "ekle", "yaz", "oluştur", "düzelt", "değiştir", "sil", "refactor",
            "güncelle", "test", "kodla", "bağla", "kur", "yap", "düzenle",
            "hata", "fix", "bug", "implement", "add", "create", "delete", "update",
            ".py", ".js", ".ts", ".html", ".css", ".cpp", ".json", "dosya",
        ]
        return any(k in p_lower for k in coding_keywords)

    def extract_at_file_contexts(self, prompt: str) -> Tuple[str, str]:
        """Prompt içindeki @dosya etiketlerini tespit eder ve içeriklerini bağlama ekler."""
        at_matches = re.findall(r"@([a-zA-Z0-9_\-\\\/\.]+\.[a-zA-Z0-9_]+)", prompt)
        file_contexts = []
        clean_prompt = prompt

        for fname in set(at_matches):
            fpath = (self.project_dir / fname).resolve()
            if fpath.exists() and fpath.is_file():
                try:
                    content = fpath.read_text(encoding="utf-8", errors="replace")
                    file_contexts.append(f"\n### @{fname} Dosya İçeriği:\n```\n{content}\n```\n")
                except Exception:
                    pass

        return clean_prompt, "".join(file_contexts)

    def run(
        self,
        user_prompt: str,
        on_event: Optional[Callable[[str, str], None]] = None,
        on_thought: Optional[Callable[[str], None]] = None,
        on_diff: Optional[Callable[[str], None]] = None,
        on_chat: Optional[Callable[[str], None]] = None,
    ) -> str:
        """Kullanıcı isteğini işler."""

        def notify(phase: str, msg: str):
            if on_event:
                on_event(phase, msg)

        # ── 1. SOHBET / SORU İSE ──────────────────────────────
        if not self.is_coding_intent(user_prompt):
            notify(AgentEvent.PHASE_CHAT, f"Brain ({self.brain_model}) yanıtlıyor...")

            chat_prompt = f"""Sen PoyrazAI'sin — kullanıcının samimi, zeki ve yetenekli yerel yapay zeka asistanısın.
Kullanıcı seninle sohbet ediyor veya genel bir soru soruyor (DOSYA DÜZENLEMESİ İSTEMİYOR).

Kullanıcı: "{user_prompt}"

Lütfen Türkçe, samimi ve yardımcı bir dille doğrudan yanıt ver. Kod değişikliği veya diff üretme.
"""
            response = self.llm.stream_chat(
                model=self.brain_model,
                messages=[{"role": "user", "content": chat_prompt}],
                temperature=0.7,
                on_token=on_chat or on_thought,
            )
            return response

        # ── 2. KOD DEĞİŞİKLİĞİ İSTENİYORSA ────────────────────

        # @dosya bağlamlarını çıkar
        clean_prompt, at_file_context = self.extract_at_file_contexts(user_prompt)

        # .poyrazrules kurallarını yükle
        project_rules = self.rule_mgr.get_rules()

        # Web Arama Kontrolü
        search_match = re.search(r"(?:araştır|google|web|search|öğren):\s*(.*)", clean_prompt, re.IGNORECASE)
        web_context = ""
        if search_match or "araştır" in clean_prompt.lower():
            query = search_match.group(1) if search_match else clean_prompt
            notify(AgentEvent.PHASE_ARCHITECT, f"🌐 Web'de araştırılıyor: \"{query}\"...")
            results = search_web(query, max_results=4)
            web_context = "\n### Web Arama Bulguları:\n"
            for r in results:
                web_context += f"- **{r['title']}**: {r['snippet']} ({r['url']})\n"

        # AST REPO MAP
        notify(AgentEvent.PHASE_AST, "Projenin AST kod ağacı haritalandırılıyor...")
        repo_map_str = RepoMap(self.project_dir).build_map()

        # ARCHITECT PLANLAMA
        notify(AgentEvent.PHASE_ARCHITECT, f"Brain ({self.brain_model}) mimariyi tasarlıyor...")

        architect_prompt = f"""Sen PoyrazAI Mimarısın (Architect).
GÖREV: Kullanıcının kodlama isteğini analiz et, projeyi incele ve Editor modelinin uygulayacağı net bir PLAN çıkar.

{project_rules}
{repo_map_str}
{at_file_context}
{web_context}

KULLANICI İSTEĞİ:
"{clean_prompt}"

Lütfen şu formatta yanıt ver:
<thinking>
1. İstek neyi hedefliyor?
2. Hangi dosyalar oluşturulacak veya değiştirilecek?
3. Mimari ve bağımlılık kararları.
</thinking>

# UYGULAMA PLANI (TODO)
- [ ] Adım 1: ...
- [ ] Adım 2: ...

Hangi dosyada neyin değişeceğini ve SEARCH/REPLACE bloklarının nereye uygulanacağını net olarak belirt.
"""

        architect_plan = self.llm.stream_chat(
            model=self.brain_model,
            messages=[{"role": "user", "content": architect_prompt}],
            temperature=0.1,
            on_token=on_thought,
        )

        # EDITOR DIFF ÜRETİMİ
        notify(AgentEvent.PHASE_EDITOR, f"Editor ({self.editor_model}) SEARCH/REPLACE diff bloklarını yazıyor...")

        editor_prompt = f"""Sen PoyrazAI Editorüsün (Hızlı Kodlayıcı).
Architect'in çıkardığı plana harfiyen uyarak KOD DEĞİŞİKLİKLERİNİ UYGULA.

{project_rules}
{at_file_context}

# MİMARİ PLAN:
{architect_plan}

# KURAL (ZORUNLU):
Kod değişikliklerini YALNIZCA şu formatta yaz:

DosyaAdı.ext
<<<<<<< SEARCH
[Değiştirilecek mevcut kod]
=======
[Yeni eklenecek/değişecek kod]
>>>>>>> REPLACE

Eğer yeni bir dosya oluşturulacaksa SEARCH kısmını boş bırak:
YeniDosya.ext
<<<<<<< SEARCH
=======
[Yeni dosya içeriği]
>>>>>>> REPLACE
"""

        editor_response = self.llm.stream_chat(
            model=self.editor_model,
            messages=[{"role": "user", "content": editor_prompt}],
            temperature=0.1,
            on_token=on_diff,
        )

        # DIFF UYGULAMA ÖNCESİ GÖLGE SNAPSHOT AL
        affected_files = self._detect_affected_files(editor_response)
        if affected_files:
            snap_id = self.snapshot_mgr.create_snapshot(affected_files, description=clean_prompt[:50])
            notify(AgentEvent.PHASE_SANDBOX, f"📷 Gölge Snapshot alındı ({len(affected_files)} dosya) [/undo ile geri alınabilir]")

        # DIFF UYGULAMA & SANDBOX DOĞRULAMA
        notify(AgentEvent.PHASE_SANDBOX, "Değişiklikler dosyalara uygulanıyor ve sentaks denetleniyor...")
        applied_files = self._apply_and_verify(editor_response, notify)

        # SELF-CORRECTION DÖNGÜSÜ
        max_retries = 2
        retry_count = 0

        while retry_count < max_retries:
            errors = []
            for fpath in applied_files:
                ok, err = Sandbox.check_syntax(fpath)
                if not ok:
                    errors.append(f"{fpath.name}: {err}")

            if self.test_command and not errors:
                notify(AgentEvent.PHASE_SANDBOX, f"Test koşturuluyor: {self.test_command}...")
                test_ok, test_out = Sandbox.run_command(self.test_command, self.project_dir)
                if not test_ok:
                    errors.append(f"Test Başarısız ({self.test_command}):\n{test_out}")

            if not errors:
                break

            retry_count += 1
            error_str = "\n".join(errors)
            notify(
                AgentEvent.PHASE_CORRECTION,
                f"⚠️ Hata tespit edildi! Otonom düzeltme yapılıyor (Deneme {retry_count}/{max_retries})...\n{error_str}",
            )

            correction_prompt = f"""KOD DEĞİŞİKLİĞİ SONRASI AŞAĞIDAKİ HATALAR OLUŞTU:
{error_str}

Lütfen hatanın kök nedenini belirle ve sadece hatayı düzelten YENİ SEARCH/REPLACE bloku üret:
DosyaAdı.ext
<<<<<<< SEARCH
[Hatalı kısım]
=======
[Düzeltilmiş kısım]
>>>>>>> REPLACE
"""
            fix_response = self.llm.stream_chat(
                model=self.editor_model,
                messages=[
                    {"role": "assistant", "content": editor_response},
                    {"role": "user", "content": correction_prompt},
                ],
                temperature=0.0,
                on_token=on_diff,
            )
            applied_files = self._apply_and_verify(fix_response, notify)

        if applied_files:
            notify(AgentEvent.PHASE_DONE, "Tüm kod değişiklikleri ve doğrulamalar başarıyla tamamlandı! ✅")
        else:
            notify(AgentEvent.PHASE_DONE, "İşlem tamamlandı. Dosya değişikliği gerekmedi.")

        return architect_plan

    def _detect_affected_files(self, text: str) -> List[Path]:
        """Diff metninden etkilenecek dosya listesini çıkartır."""
        files = []
        file_matches = re.finditer(r"(?:^|\n)([a-zA-Z0-9_\-\\\/\.]+\.[a-zA-Z0-9_]+)\s*\n<<<<<<< SEARCH", text)
        for m in file_matches:
            fname = m.group(1).strip()
            fpath = (self.project_dir / fname).resolve()
            if fpath not in files:
                files.append(fpath)
        return files

    def _apply_and_verify(self, text: str, notify: Callable[[str, str], None]) -> List[Path]:
        """SEARCH/REPLACE bloklarını tespit edip dosyalara uygular."""
        applied: List[Path] = []
        file_matches = list(re.finditer(r"(?:^|\n)([a-zA-Z0-9_\-\\\/\.]+\.[a-zA-Z0-9_]+)\s*\n<<<<<<< SEARCH", text))

        if not file_matches:
            blocks = DiffApplier.parse_blocks(text)
            for b in blocks:
                if b.filename:
                    fpath = (self.project_dir / b.filename).resolve()
                    ok, msg = DiffApplier.apply_to_file(fpath, b.search_text, b.replace_text)
                    notify(AgentEvent.PHASE_SANDBOX, f"  {'✔' if ok else '✖'} {msg}")
                    if ok and fpath not in applied:
                        applied.append(fpath)
            return applied

        for i, match in enumerate(file_matches):
            fname = match.group(1).strip()
            start_pos = match.start()
            end_pos = file_matches[i + 1].start() if i + 1 < len(file_matches) else len(text)
            section = text[start_pos:end_pos]

            fpath = (self.project_dir / fname).resolve()
            blocks = DiffApplier.parse_blocks(section, default_file=fname)

            for b in blocks:
                ok, msg = DiffApplier.apply_to_file(fpath, b.search_text, b.replace_text)
                notify(AgentEvent.PHASE_SANDBOX, f"  {'✔' if ok else '✖'} {msg}")
                if ok and fpath not in applied:
                    applied.append(fpath)

        return applied
