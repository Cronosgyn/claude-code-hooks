#!/usr/bin/env python3
"""
Hook PreToolUse (Bash): Bloqueia chamadas a Chrome/Edge headless com
--print-to-pdf quando o caminho do HTML de entrada OU do PDF de saida
contiver caracteres acentuados - condicao sabidamente incompativel com
o binario headless (retorna "Acesso negado" silenciosamente, ERR 0x5).

Solucao: orientar uso do wrapper `html_para_pdf.py` (incluido neste repo
em scripts/), que faz o workaround de forma transparente (copia para
~/Downloads, gera PDF la, move para destino final, limpa temporarios).
"""
import sys
import io
import json
import re
import os
import unicodedata

if sys.stdin.encoding != 'utf-8':
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8')


BROWSER_RE = re.compile(r"(?:chrome\.exe|msedge\.exe|chromium)", re.IGNORECASE)
PRINT_PDF_RE = re.compile(r"--print-to-pdf(?:=([^\s\"']+|\"[^\"]*\"|'[^']*'))?", re.IGNORECASE)


def tem_acento(texto: str) -> bool:
    for ch in texto:
        if unicodedata.category(unicodedata.normalize("NFD", ch)[-1]) == "Mn":
            return True
        if ord(ch) > 127 and unicodedata.category(ch).startswith("L"):
            return any(
                unicodedata.category(c) == "Mn"
                for c in unicodedata.normalize("NFD", ch)
            )
    return False


def main():
    try:
        inp = json.load(sys.stdin)
    except Exception:
        return

    if inp.get("tool_name") != "Bash":
        return

    cmd = inp.get("tool_input", {}).get("command", "")
    if not cmd:
        return

    if not BROWSER_RE.search(cmd):
        return
    if "--headless" not in cmd.lower():
        return
    m = PRINT_PDF_RE.search(cmd)
    if not m:
        return

    suspeitos = []
    if m.group(1):
        suspeitos.append(m.group(1).strip('"').strip("'"))
    tokens = cmd.split()
    if tokens:
        ultimo = tokens[-1].strip('"').strip("'")
        suspeitos.append(ultimo)

    acentuados = [p for p in suspeitos if tem_acento(p)]
    if not acentuados:
        return

    is_headless = os.environ.get("CLAUDE_HEADLESS") == "1"
    decision = "deny" if not is_headless else "defer"

    motivo = (
        "Chrome/Edge headless NAO grava PDF em caminhos com acentos "
        "(bug conhecido - ERR_ACCESS_DENIED 0x5).\n"
        f"Caminho(s) problematico(s): {', '.join(acentuados)}\n\n"
        "Use o wrapper que automatiza o workaround:\n"
        "  python html_para_pdf.py <entrada.html> <saida.pdf> [--abrir]\n\n"
        "Ele copia para ~/Downloads (sem acentos), gera o PDF la, e move "
        "para o destino final com acentos."
    )

    result = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": motivo,
        }
    }
    print(json.dumps(result))


if __name__ == "__main__":
    main()
