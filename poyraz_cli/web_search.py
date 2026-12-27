"""
PoyrazAI Web Arama Modülü
Doğrudan DuckDuckGo HTML endpointi kullanarak ücretsiz ve limitsiz web araması yapar.
"""

import html as html_lib
import re
import urllib.request
from typing import Dict, List
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
}


def search_web(query: str, max_results: int = 5) -> List[Dict[str, str]]:
    """DuckDuckGo ile internet araması yapar."""
    try:
        r = requests.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query, "kl": "wt-wt"},
            headers=HEADERS,
            timeout=12,
        )
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        results = []
        for item in soup.find_all("div", class_="result__body", limit=max_results):
            title_el = item.find("a", class_="result__a")
            snippet_el = item.find("a", class_="result__snippet")
            url_el = item.find("a", class_="result__url")
            if title_el:
                results.append({
                    "title": title_el.get_text(strip=True),
                    "url": title_el.get("href", ""),
                    "snippet": snippet_el.get_text(strip=True) if snippet_el else "",
                })
        return results
    except Exception as e:
        return [{"title": "Arama Hatası", "url": "", "snippet": str(e)}]


def fetch_url(url: str, max_chars: int = 6000) -> str:
    """Belirtilen URL'nin içeriğini düz metin olarak çeker."""
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=12) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        text = re.sub(r"<script[^>]*>.*?</script>", "", raw, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r"<[^>]+>", " ", text)
        text = html_lib.unescape(text)
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) > max_chars:
            text = text[:max_chars] + "\n\n[...içerik kısaltıldı...]"
        return text
    except Exception as e:
        return f"Sayfa okuma hatası: {str(e)}"
