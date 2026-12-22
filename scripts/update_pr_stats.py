#!/usr/bin/env python3
"""Gera o card de GitHub Stats sem publicar dados identificáveis de PRs privados."""

from __future__ import annotations

import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

API = "https://api.github.com"
USERNAME = "whawany"
TOKEN = os.environ.get("PR_ACTIVITY_TOKEN")
OUTPUT = Path("assets/pr-stats.svg")

HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "whawany-profile-stats",
    "X-GitHub-Api-Version": "2022-11-28",
}
if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"


def get_json(url: str) -> Any:
    request = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError(
            f"GitHub API retornou HTTP {error.code}. Confira o acesso de leitura "
            "e as permissões do segredo PR_ACTIVITY_TOKEN."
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
        1 for item in items if repositories.get(item["repository_url"], False)
    )


def current_pr_stats() -> tuple[int, int, int, int]:
    if not OUTPUT.exists():
        return 0, 0, 0, 0
    svg = OUTPUT.read_text(encoding="utf-8")
    values = []
    for key in ("total", "merged", "open", "private"):
        match = re.search(rf'data-pr-{key}="(\d+)"', svg)
        values.append(int(match.group(1)) if match else 0)
    return tuple(values)  # type: ignore[return-value]


def get_pr_stats() -> tuple[int, int, int, int]:
    if not TOKEN:
        print("PR_ACTIVITY_TOKEN ausente; mantendo o resumo atual de PRs.")
        return current_pr_stats()

    base = f"author:{USERNAME} is:pull-request"
    total, items = search(base)
    merged, _ = search(f"{base} is:merged")
    opened, _ = search(f"{base} is:open")
    private = private_pr_count(items)
    return total, merged, opened, private


def repository_stats() -> tuple[int, int, int, str, int, bool]:
    profile = get_json(f"{API}/users/{USERNAME}")
    repositories: list[dict] = []
    for page in range(1, 11):
        if TOKEN:
            params = urllib.parse.urlencode(
                {
                    "per_page": 100,
                    "page": page,
                    "visibility": "all",
                    "affiliation": "owner",
                    "sort": "updated",
                }
            )
            url = f"{API}/user/repos?{params}"
        else:
            params = urllib.parse.urlencode(
                {
                    "per_page": 100,
                    "page": page,
                    "type": "owner",
                    "sort": "updated",
                }
            )
            url = f"{API}/users/{USERNAME}/repos?{params}"

        batch = get_json(url)
        if not isinstance(batch, list):
            raise RuntimeError("A API do GitHub não retornou a lista de repositórios.")
        repositories.extend(batch)
        if len(batch) < 100:
            break

    repositories = [repo for repo in repositories if not repo.get("fork")]
    stars = sum(int(repo.get("stargazers_count", 0)) for repo in repositories)
    language_bytes: dict[str, int] = {}
    for repository in repositories:
        for language, byte_count in get_json(repository["languages_url"]).items():
            language_bytes[language] = (
                language_bytes.get(language, 0) + int(byte_count)
            )

    if language_bytes:
        language, byte_count = max(language_bytes.items(), key=lambda item: item[1])
        total_bytes = sum(language_bytes.values())
        share = round(byte_count * 100 / total_bytes) if total_bytes else 0
    else:
        language, share = "Sem dados", 0

    return (
        len(repositories),
        stars,
        int(profile.get("followers", 0)),
        language,
        share,
        bool(TOKEN),
    )


