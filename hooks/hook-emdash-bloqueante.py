#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hook PreToolUse (Write|Edit): bloqueia em-dash em documentos.

Travessao deve ser SEMPRE en-dash (U+2013, -) e NUNCA em-dash (U+2014, -).
Aplica a .html/.docx/.md/.txt. Outros arquivos (codigo, JSON, etc.) passam
livres - podem conter em-dash em strings/comentarios legitimos.

Saida:
  exit 0  -> libera a ferramenta
  exit 2  -> bloqueia a ferramenta, mensagem no stderr e enviada ao Claude

Falha silenciosamente em qualquer excecao (nunca trava escrita por bug do hook).
"""
import sys
import json
import os


BLOCKED_EXTS = {'.html', '.docx', '.md', '.txt'}
EMDASH = '—'   # -
MDASH_ENTITY = '&mdash;'


def main():
    try:
        raw = sys.stdin.buffer.read()
        inp = json.loads(raw.decode('utf-8', errors='replace'))
    except Exception:
        sys.exit(0)

    tool_name = inp.get("tool_name", "") or ""
    tool_input = inp.get("tool_input", {}) or {}

    file_path = tool_input.get("file_path", "") or ""
    _, ext = os.path.splitext(file_path)
    if ext.lower() not in BLOCKED_EXTS:
        sys.exit(0)

    if tool_name == "Write":
        content = tool_input.get("content", "") or ""
    elif tool_name == "Edit":
        content = tool_input.get("new_string", "") or ""
    else:
        sys.exit(0)

    if EMDASH in content or MDASH_ENTITY in content:
        sys.stderr.write(
            "BLOQUEADO: travessao em-dash ('—' U+2014 ou &mdash;) encontrado em "
            + os.path.basename(file_path)
            + ". Em peticoes/despachos/documentos (.html/.docx/.md/.txt), usar SEMPRE "
            + "en-dash ('–' U+2013 ou &ndash;). Substituir todas as ocorrencias "
            + "de '—' por '–' e repetir a operacao."
        )
        sys.exit(2)

    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
