#!/usr/bin/env python3
"""
Hook PreToolUse (Read): Consolidado.

1. Bloqueia leitura direta de PDFs >500KB (forca conversao via pdf_para_txt.py).
   PDFs grandes podem estourar o contexto e/ou retornar lixo se forem escaneados.
2. Detecta arquivos .html que sao na verdade PDFs binarios (armadilha comum em
   sistemas processuais como Projudi/TJGO, que servem PDFs com extensao .html).
"""
import sys
import io
import json
import os

if sys.stdin.encoding != 'utf-8':
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8')


def main():
    try:
        inp = json.load(sys.stdin)
    except Exception:
        return

    tool_name = inp.get("tool_name", "")
    if tool_name != "Read":
        return

    file_path = inp.get("tool_input", {}).get("file_path", "")
    if not file_path:
        return

    if not os.path.exists(file_path):
        return

    _, ext = os.path.splitext(file_path)
    ext_lower = ext.lower()

    if ext_lower not in (".pdf", ".html"):
        return

    # Guard 1: PDF >500KB
    if ext_lower == ".pdf":
        size = os.path.getsize(file_path)
        if size > 512000:
            is_headless = os.environ.get("CLAUDE_HEADLESS") == "1"
            decision = "defer" if is_headless else "ask"
            print(json.dumps({
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": decision,
                    "permissionDecisionReason": (
                        f"PDF com {size // 1024}KB (>500KB). "
                        f'Converter antes: python pdf_para_txt.py "{file_path}" '
                        "e ler o .txt gerado. Confirme para ler direto mesmo assim."
                    ),
                }
            }))
        return

    # Guard 2: .html que e PDF binario
    if ext_lower == ".html":
        try:
            with open(file_path, 'rb') as f:
                header = f.read(5)
        except Exception:
            return

        if header == b'%PDF-':
            pdf_path = file_path.rsplit('.', 1)[0] + '.pdf'
            print(json.dumps({
                "systemMessage": (
                    f"ARMADILHA: '{os.path.basename(file_path)}' tem extensao .html "
                    f"mas e um PDF binario (comeca com %PDF). "
                    f'Renomeie e converta: cp "{file_path}" "{pdf_path}" && '
                    f'python pdf_para_txt.py "{pdf_path}". '
                    "PARE e pergunte ao usuario antes de prosseguir."
                )
            }))


if __name__ == "__main__":
    main()