def render_svg(
    total: int,
    merged: int,
    opened: int,
    private: int,
    repositories: int,
    stars: int,
    followers: int,
    language: str,
    language_share: int,
    includes_private_repositories: bool,
) -> str:
    safe_language = html.escape(language)
    repo_label = "REPOSITÓRIOS" if includes_private_repositories else "REPOS PÚBLICOS"
    stars_label = "STARS" if includes_private_repositories else "STARS PÚBLICOS"
    scope_note = (
        "Repos próprios agregados · nenhum nome privado é exibido"
        if includes_private_repositories
        else "Métricas de repositório públicas · forks excluídos"
    )
    description = (
        f"{total} pull requests no total, {merged} mesclados, {opened} abertos, "
        f"{private} privados. {repositories} repositórios, {stars} estrelas, "
        f"{followers} seguidores. Linguagem principal: {language}."
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="680" height="248" viewBox="0 0 680 248" role="img" aria-labelledby="title desc" data-pr-total="{total}" data-pr-merged="{merged}" data-pr-open="{opened}" data-pr-private="{private}">
  <title id="title">GitHub Stats de Jefferson Wagner</title>
  <desc id="desc">{html.escape(description)}</desc>
  <rect x="1" y="1" width="678" height="246" rx="14" fill="#0d1117" stroke="#30363d"/>
  <text x="28" y="34" fill="#8b949e" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="700" letter-spacing="1.5">GITHUB STATS</text>
  <text x="28" y="91" fill="#f0f6fc" font-family="Segoe UI, Arial, sans-serif" font-size="42" font-weight="700">{total}</text>
  <text x="30" y="116" fill="#8b949e" font-family="Segoe UI, Arial, sans-serif" font-size="13">pull requests no total</text>
  <line x1="195" y1="52" x2="195" y2="130" stroke="#30363d"/>
  <circle cx="226" cy="64" r="5" fill="#a371f7"/>
  <text x="242" y="69" fill="#c9d1d9" font-family="Segoe UI, Arial, sans-serif" font-size="14">{merged} mesclados</text>
  <circle cx="226" cy="93" r="5" fill="#3fb950"/>
  <text x="242" y="98" fill="#c9d1d9" font-family="Segoe UI, Arial, sans-serif" font-size="14">{opened} abertos</text>
  <circle cx="226" cy="122" r="5" fill="#8b949e"/>
  <text x="242" y="127" fill="#c9d1d9" font-family="Segoe UI, Arial, sans-serif" font-size="14">{private} privados · detalhes ocultos</text>
  <line x1="26" y1="148" x2="654" y2="148" stroke="#30363d"/>
  <text x="28" y="174" fill="#8b949e" font-family="Segoe UI, Arial, sans-serif" font-size="10" font-weight="700" letter-spacing="0.8">{repo_label}</text>
  <text x="28" y="207" fill="#f0f6fc" font-family="Segoe UI, Arial, sans-serif" font-size="22" font-weight="700">{repositories}</text>
  <text x="183" y="174" fill="#8b949e" font-family="Segoe UI, Arial, sans-serif" font-size="10" font-weight="700" letter-spacing="0.8">{stars_label}</text>
  <text x="183" y="207" fill="#f0f6fc" font-family="Segoe UI, Arial, sans-serif" font-size="22" font-weight="700">{stars}</text>
  <text x="338" y="174" fill="#8b949e" font-family="Segoe UI, Arial, sans-serif" font-size="10" font-weight="700" letter-spacing="0.8">SEGUIDORES</text>
  <text x="338" y="207" fill="#f0f6fc" font-family="Segoe UI, Arial, sans-serif" font-size="22" font-weight="700">{followers}</text>
  <text x="493" y="174" fill="#8b949e" font-family="Segoe UI, Arial, sans-serif" font-size="10" font-weight="700" letter-spacing="0.8">LINGUAGEM MAIS USADA</text>
  <text x="493" y="207" fill="#f0f6fc" font-family="Segoe UI, Arial, sans-serif" font-size="18" font-weight="700">{safe_language}</text>
  <text x="493" y="224" fill="#8b949e" font-family="Segoe UI, Arial, sans-serif" font-size="11">{language_share}% do código</text>
  <text x="28" y="232" fill="#8b949e" font-family="Segoe UI, Arial, sans-serif" font-size="11">{scope_note}</text>
</svg>
'''


def main() -> None:
    total, merged, opened, private = get_pr_stats()
    repositories, stars, followers, language, language_share, includes_private = (
        repository_stats()
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        render_svg(
            total,
            merged,
            opened,
            private,
            repositories,
            stars,
            followers,
            language,
            language_share,
            includes_private,
        ),
        encoding="utf-8",
    )
    print(
        f"Card atualizado: {total} PRs, {merged} mesclados, {opened} abertos, "
        f"{private} privados; {repositories} repositórios, {stars} stars, "
        f"{followers} seguidores, linguagem {language}."
    )


if __name__ == "__main__":
    main()
