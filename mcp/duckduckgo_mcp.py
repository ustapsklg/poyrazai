#!/usr/bin/env python3
"""PoyrazAI Web Arama MCP Sunucusu - DuckDuckGo HTML tabanlı, API key gerektirmez."""

import asyncio
import re
import html as html_lib
import urllib.request
from typing import Any

import requests
from bs4 import BeautifulSoup
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent, CallToolResult, ListToolsResult

# Server instance is created after the handlers below (mcp SDK v2 registers
# handlers via Server(..., on_list_tools=..., on_call_tool=...) constructor args).

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
}


def ddg_search(query: str, max_results: int = 6) -> list[dict]:
    """DuckDuckGo HTML endpoint ile web aramasi yapar."""
    try:
        r = requests.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query, "kl": "wt-wt"},
            headers=HEADERS,
            timeout=15,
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
        return [{"title": "HATA", "url": "", "snippet": str(e)}]


def fetch_page(url: str, max_chars: int = 8000) -> str:
    """Bir web sayfasinin duz metin icerigini getirir."""
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        text = re.sub(r"<script[^>]*>.*?</script>", "", raw, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r"<[^>]+>", " ", text)
        text = html_lib.unescape(text)
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) > max_chars:
            text = text[:max_chars] + "\n\n[...sayfa icerigi kesildi, devami icin URL'yi ziyaret edin...]"
        return text
    except Exception as e:
        return f"Hata: {e}"


async def handle_list_tools(ctx, params) -> ListToolsResult:
    return ListToolsResult(tools=[
        Tool(
            name="web_search",
            description=(
                "DuckDuckGo ile internet aramasi yapar. Guncel bilgi, dokumantasyon, "
                "kutuphaneler, hatalar veya herhangi bir konuyu arastirmak icin kullan. "
                "API key gerektirmez, tamamen ucretsiz."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Arama sorgusu. Daha iyi sonuclar icin Ingilizce veya net Turkce yaz.",
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Maksimum sonuc sayisi (1-10, varsayilan: 6)",
                        "default": 6,
                    },
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="fetch_url",
            description=(
                "Bir web sayfasinin icerigini duz metin olarak getirir. "
                "GitHub README, dokumantasyon sayfasi, blog yazisi okumak icin kullan. "
                "web_search ile bulunan URL'leri detayli incelemek icin idealdir."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "Okunacak tam URL (https:// ile baslayan).",
                    },
                    "max_chars": {
                        "type": "integer",
                        "description": "Maksimum karakter sayisi (varsayilan: 8000)",
                        "default": 8000,
                    },
                },
                "required": ["url"],
            },
        ),
    ])


async def handle_call_tool(ctx, params) -> CallToolResult:
    name = params.name
    arguments = params.arguments or {}
    if name == "web_search":
        query = arguments.get("query", "")
        max_results = arguments.get("max_results", 6)

        results = await asyncio.get_event_loop().run_in_executor(
            None, lambda: ddg_search(query, max_results)
        )

        if not results:
            text = f"'{query}' icin sonuc bulunamadi. Farkli bir arama terimi deneyin."
        else:
            lines = [f"## Web Arama Sonuclari: \"{query}\"\n"]
            for i, r in enumerate(results, 1):
                lines.append(f"### {i}. {r['title']}")
                lines.append(f"URL: {r['url']}")
                if r["snippet"]:
                    lines.append(f"{r['snippet']}")
                lines.append("")
            text = "\n".join(lines)

        return CallToolResult(content=[TextContent(type="text", text=text)])

    elif name == "fetch_url":
        url = arguments.get("url", "")
        max_chars = arguments.get("max_chars", 8000)

        content = await asyncio.get_event_loop().run_in_executor(
            None, lambda: fetch_page(url, max_chars)
        )

        text = f"## Sayfa Icerigi: {url}\n\n{content}"
        return CallToolResult(content=[TextContent(type="text", text=text)])

    return CallToolResult(
        content=[TextContent(type="text", text=f"Bilinmeyen arac: {name}")],
        isError=True,
    )


app = Server(
    "poyrazai-websearch",
    on_list_tools=handle_list_tools,
    on_call_tool=handle_call_tool,
)


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
