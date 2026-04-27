#!/usr/bin/env python3
"""
Hook SessionStart: Alerta sobre tamanho de MEMORY.md.

Limites oficiais Claude Code (fonte: code.claude.com/docs/en/memory):
- 200 linhas OU 25 KB, o que vier primeiro - conteudo alem e truncado
  no carregamento.

Meta interna sugerida: <= 195 linhas / <= 22 KB (margem de seguranca).

Resolve o caminho do MEMORY.md a partir do `cwd` enviado pelo Claude Code
no payload SessionStart, mapeando para o esquema padrao
~/.claude/projects/<project-slug>/memory/MEMORY.md
(o slug e o cwd com `:`/`/`/`\` substituidos por `-`).
"""
import os
import sys
import io
import json
import re

if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
if sys.stdin.encoding != "utf-8":
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8")

LIMITE_LINHAS_HARD = 200
LIMITE_BYTES_HARD = 25 * 1024
META_LINHAS = 195
META_BYTES = 22 * 1024


def slugify_cwd(cwd: str) -> str:
    """Converte cwd no slug usado pelo Claude Code: separadores -> '-'."""
    s = cwd.replace("\\", "/").rstrip("/")
    s = re.sub(r"[:/]", "-", s)
    return s


def localizar_memory(cwd: str) -> str:
    home = os.path.expanduser("~")
    slug = slugify_cwd(cwd)
    return os.path.join(home, ".claude", "projects", slug, "memory", "MEMORY.md")


def main():
    try:
        inp = json.load(sys.stdin)
    except Exception:
        inp = {}

    cwd = inp.get("cwd") or os.getcwd()
    memory_path = localizar_memory(cwd)
    if not os.path.isfile(memory_path):
        return

    try:
        with open(memory_path, "rb") as f:
            data = f.read()
    except Exception:
        return

    bytes_total = len(data)
    linhas = data.count(b"\n") + (0 if data.endswith(b"\n") else 1)

    excede_hard = linhas > LIMITE_LINHAS_HARD or bytes_total > LIMITE_BYTES_HARD
    excede_meta = linhas > META_LINHAS or bytes_total > META_BYTES

    if not excede_meta:
        return

    severidade = "ALERTA CRITICO" if excede_hard else "AVISO"
    margem_l = LIMITE_LINHAS_HARD - linhas
    margem_b = LIMITE_BYTES_HARD - bytes_total

    partes = [
        f"[{severidade}] MEMORY.md atual: {linhas} linhas / {bytes_total/1024:.1f} KB.",
        f"Limite oficial Claude Code: {LIMITE_LINHAS_HARD} linhas OU {LIMITE_BYTES_HARD//1024} KB (o que vier primeiro).",
        f"Meta interna: <= {META_LINHAS} linhas / <= {META_BYTES//1024} KB.",
    ]

    if excede_hard:
        partes.append(
            "ARQUIVO TRUNCADO no carregamento - conteudo apos o limite NAO esta disponivel. "
            "Avisar o usuario no PRIMEIRO turno antes de qualquer outra acao e propor compactacao."
        )
    else:
        partes.append(
            f"Proximo do teto (margem: {margem_l} linhas / {margem_b/1024:.1f} KB). "
            "Avisar o usuario no PRIMEIRO turno e sugerir compactacao preventiva."
        )

    print(" ".join(partes))


if __name__ == "__main__":
    main()
