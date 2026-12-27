"""
PoyrazAI Snapshot & Undo Engine
Her kod değişikliğinden önce dosyaların gölge yedeğini (snapshot) alır.
Kullanıcı `/undo` dediğinde anında bir önceki stabil duruma geri döner.
"""

import json
import shutil
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple


class SnapshotManager:
    """Proje dosyaları için hafif gölge versiyon kontrolü."""

    def __init__(self, project_dir: Path):
        self.project_dir = Path(project_dir).resolve()
        self.snapshot_dir = self.project_dir / ".poyraz_snapshots"
        self.history_file = self.snapshot_dir / "snapshots.json"
        self._init_dir()

    def _init_dir(self):
        try:
            self.snapshot_dir.mkdir(parents=True, exist_ok=True)
            # Windows'ta gizli klasör yap
            if not self.history_file.exists():
                with open(self.history_file, "w", encoding="utf-8") as f:
                    json.dump([], f)
        except Exception:
            pass

    def load_history(self) -> List[Dict]:
        try:
            if self.history_file.exists():
                with open(self.history_file, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return []

    def save_history(self, history: List[Dict]):
        try:
            with open(self.history_file, "w", encoding="utf-8") as f:
                json.dump(history, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def create_snapshot(self, affected_files: List[Path], description: str = "") -> str:
        """Değişiklik yapılacak dosyaların anlık yedeğini kaydeder."""
        snapshot_id = f"snap_{int(time.time() * 1000)}"
        snap_folder = self.snapshot_dir / snapshot_id
        snap_folder.mkdir(parents=True, exist_ok=True)

        saved_files = []
        for fpath in affected_files:
            if fpath.exists():
                rel_path = fpath.relative_to(self.project_dir)
                target_copy = snap_folder / rel_path
                target_copy.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(fpath, target_copy)
                saved_files.append(str(rel_path))

        history = self.load_history()
        history.append({
            "id": snapshot_id,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "description": description or "Kod Değişikliği Öncesi",
            "files": saved_files,
        })
        self.save_history(history)
        return snapshot_id

    def undo(self) -> Tuple[bool, str]:
        """En son snapshot'a geri döner (Rollback)."""
        history = self.load_history()
        if not history:
            return False, "Geri alınacak bir snapshot bulunamadı."

        last_snap = history.pop()
        snap_id = last_snap["id"]
        snap_folder = self.snapshot_dir / snap_id

        if not snap_folder.exists():
            return False, f"Snapshot klasörü bulunamadı: {snap_id}"

        restored_files = []
        for rel_path in last_snap["files"]:
            backup_file = snap_folder / rel_path
            target_file = self.project_dir / rel_path
            if backup_file.exists():
                target_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(backup_file, target_file)
                restored_files.append(rel_path)

        # Snapshot klasörünü temizle ve geçmişi güncelle
        try:
            shutil.rmtree(snap_folder)
        except Exception:
            pass

        self.save_history(history)
        return True, f"Başarıyla geri alındı ({len(restored_files)} dosya): {', '.join(restored_files)}"
