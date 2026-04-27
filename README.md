# claude-code-hooks

Hooks e utilitarios para [Claude Code](https://docs.claude.com/en/docs/claude-code) focados em workflows de redacao profissional (juridica, academica, tecnica) em portugues.

## Hooks (Claude Code)

| Hook | Evento | O que faz |
|------|--------|-----------|
| `hook-emdash-bloqueante.py` | PreToolUse Write/Edit | Bloqueia em-dash (U+2014) em `.html/.docx/.md/.txt`. Forca en-dash (U+2013), padrao tipografico correto para travessao em portugues. |
| `hook-destructive-guard.py` | PreToolUse Bash | Detecta comandos destrutivos (`rm -rf`, `git reset --hard`, `git push --force`, `Remove-Item -Recurse -Force`, `format`, `diskpart`, `shutdown`) e exige confirmacao explicita via UI (modo interativo) ou pausa para aprovacao externa (modo headless `-p`). |
| `hook-csv-warn.py` | PreToolUse Write | Avisa quando o Claude vai gerar `.csv` cru, sugerindo `.xlsx` formatado com openpyxl. Nao bloqueia. |

### Instalacao

Adicione ao `~/.claude/settings.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          { "type": "command", "command": "python /caminho/para/hooks/hook-emdash-bloqueante.py" },
          { "type": "command", "command": "python /caminho/para/hooks/hook-csv-warn.py" }
        ]
      },
      {
        "matcher": "Bash",
        "hooks": [
          { "type": "command", "command": "python /caminho/para/hooks/hook-destructive-guard.py" }
        ]
      }
    ]
  }
}
```

## Scripts utilitarios

### `scripts/pdf_para_txt.py`

Conversor PDF para TXT com **OCR seletivo**: extrai texto nativo onde existe e aplica Tesseract OCR (lang=por) apenas em paginas que sao imagem pura. Inclui:

- Deteccao de orientacao via Tesseract OSD (rotaciona paginas deitadas)
- Tiling automatico para imagens grandes (>8000px) que excedem limite do Tesseract
- Filtro de cabecalho/rodape de sistemas processuais brasileiros (PJe, SEEU, Projudi, ePol)
- Modo "armadilha" para PDFs escaneados com overlay textual nativo (cabecalho que engana OCR seletivo)

```bash
python scripts/pdf_para_txt.py arquivo.pdf
python scripts/pdf_para_txt.py pasta_com_pdfs/
```

Dependencias: `PyMuPDF`, `pytesseract`, `Pillow`. Tesseract OCR instalado com `por.traineddata`.

### `scripts/html_para_pdf.py`

Converte HTML para PDF via Edge/Chrome headless, **contornando bug** de escrita em caminhos com acentos (`ERR_ACCESS_DENIED 0x5` ao gravar PDF em `Saude/`, `Producao/`, etc.). Workaround: gera em `~/Downloads/temp-conv-*.pdf` e move com `shutil`.

```bash
python scripts/html_para_pdf.py entrada.html [saida.pdf] [--abrir]
```

## Licenca

MIT. Veja [LICENSE](./LICENSE).

## Contribuicoes

Issues e PRs benvindos. Estes hooks foram extraidos de um workflow real de producao
(redacao juridica em portugues brasileiro) e generalizados.
