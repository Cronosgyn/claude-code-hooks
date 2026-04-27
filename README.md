# claude-code-toolkit

Hooks e utilitarios para [Claude Code](https://docs.claude.com/en/docs/claude-code) focados em workflows de redacao profissional (juridica, academica, tecnica) em portugues.

## Hooks (Claude Code)

| Hook | Evento | O que faz |
|------|--------|-----------|
| `hook-emdash-bloqueante.py` | PreToolUse Write/Edit | Bloqueia em-dash (U+2014) em `.html/.docx/.md/.txt`. Forca en-dash (U+2013), padrao tipografico correto para travessao em portugues. |
| `hook-destructive-guard.py` | PreToolUse Bash | Detecta comandos destrutivos (`rm -rf`, `git reset --hard`, `git push --force`, `Remove-Item -Recurse -Force`, `format`, `diskpart`, `shutdown`) e exige confirmacao explicita. |
| `hook-csv-warn.py` | PreToolUse Write | Avisa quando o Claude vai gerar `.csv` cru, sugerindo `.xlsx` formatado. Nao bloqueia. |
| `hook-chrome-pdf-guard.py` | PreToolUse Bash | Bloqueia `chrome --headless --print-to-pdf` quando o caminho contem acentos (bug ERR_ACCESS_DENIED). Orienta usar `html_para_pdf.py`. |
| `hook-read-guard.py` | PreToolUse Read | Bloqueia leitura direta de PDFs >500KB (forca conversao via `pdf_para_txt.py`); detecta `.html` que sao PDFs binarios disfarcados. |
| `hook-memory-size-guard.py` | SessionStart | Alerta quando MEMORY.md ultrapassa 195 linhas / 22KB (margem para o limite oficial de 200/25KB). |

### Instalacao

Adicione ao `~/.claude/settings.json`:

```json
{
  "hooks": {
    "SessionStart": [
      { "hooks": [{ "type": "command", "command": "python /caminho/hooks/hook-memory-size-guard.py" }] }
    ],
    "PreToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          { "type": "command", "command": "python /caminho/hooks/hook-emdash-bloqueante.py" },
          { "type": "command", "command": "python /caminho/hooks/hook-csv-warn.py" }
        ]
      },
      {
        "matcher": "Read",
        "hooks": [
          { "type": "command", "command": "python /caminho/hooks/hook-read-guard.py" }
        ]
      },
      {
        "matcher": "Bash",
        "hooks": [
          { "type": "command", "command": "python /caminho/hooks/hook-destructive-guard.py" },
          { "type": "command", "command": "python /caminho/hooks/hook-chrome-pdf-guard.py" }
        ]
      }
    ]
  }
}
```

## Scripts utilitarios

### `scripts/pdf_para_txt.py`
OCR seletivo: extrai texto nativo onde existe e aplica Tesseract (lang=por) apenas em paginas-imagem. Inclui deteccao de orientacao, tiling para imagens grandes (>8000px), filtro de cabecalho/rodape de sistemas processuais brasileiros (PJe, SEEU, Projudi, ePol).

```bash
python scripts/pdf_para_txt.py arquivo.pdf
```

### `scripts/html_para_pdf.py`
Converte HTML para PDF via Edge/Chrome headless contornando bug `ERR_ACCESS_DENIED 0x5` em caminhos com acentos. Workaround: gera em `~/Downloads` e move com `shutil`.

```bash
python scripts/html_para_pdf.py entrada.html [saida.pdf] [--abrir]
```

### `scripts/buscar_no_pdf.py`
Full-text search em PDF via PyMuPDF, retornando ID PJe / Sequencia SEEU + numero de pagina + contexto. Mais confiavel que `pdftotext | grep` (sem problemas de encoding).

```bash
python scripts/buscar_no_pdf.py processo.pdf "termo1" "termo2"
python scripts/buscar_no_pdf.py processo.pdf -f termos.txt -i
```

### `scripts/normalizar_tipografia.py`
Normalizador de tipografia em massa para `.md/.html/.txt`: em-dash -> en-dash, aspas retas -> aspas curvas, `...` -> `…`. Preserva blocos de codigo, comentarios HTML, atributos de tags. Backup automatico.

```bash
python scripts/normalizar_tipografia.py --path ./docs --only all --dry-run
```

## Dependencias

```bash
pip install PyMuPDF pytesseract Pillow
```

E [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) com `por.traineddata` (apenas para `pdf_para_txt.py`).

## Licenca

MIT. Veja [LICENSE](./LICENSE).

## Contribuicoes

Issues e PRs benvindos. Estes hooks foram extraidos de um workflow real de producao
(redacao juridica em portugues brasileiro) e generalizados.
