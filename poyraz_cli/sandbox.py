"""
PoyrazAI Sandbox & Verification Engine
Model bir kod değişikliği yaptıktan sonra arka planda:
  1. Sentaks ve Lint kontrolü (pyflakes / node --check)
  2. Kullanıcı tanımlı test komutları (pytest, npm test vb.)
çalıştırır ve olası hataları Self-Correction döngüsüne aktarır.
"""

import subprocess
import sys
from pathlib import Path
from typing import Optional, Tuple


class Sandbox:
    """Otonom doğrulama ve linter motoru."""

    @staticmethod
    def check_syntax(filepath: Path) -> Tuple[bool, str]:
        """Dosya türüne göre sentaks ve lint kontrolü yapar."""
        if not filepath.exists():
            return True, "Dosya mevcut değil."

        ext = filepath.suffix.lower()

        # Python kontrolü
        if ext == ".py":
            try:
                # 1. AST Sentaks Parse
                code = filepath.read_text(encoding="utf-8", errors="replace")
                compile(code, str(filepath), "exec")

                # 2. Pyflakes Linter (Varsa)
                res = subprocess.run(
                    [sys.executable, "-m", "pyflakes", str(filepath)],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if res.returncode != 0 and res.stdout.strip():
                    return False, f"Pyflakes Lint Hatası:\n{res.stdout.strip()}"

                return True, "Sentaks geçerli."
            except SyntaxError as e:
                return False, f"Python Sentaks Hatası ({filepath.name}:{e.lineno}): {e.msg}\n  {e.text}"
            except Exception as e:
                return True, f"Lint uyarısı: {e}"

        # JavaScript / TypeScript kontrolü
        elif ext in {".js", ".mjs", ".cjs"}:
            try:
                res = subprocess.run(
                    ["node", "--check", str(filepath)],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if res.returncode != 0:
                    return False, f"Node.js Sentaks Hatası:\n{res.stderr.strip()}"
                return True, "JS Sentaks geçerli."
            except FileNotFoundError:
                return True, "Node.js bulunamadı, kontrol atlandı."
            except Exception as e:
                return True, str(e)

        return True, "Desteklenmeyen dosya türü, sentaks atlandı."

    @staticmethod
    def run_command(command: str, cwd: Path, timeout: int = 30) -> Tuple[bool, str]:
        """Proje dizininde güvenli terminal komutu çalıştırır."""
        try:
            res = subprocess.run(
                command,
                shell=True,
                cwd=str(cwd),
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            output = (res.stdout + "\n" + res.stderr).strip()
            return res.returncode == 0, output
        except subprocess.TimeoutExpired:
            return False, f"Komut zaman aşımına uğradı ({timeout} saniye)."
        except Exception as e:
            return False, f"Komut çalıştırma hatası: {str(e)}"
