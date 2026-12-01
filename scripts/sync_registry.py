#!/usr/bin/env python3
"""
AROMA-Next-Action Automated Ecosystem Registry & Weekly Pruner.

Discovers public GitHub repositories using Miustone/aroma-next-action,
verifies they are alive (non-404, non-archived, still referencing the action,
and shipping a flashable .zip release), prunes dead/removed entries, and writes:
  - registry.json  (structured JSON for apps, APIs & web UIs)
  - registry.tsv   (pipe-delimited catalog for zero-dependency BusyBox ash in ANI-Online)
  - REGISTRY.md    (human-readable catalog table)
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OWNER_DEFAULT = "Miustone"
ACTION_REPO = "Miustone/aroma-next-action"
SKIP_REPOS = {
    "Miustone/aroma-next-action",
    "Miustone/AROMA-Next-Installer",
    "Miustone/ANI-Online",
}


def gh_api(path_or_url: str, token: str | None) -> dict | list | None:
    url = path_or_url if path_or_url.startswith("http") else f"https://api.github.com/{path_or_url.lstrip('/')}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "aroma-next-registry-sync/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (404, 410, 422):
            return None
        print(f"[warn] GitHub API {url} -> HTTP {e.code}: {e.reason}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"[warn] GitHub API {url} -> {e}", file=sys.stderr)
        return None


def discover_repos(token: str | None, existing_json: Path | None, extra_repo: str | None) -> set[str]:
    candidates: set[str] = set()

    # 1) Keep previously registered repos as candidates (pruner will verify or drop them!)
    if existing_json and existing_json.exists():
        try:
            old = json.loads(existing_json.read_text(encoding="utf-8"))
            for item in old.get("projects", []):
                r = item.get("repo")
                if r:
                    candidates.add(r)
        except Exception:
            pass

    # 2) Optional explicit ping repo (from repository_dispatch / workflow_dispatch)
    if extra_repo and "/" in extra_repo:
        candidates.add(extra_repo.strip())

    # 3) Scan all public repos under Miustone (instant discovery before search index updates)
    for page in range(1, 5):
        data = gh_api(f"users/{OWNER_DEFAULT}/repos?type=public&per_page=100&page={page}", token)
        if not isinstance(data, list) or not data:
            break
        for r in data:
            if r.get("archived") or r.get("disabled") or r.get("private"):
                continue
            fn = r.get("full_name")
            if fn:
                candidates.add(fn)
        if len(data) < 100:
            break

    # 4) GitHub Code Search across ALL public GitHub repos using Miustone/aroma-next-action
    if token:
        q = urllib.parse.quote("Miustone/aroma-next-action path:.github/workflows")
        for page in range(1, 4):
            res = gh_api(f"search/code?q={q}&per_page=100&page={page}", token)
            if not isinstance(res, dict):
                break
            items = res.get("items") or []
            for it in items:
                repo_obj = it.get("repository") or {}
                fn = repo_obj.get("full_name")
                if fn and not repo_obj.get("private"):
                    candidates.add(fn)
            if len(items) < 100:
                break

    candidates -= SKIP_REPOS
    return candidates


def inspect_workflows_for_action(full_name: str, default_branch: str, token: str | None) -> tuple[bool, str]:
    """Verify repo actively references Miustone/aroma-next-action and infer template."""
    wfs = gh_api(f"repos/{full_name}/contents/.github/workflows?ref={default_branch}", token)
    if not isinstance(wfs, list):
        return False, ""
    for wf in wfs:
        name = wf.get("name", "")
        if not name.endswith((".yml", ".yaml")):
            continue
        detail = gh_api(f"repos/{full_name}/contents/.github/workflows/{name}?ref={default_branch}", token)
        if not isinstance(detail, dict) or not detail.get("content"):
            continue
        try:
            text = base64.b64decode(detail["content"]).decode("utf-8", errors="replace")
        except Exception:
            continue
        if "Miustone/aroma-next-action@" in text or "Miustone/aroma-next-action" in text:
            m = re.search(r"^\s*template:\s*['\"]?([a-zA-Z0-9_-]+)['\"]?", text, re.MULTILINE)
            tmpl = m.group(1).lower() if m else "magisk"
            return True, tmpl
    return False, ""


def pick_release_assets(full_name: str, token: str | None) -> dict | None:
    rel = gh_api(f"repos/{full_name}/releases/latest", token)
    if not isinstance(rel, dict) or not rel.get("assets"):
        rels = gh_api(f"repos/{full_name}/releases?per_page=5", token)
        rel = None
        if isinstance(rels, list):
            for cand in rels:
                if not cand.get("draft") and cand.get("assets"):
                    rel = cand
                    break
    if not rel:
        return None

    assets = rel.get("assets") or []
    zip_asset = None
    sha_asset = None
    for a in assets:
        aname = a.get("name", "")
        low = aname.lower()
        if low.endswith(".zip") and "source" not in low:
            # Prefer largest non-source .zip if multiple exist
            if zip_asset is None or a.get("size", 0) > zip_asset.get("size", 0):
                zip_asset = a
        elif "sha256" in low and low.endswith(".txt"):
            sha_asset = a

    if not zip_asset:
        return None

    size_bytes = int(zip_asset.get("size") or 0)
    return {
        "tag": rel.get("tag_name") or "latest",
        "release_name": (rel.get("name") or rel.get("tag_name") or "Latest").strip(),
        "zip_name": zip_asset["name"],
        "download_url": zip_asset["browser_download_url"],
        "sha256_url": sha_asset["browser_download_url"] if sha_asset else "",
        "size_bytes": size_bytes,
        "size_mb": f"{size_bytes / (1024 * 1024):.1f}",
        "updated_at": zip_asset.get("updated_at") or rel.get("published_at") or "",
    }


def sanitize_tsv(text: str) -> str:
    return re.sub(r"[\r\n\t|]+", " ", (text or "")).strip()


def build_markdown(projects: list[dict], generated_at: str) -> str:
    lines = [
        "# AROMA-Next-Installer (`ANI`) — Automated Ecosystem Registry",
        "",
        f"> **Auto-updated:** `{generated_at}` • **Active Projects:** `{len(projects)}`  ",
        "> Automatically discovers public GitHub repositories built with [`Miustone/aroma-next-action@v1`](https://github.com/Miustone/aroma-next-action), verifies active `.zip` releases, and prunes deleted/archived projects every week.",
        ">",
        "> Consumed live by **[`ANI-Online`](https://github.com/Miustone/ANI-Online)** (flash or download any project below directly in Recovery via USB-C LAN or in Magisk / KernelSU / APatch App!) via [`registry.json`](registry.json) & [`registry.tsv`](registry.tsv).",
        "",
        "| Project | Template | Latest Release | ZIP Size | Description |",
        "| :--- | :--- | :--- | ---: | :--- |",
    ]
    for p in projects:
        repo_link = f"[**`{p['repo']}`**]({p['homepage']})"
        dl_link = f"[`{p['zip_name']}`]({p['download_url']})"
        desc = (p.get("description") or "").replace("|", "\\|")
        lines.append(
            f"| {repo_link} | `{p['template']}` | {dl_link} (`{p['tag']}`) | {p['size_mb']} MB | {desc} |"
        )
    lines.extend([
        "",
        "---",
        "",
        "### Want Your Project Listed Automatically?",
        "Just use `uses: Miustone/aroma-next-action@v1` in a public GitHub repository with a GitHub Release containing a `.zip` asset — the weekly sync workflow automatically discovers, verifies, and lists it here (and removes it cleanly if archived or deleted).",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-json", default="registry.json")
    ap.add_argument("--out-tsv", default="registry.tsv")
    ap.add_argument("--out-md", default="REGISTRY.md")
    ap.add_argument("--extra-repo", default="")
    args = ap.parse_args()

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or None
    out_json = Path(args.out_json)
    out_tsv = Path(args.out_tsv)
    out_md = Path(args.out_md)

    candidates = sorted(discover_repos(token, out_json, args.extra_repo))
    print(f"[sync] Inspecting {len(candidates)} candidate repo(s)...")

    projects: list[dict] = []
    pruned: list[str] = []

    for full_name in candidates:
        meta = gh_api(f"repos/{full_name}", token)
        if not isinstance(meta, dict):
            pruned.append(f"{full_name} (not found)")
            continue
        if meta.get("private") or meta.get("archived") or meta.get("disabled"):
            pruned.append(f"{full_name} (archived/private)")
            continue

        default_branch = meta.get("default_branch") or "main"
        uses_action, tmpl = inspect_workflows_for_action(full_name, default_branch, token)
        if not uses_action:
            pruned.append(f"{full_name} (does not use aroma-next-action)")
            continue

        rel = pick_release_assets(full_name, token)
        if not rel:
            pruned.append(f"{full_name} (no flashable .zip release)")
            continue

        entry = {
            "repo": full_name,
            "name": meta.get("name") or full_name.split("/")[-1],
            "owner": (meta.get("owner") or {}).get("login") or full_name.split("/")[0],
            "description": (meta.get("description") or "AROMA-Next flashable package").strip(),
            "template": tmpl,
            "tag": rel["tag"],
            "release_name": rel["release_name"],
            "zip_name": rel["zip_name"],
            "download_url": rel["download_url"],
            "sha256_url": rel["sha256_url"],
            "size_bytes": rel["size_bytes"],
            "size_mb": rel["size_mb"],
            "stars": int(meta.get("stargazers_count") or 0),
            "topics": meta.get("topics") or [],
            "updated_at": rel["updated_at"],
            "homepage": meta.get("html_url") or f"https://github.com/{full_name}",
        }
        projects.append(entry)
        print(f"  [OK] {full_name} ({tmpl}) -> {rel['zip_name']} ({rel['size_mb']} MB)")

    # Sort: official Miustone repos first, then by stars desc & name asc
    projects.sort(key=lambda p: (0 if p["owner"].lower() == "miustone" else 1, -p["stars"], p["name"].lower()))

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "schema_version": 1,
        "generated_at": generated_at,
        "count": len(projects),
        "projects": projects,
    }

    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    tsv_lines = [
        "# ANI Registry v1 — repo|name|template|tag|size_mb|zip_name|download_url|sha256_url|description"
    ]
    for p in projects:
        tsv_lines.append("|".join([
            sanitize_tsv(p["repo"]),
            sanitize_tsv(p["name"]),
            sanitize_tsv(p["template"]),
            sanitize_tsv(p["tag"]),
            sanitize_tsv(p["size_mb"]),
            sanitize_tsv(p["zip_name"]),
            sanitize_tsv(p["download_url"]),
            sanitize_tsv(p["sha256_url"]),
            sanitize_tsv(p["description"])[:120],
        ]))
    out_tsv.write_text("\n".join(tsv_lines) + "\n", encoding="utf-8", newline="\n")

    out_md.write_text(build_markdown(projects, generated_at), encoding="utf-8", newline="\n")

    print(f"[done] Active={len(projects)}, Pruned={len(pruned)}")
    for pr in pruned[:15]:
        print(f"  [pruned] {pr}")


if __name__ == "__main__":
    main()
