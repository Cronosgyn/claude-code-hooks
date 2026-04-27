#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
normalizar_tipografia.py - normaliza tipografia em textos autorais.

Rodadas disponiveis (--only):
  em-dash   : em-dash (U+2014) -> en-dash (U+2013)
  quotes    : aspas retas -> curvas inteligentes; guillemets -> curvas
  ellipsis  : reticencias (...) -> U+2026 (preserva [...])
  all       : todas as rodadas acima em sequencia

Uso:
    python normalizar_tipografia.py --path DIR [--path DIR ...] [--dry-run]
                                    [--only em-dash|quotes|ellipsis|all]
                                    [--exclude-regex RE] [--report PATH]
                                    [--backup-dir DIR] [--no-backup]

Pelo menos um --path e obrigatorio.

Exclusoes built-in (diretorios): node_modules, .git, __pycache__,
qualquer diretorio comecando com `_backup_typografia_`.

Arquivos com `<!-- no-typo-fix -->` nas primeiras linhas sao pulados
integralmente.
"""
from __future__ import annotations
import argparse
import csv
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

EM_DASH = "—"
EN_DASH = "–"
LDQUO = "“"
RDQUO = "”"
LSQUO = "‘"
RSQUO = "’"
ELLIPSIS_CHAR = "…"

EXCLUDE_DIR_NAMES = {
    "node_modules",
    ".git",
    "__pycache__",
    ".venv",
    "venv",
}

EXT_TEXT = {".md", ".html", ".htm", ".txt"}

FENCE_RE = re.compile(r"^(\s*)(```|~~~)")
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
HTML_STYLE_SCRIPT_RE = re.compile(r"<(style|script)\b[^>]*>.*?</\1>", re.DOTALL | re.IGNORECASE)
HTML_TAG_RE = re.compile(r"<[^>]+>", re.DOTALL)
LITERAL_MARKER = "<!-- no-typo-fix -->"


def should_skip_dir(path: Path) -> bool:
    for part in path.parts:
        if part in EXCLUDE_DIR_NAMES:
            return True
        if part.startswith("_backup_typografia_"):
            return True
    return False


def should_skip_file(path: Path) -> bool:
    return path.suffix.lower() not in EXT_TEXT


# ---------- em-dash ----------

def _apply_em_dash_markdown(content: str) -> tuple[str, int, int]:
    lines = content.splitlines(keepends=True)
    out: list[str] = []
    in_fence = False
    fence_token: str | None = None
    subs = 0
    preserved = 0
    for raw in lines:
        m = FENCE_RE.match(raw)
        if m:
            token = m.group(2)
            if not in_fence:
                in_fence = True
                fence_token = token
            elif token == fence_token:
                in_fence = False
                fence_token = None
            preserved += raw.count(EM_DASH)
            out.append(raw)
            continue
        if in_fence:
            preserved += raw.count(EM_DASH)
            out.append(raw)
            continue
        placeholders: list[str] = []

        def stash(m: re.Match) -> str:
            placeholders.append(m.group(0))
            return f"\x00{len(placeholders)-1}\x00"

        protected = INLINE_CODE_RE.sub(stash, raw)
        protected = HTML_COMMENT_RE.sub(stash, protected)
        new = protected.replace(EM_DASH, EN_DASH)
        subs += protected.count(EM_DASH)

        def unstash(m: re.Match) -> str:
            return placeholders[int(m.group(1))]

        restored = re.sub(r"\x00(\d+)\x00", unstash, new)
        preserved += sum(p.count(EM_DASH) for p in placeholders)
        out.append(restored)
    return "".join(out), subs, preserved


def _apply_em_dash_html(content: str) -> tuple[str, int, int]:
    placeholders: list[str] = []

    def stash(m: re.Match) -> str:
        placeholders.append(m.group(0))
        return f"\x00{len(placeholders)-1}\x00"

    protected = HTML_STYLE_SCRIPT_RE.sub(stash, content)
    protected = HTML_COMMENT_RE.sub(stash, protected)
    subs = protected.count(EM_DASH)
    new = protected.replace(EM_DASH, EN_DASH)

    def unstash(m: re.Match) -> str:
        return placeholders[int(m.group(1))]

    restored = re.sub(r"\x00(\d+)\x00", unstash, new)
    preserved = sum(p.count(EM_DASH) for p in placeholders)
    return restored, subs, preserved


# ---------- aspas curvas ----------

def _smart_quotes_in_text(text: str) -> tuple[str, int]:
    subs = 0

    def repl_guillemets(m: re.Match) -> str:
        nonlocal subs
        subs += 1
        return LDQUO + m.group(1) + RDQUO

    text = re.sub(r"«(.*?)»", repl_guillemets, text, flags=re.DOTALL)

    result = []
    i = 0
    open_double = False
    while i < len(text):
        c = text[i]
        if c == '"':
            before = text[i - 1] if i > 0 else "\n"
            after = text[i + 1] if i + 1 < len(text) else "\n"
            is_open_ctx = before in (" ", "\t", "\n", "(", "[", EM_DASH, EN_DASH) or i == 0
            is_close_ctx = after in (" ", "\t", "\n", ",", ".", ";", ":", "!", "?", ")", "]", "") or i + 1 == len(text)
            if not open_double and is_open_ctx:
                result.append(LDQUO)
                open_double = True
                subs += 1
            elif open_double and is_close_ctx:
                result.append(RDQUO)
                open_double = False
                subs += 1
            else:
                result.append(c)
        else:
            result.append(c)
        i += 1
    text = "".join(result)

    result = []
    i = 0
    open_single = False
    while i < len(text):
        c = text[i]
        if c == "'":
            before = text[i - 1] if i > 0 else "\n"
            after = text[i + 1] if i + 1 < len(text) else "\n"
            is_open_ctx = before in (" ", "\t", "\n", "(", "[", EM_DASH, EN_DASH) or i == 0
            is_close_ctx = after in (" ", "\t", "\n", ",", ".", ";", ":", "!", "?", ")", "]", "") or i + 1 == len(text)
            if not open_single and is_open_ctx:
                result.append(LSQUO)
                open_single = True
                subs += 1
            elif open_single and is_close_ctx:
                result.append(RSQUO)
                open_single = False
                subs += 1
            else:
                result.append(c)
        else:
            result.append(c)
        i += 1
    return "".join(result), subs


def _has_quotes(text: str) -> bool:
    return '"' in text or "'" in text or "«" in text or "»" in text


def normalize_quotes_markdown(content: str) -> tuple[str, int, int]:
    if not _has_quotes(content):
        return content, 0, 0
    lines = content.splitlines(keepends=True)
    out: list[str] = []
    in_fence = False
    fence_token: str | None = None
    total_subs = 0
    preserved = 0
    for raw in lines:
        m = FENCE_RE.match(raw)
        if m:
            token = m.group(2)
            if not in_fence:
                in_fence = True
                fence_token = token
            elif token == fence_token:
                in_fence = False
                fence_token = None
            preserved += raw.count('"') + raw.count("'")
            out.append(raw)
            continue
        if in_fence:
            preserved += raw.count('"') + raw.count("'")
            out.append(raw)
            continue
        placeholders: list[str] = []

        def stash(m: re.Match) -> str:
            placeholders.append(m.group(0))
            return f"\x00{len(placeholders)-1}\x00"

        protected = INLINE_CODE_RE.sub(stash, raw)
        protected = HTML_COMMENT_RE.sub(stash, protected)
        new_text, subs = _smart_quotes_in_text(protected)
        total_subs += subs

        def unstash(m: re.Match) -> str:
            return placeholders[int(m.group(1))]

        restored = re.sub(r"\x00(\d+)\x00", unstash, new_text)
        preserved += sum(p.count('"') + p.count("'") for p in placeholders)
        out.append(restored)
    return "".join(out), total_subs, preserved


def normalize_quotes_html(content: str) -> tuple[str, int, int]:
    if not _has_quotes(content):
        return content, 0, 0

    placeholders: list[str] = []

    def stash(m: re.Match) -> str:
        placeholders.append(m.group(0))
        return f"\x00{len(placeholders)-1}\x00"

    protected = HTML_STYLE_SCRIPT_RE.sub(stash, content)
    protected = HTML_COMMENT_RE.sub(stash, protected)
    protected = HTML_TAG_RE.sub(stash, protected)

    new_text, subs = _smart_quotes_in_text(protected)

    def unstash(m: re.Match) -> str:
        return placeholders[int(m.group(1))]

    restored = re.sub(r"\x00(\d+)\x00", unstash, new_text)
    preserved = sum(p.count('"') + p.count("'") for p in placeholders)
    return restored, subs, preserved


# ---------- reticencias ----------

_ELLIPSIS_RE = re.compile(r"(?<!\[)\.\.\.(?!\])")


def _apply_ellipsis(text: str) -> tuple[str, int]:
    return _ELLIPSIS_RE.subn(ELLIPSIS_CHAR, text)


def normalize_ellipsis_markdown(content: str) -> tuple[str, int, int]:
    if "..." not in content:
        return content, 0, 0
    lines = content.splitlines(keepends=True)
    out: list[str] = []
    in_fence = False
    fence_token: str | None = None
    total_subs = 0
    preserved = 0
    for raw in lines:
        m = FENCE_RE.match(raw)
        if m:
            token = m.group(2)
            if not in_fence:
                in_fence = True
                fence_token = token
            elif token == fence_token:
                in_fence = False
                fence_token = None
            preserved += raw.count("...")
            out.append(raw)
            continue
        if in_fence:
            preserved += raw.count("...")
            out.append(raw)
            continue
        placeholders: list[str] = []

        def stash(m: re.Match) -> str:
            placeholders.append(m.group(0))
            return f"\x00{len(placeholders)-1}\x00"

        protected = INLINE_CODE_RE.sub(stash, raw)
        protected = HTML_COMMENT_RE.sub(stash, protected)
        new_text, subs = _apply_ellipsis(protected)
        total_subs += subs

        def unstash(m: re.Match) -> str:
            return placeholders[int(m.group(1))]

        restored = re.sub(r"\x00(\d+)\x00", unstash, new_text)
        preserved += sum(p.count("...") for p in placeholders)
        out.append(restored)
    return "".join(out), total_subs, preserved


def normalize_ellipsis_html(content: str) -> tuple[str, int, int]:
    if "..." not in content:
        return content, 0, 0

    placeholders: list[str] = []

    def stash(m: re.Match) -> str:
        placeholders.append(m.group(0))
        return f"\x00{len(placeholders)-1}\x00"

    protected = HTML_STYLE_SCRIPT_RE.sub(stash, content)
    protected = HTML_COMMENT_RE.sub(stash, protected)
    new_text, subs = _apply_ellipsis(protected)

    def unstash(m: re.Match) -> str:
        return placeholders[int(m.group(1))]

    restored = re.sub(r"\x00(\d+)\x00", unstash, new_text)
    preserved = sum(p.count("...") for p in placeholders)
    return restored, subs, preserved


# ---------- walker ----------

def walk_targets(roots: list[Path], exclude_re: re.Pattern | None) -> list[Path]:
    found: list[Path] = []
    for root in roots:
        if not root.exists():
            print(f"[skip] raiz inexistente: {root}", file=sys.stderr)
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dp = Path(dirpath)
            dirnames[:] = [
                d for d in dirnames
                if d not in EXCLUDE_DIR_NAMES and not d.startswith("_backup_typografia_")
            ]
            if should_skip_dir(dp):
                continue
            for fname in filenames:
                fp = dp / fname
                if should_skip_file(fp):
                    continue
                if exclude_re and exclude_re.search(str(fp)):
                    continue
                found.append(fp)
    return found


def backup_file(src: Path, backup_root: Path, anchor: Path) -> None:
    try:
        rel = src.relative_to(anchor)
    except ValueError:
        rel = Path(src.name)
    dst = backup_root / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def process(
    roots: list[Path],
    dry_run: bool,
    exclude_re: re.Pattern | None,
    backup_root: Path | None,
    report_path: Path | None,
    only: str = "em-dash",
) -> dict:
    stats: dict = {
        "total_files_scanned": 0,
        "literal_skipped": 0,
        "rows": [],
    }
    for key in ("em-dash", "quotes", "ellipsis"):
        stats[key] = {"files_with_hits": 0, "files_modified": 0, "total_subs": 0, "total_preserved": 0}

    run_em_dash = only in ("em-dash", "all")
    run_quotes = only in ("quotes", "all")
    run_ellipsis = only in ("ellipsis", "all")

    targets = walk_targets(roots, exclude_re)
    for fp in targets:
        stats["total_files_scanned"] += 1
        try:
            with fp.open("r", encoding="utf-8", errors="replace") as fh:
                content = fh.read()
        except OSError as exc:
            print(f"[warn] nao foi possivel ler {fp}: {exc}", file=sys.stderr)
            continue

        head = content[:2000]
        if LITERAL_MARKER in head:
            stats["literal_skipped"] += 1
            continue

        ext = fp.suffix.lower()
        is_html = ext in (".html", ".htm")
        current = content
        file_changed = False

        if run_em_dash and EM_DASH in current:
            stats["em-dash"]["files_with_hits"] += 1
            new, subs, preserved = (_apply_em_dash_html if is_html else _apply_em_dash_markdown)(current)
            if subs > 0:
                stats["em-dash"]["total_subs"] += subs
                stats["em-dash"]["total_preserved"] += preserved
                current = new
                file_changed = True
            stats["rows"].append([str(fp), "em-dash", subs, preserved, "ok" if subs else "all-preserved"])

        if run_quotes and _has_quotes(current):
            stats["quotes"]["files_with_hits"] += 1
            new, subs, preserved = (normalize_quotes_html if is_html else normalize_quotes_markdown)(current)
            if subs > 0:
                stats["quotes"]["total_subs"] += subs
                stats["quotes"]["total_preserved"] += preserved
                current = new
                file_changed = True
            stats["rows"].append([str(fp), "quotes", subs, preserved, "ok" if subs else "all-preserved"])

        if run_ellipsis and "..." in current:
            stats["ellipsis"]["files_with_hits"] += 1
            new, subs, preserved = (normalize_ellipsis_html if is_html else normalize_ellipsis_markdown)(current)
            if subs > 0:
                stats["ellipsis"]["total_subs"] += subs
                stats["ellipsis"]["total_preserved"] += preserved
                current = new
                file_changed = True
            stats["rows"].append([str(fp), "ellipsis", subs, preserved, "ok" if subs else "all-preserved"])

        if file_changed and not dry_run:
            if backup_root is not None:
                anchor = next((r for r in roots if r in fp.parents), roots[0])
                backup_file(fp, backup_root, anchor.parent if anchor.parent != anchor else anchor)
            with fp.open("w", encoding="utf-8", newline="") as fh:
                fh.write(current)
            for key in ("em-dash", "quotes", "ellipsis"):
                if any(r[0] == str(fp) and r[1] == key and r[2] > 0 for r in stats["rows"]):
                    stats[key]["files_modified"] += 1

    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        with report_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["arquivo", "rodada", "substituidas", "preservadas", "status"])
            writer.writerows(stats["rows"])
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", action="append", required=True, help="raiz a varrer (repetivel; obrigatorio)")
    parser.add_argument("--dry-run", action="store_true", help="apenas contar, nao gravar")
    parser.add_argument(
        "--only",
        choices=["em-dash", "quotes", "ellipsis", "all"],
        default="em-dash",
        help="tipo de normalizacao (default: em-dash)",
    )
    parser.add_argument("--exclude-regex", default=None, help="regex adicional para excluir caminhos")
    parser.add_argument("--report", default=None, help="caminho do CSV de relatorio")
    parser.add_argument("--backup-dir", default=None, help="diretorio de backup")
    parser.add_argument("--no-backup", action="store_true", help="nao criar backup")
    args = parser.parse_args(argv)

    roots = [Path(p).resolve() for p in args.path]
    exclude_re = re.compile(args.exclude_regex) if args.exclude_regex else None
    today = datetime.now().strftime("%Y%m%d")

    backup_root = None
    if not args.dry_run and not args.no_backup:
        if args.backup_dir:
            backup_root = Path(args.backup_dir)
        else:
            backup_root = roots[0] / f"_backup_typografia_{today}"
        backup_root.mkdir(parents=True, exist_ok=True)

    report_path = Path(args.report) if args.report else None

    stats = process(roots, args.dry_run, exclude_re, backup_root, report_path, only=args.only)

    dry_label = " (dry-run)" if args.dry_run else ""
    print()
    print("=== RESUMO ===")
    print(f"arquivos varridos      : {stats['total_files_scanned']}")
    print(f"arquivos literais pulos: {stats['literal_skipped']}")

    rodadas = ["em-dash", "quotes", "ellipsis"] if args.only == "all" else [args.only]
    for key in rodadas:
        s = stats[key]
        print(f"\n--- {key} ---")
        print(f"  arquivos com hits    : {s['files_with_hits']}")
        print(f"  arquivos modificados : {s['files_modified']}{dry_label}")
        print(f"  substituicoes        : {s['total_subs']}")
        print(f"  preservadas em codigo: {s['total_preserved']}")

    if report_path:
        print(f"\nrelatorio CSV          : {report_path}")
    if backup_root is not None:
        print(f"backup                 : {backup_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
