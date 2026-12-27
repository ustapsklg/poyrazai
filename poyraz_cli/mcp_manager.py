"""
PoyrazAI MCP (Model Context Protocol) Manager
Model Context Protocol sunucularını yönetir ve terminale bağlar.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional


class MCPManager:
    """MCP Sunucu ve Araç Yöneticisi."""

    def __init__(self, project_dir: Path):
        self.project_dir = Path(project_dir).resolve()
        self.config_paths = [
            self.project_dir / "mcp" / "cline_mcp_settings.json",
            Path.home() / ".poyraz_mcp.json",
        ]

    def _get_primary_config_file(self) -> Path:
        for p in self.config_paths:
            if p.exists():
                return p
        # Varsayılan konfigürasyon dosyası
        p = Path.home() / ".poyraz_mcp.json"
        if not p.exists():
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"mcpServers": {}}, f, indent=2)
        return p

    def load_config(self) -> Dict:
        fpath = self._get_primary_config_file()
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"mcpServers": {}}

    def save_config(self, config: Dict):
        fpath = self._get_primary_config_file()
        try:
            with open(fpath, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=2)
        except Exception:
            pass

    def list_servers(self) -> Dict[str, Dict]:
        """Tüm kayıtlı MCP sunucularını listeler."""
        config = self.load_config()
        return config.get("mcpServers", {})

    def add_server(self, name: str, command: str, args: List[str], env: Optional[Dict] = None) -> bool:
        """Yeni bir MCP sunucusu ekler."""
        config = self.load_config()
        if "mcpServers" not in config:
            config["mcpServers"] = {}

        config["mcpServers"][name] = {
            "command": command,
            "args": args,
            "env": env or {},
            "disabled": False,
        }
        self.save_config(config)
        return True
