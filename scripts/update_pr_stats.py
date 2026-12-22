#!/usr/bin/env python3
"""Gera um cartão público de estatísticas sem persistir dados privados dos PRs."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

API = "https://api.github.com"
USERNAME = "whawany"
TOKEN = os.environ.get("PR_ACTIVITY_TOKEN")
OUTPUT = Path("assets/pr-stats.svg")

if not TOKEN:
    raise SystemExit("Defina o segredo PR_ACTIVITY_TOKEN para ler os PRs privados.")

HEADERS = {
    "Accept": "application/vnd.github+json",
    "Authorization": f"Bearer {TOKEN}",
    "User-Agent": "whawany-pr-stats",
    "X-GitHub-Api-Version": "2022-11-28",
}


def get_json(url: str) -> dict:
    request = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        message = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"GitHub API retornou HTTP {error.code}. Confira o acesso de leitura "
            "aos repositórios e as permissões do segredo PR_ACTIVITY_TOKEN."
        ) from None


def search(query: str) -> tuple[int, list[dict]]:
    items: list[dict] = []
    total = 0
    for page in range(1, 11):
        params = urllib.parse.urlencode(
            {"q": query, "per_page": 100, "page": page}
        )
        result = get_json(f"{API}/search/issues?{params}")
        total = result.get("total_count", 0)
        items.extend(result.get("items", []))
        if len(items) >= total or not result.get("items"):
            break
    if total > len(items):
        raise RuntimeError(
            "A busca passou do limite de 1.000 resultados do GitHub; "
            "divida a consulta por período antes de atualizar o cartão."
        )
    return total, items


def private_pr_count(items: list[dict]) -> int:
    repositories: dict[str, bool] = {}
    for item in items:
        repository_url = item["repository_url"]
        if repository_url not in repositories:
            metadata = get_json(repository_url)
            repositories[repository_url] = bool(metadata.get("private"))
    return sum(
        1
        for item in items
        if repositories.get(item["repository_url"], False)
    )


def render_svg(total: int, merged: int, opened: int, private: int) -> str:
    closed = max(total - merged - opened, 0)
    description = (
        f"{total} pull requests no total, {merged} mesclados, "
        f"{opened} abertos, {closed} fechados e {private} privados. "
        "Títulos e repositórios privados ocultos."
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="560" height="190" viewBox="0 0 560 190" role="img" aria-labelledby="title desc">
  <title id="title">Estatísticas de pull requests de Jefferson Wagner</title>
  <desc id="desc">{description}</desc>
  <rect x="1" y="1" width="558" height="188" rx="14" fill="#0d1117" stroke="#30363d"/>
  <text x="26" y="34" fill="#8b949e" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="700" letter-spacing="1.4">PULL REQUESTS</text>
  <text x="26" y="91" fill="#f0f6fc" font-family="Segoe UI, Arial, sans-serif" font-size="42" font-weight="700">{total}</text>
  <text x="28" y="116" fill="#8b949e" font-family="Segoe UI, Arial, sans-serif" font-size="13">contribuições no total</text>
  <line x1="187" y1="52" x2="187" y2="133" stroke="#30363d"/>
  <circle cx="219" cy="66" r="5" fill="#a371f7"/>
  <text x="234" y="71" fill="#c9d1d9" font-family="Segoe UI, Arial, sans-serif" font-size="14">{merged} mesclados</text>
  <circle cx="219" cy="94" r="5" fill="#3fb950"/>
  <text x="234" y="99" fill="#c9d1d9" font-family="Segoe UI, Arial, sans-serif" font-size="14">{opened} abertos</text>
  <circle cx="219" cy="122" r="5" fill="#8b949e"/>
  <text x="234" y="127" fill="#c9d1d9" font-family="Segoe UI, Arial, sans-serif" font-size="14">{private} em repositórios privados</text>
  <line x1="25" y1="146" x2="535" y2="146" stroke="#21262d"/>
  <text x="26" y="169" fill="#8b949e" font-family="Segoe UI, Arial, sans-serif" font-size="12">Títulos e nomes de repositórios privados preservados</text>
  <text x="534" y="169" fill="#8b949e" font-family="Segoe UI, Arial, sans-serif" font-size="12" text-anchor="end">github.com/whawany</text>
</svg>
'''


def main() -> None:
    base = f"author:{USERNAME} is:pull-request"
    total, items = search(base)
    merged, _ = search(f"{base} is:merged")
    opened, _ = search(f"{base} is:open")
    private = private_pr_count(items)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(render_svg(total, merged, opened, private), encoding="utf-8")
    print(
        f"Cartão atualizado: {total} PRs, {merged} mesclados, "
        f"{opened} abertos, {private} privados."
    )


if __name__ == "__main__":
    main()
