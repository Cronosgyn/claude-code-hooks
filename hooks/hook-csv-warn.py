#!/usr/bin/env python3
"""PreToolUse Write hook: alerta ao gerar CSV cru.

Em workflows de relatorios/planilhas, prefira .xlsx com openpyxl (formatacao,
larguras de coluna, cabecalhos em negrito) ao inves de CSV cru. CSV deve ser
usado apenas quando necessario para import/export especifico.

Nao bloqueia - emite reason via PreToolUse para o Claude reconsiderar.
"""
import io
import json
import sys
from pathlib import Path

if sys.stdin.encoding != 'utf-8':
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8')
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')


def main():
    try:
        inp = json.load(sys.stdin)
    except Exception:
        return
    tool_input = inp.get('tool_input') or {}
    file_path = tool_input.get('file_path') or ''
    if not file_path or Path(file_path).suffix.lower() != '.csv':
        return

    msg = (
        f'CSV cru sendo gerado em {Path(file_path).name}. '
        'Considere usar .xlsx com openpyxl (formatacao, cabecalhos em negrito, '
        'larguras de coluna). Use CSV apenas se necessario para import/export.'
    )
    out = {
        'hookSpecificOutput': {
            'hookEventName': 'PreToolUse',
            'additionalContext': msg,
        }
    }
    print(json.dumps(out, ensure_ascii=False))


if __name__ == '__main__':
    main()
