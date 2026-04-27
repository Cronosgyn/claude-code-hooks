#!/usr/bin/env python3
"""
Hook PreToolUse (Bash): Detecta comandos destrutivos e bloqueia via
permissao explicita na UI (hard block).

Modo interativo: retorna permissionDecision "ask" — forca prompt na UI.
Modo headless (-p): retorna "defer" — pausa para aprovacao externa.

Padroes detectados: rm -rf, rm -r, rmdir /s, format, diskpart,
shutdown, restart, git reset --hard, git push --force, git clean -f,
Remove-Item -Recurse -Force
"""
import sys
import io
import json
import re
import os

# Fix stdin encoding on Windows
if sys.stdin.encoding != 'utf-8':
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8')


PATTERNS = [
    r'\brm\s+(-\w*r\w*f|-\w*f\w*r)\b',  # rm -rf, rm -fr, rm -rfi, etc.
    r'\brm\s+-r\b',                        # rm -r
    r'\brmdir\s+/s\b',                     # rmdir /s (Windows)
    r'\bformat\s',                          # format C:
    r'\bdiskpart\b',                        # diskpart
    r'\bshutdown\b',                        # shutdown
    r'\brestart\b',                         # restart
    r'\bgit\s+reset\s+--hard\b',           # git reset --hard
    r'\bgit\s+push\s+.*--force\b',         # git push --force
    r'\bgit\s+push\s+-f\b',               # git push -f
    r'\bgit\s+clean\s+-\w*f',             # git clean -f, -fd, etc.
    r'Remove-Item.*-Recurse.*-Force',      # PowerShell destrutivo
    r'Remove-Item.*-Force.*-Recurse',      # PowerShell (ordem invertida)
]

COMPILED = re.compile('|'.join(PATTERNS), re.IGNORECASE)


def main():
    try:
        inp = json.load(sys.stdin)
    except Exception:
        return

    tool_name = inp.get("tool_name", "")
    if tool_name != "Bash":
        return

    command = inp.get("tool_input", {}).get("command", "")
    if not command:
        return

    match = COMPILED.search(command)
    if match:
        # Detecta modo headless pela variavel CLAUDE_HEADLESS ou flag -p
        is_headless = os.environ.get("CLAUDE_HEADLESS") == "1"
        decision = "defer" if is_headless else "ask"

        result = {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": decision,
                "permissionDecisionReason": (
                    f"Comando destrutivo detectado: '{match.group()}'. "
                    "Confirme antes de executar."
                )
            }
        }
        print(json.dumps(result))


if __name__ == "__main__":
    main()
