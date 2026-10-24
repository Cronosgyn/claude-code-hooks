# claude-code-toolkit

Hooks e utilitários para o [Claude Code](https://docs.claude.com/en/docs/claude-code) voltados a fluxos de redação profissional (jurídica, acadêmica, técnica) em português.

Projeto irmão: [juris-oficial](https://github.com/carlos-jus/juris-oficial) – pesquisa de jurisprudência nas fontes oficiais dos tribunais (STF, STJ, TNU, TRF1 a TRF6, Turmas Recursais e TRUs).

## Hooks (Claude Code)

| Hook | Evento | O que faz |
|------|--------|-----------|
| `hook-emdash-bloqueante.py` | PreToolUse Write/Edit | Bloqueia o travessão longo (em-dash, U+2014) em `.html/.docx/.md/.txt` e exige o meia-risca (en-dash, U+2013). |
| `hook-destructive-guard.py` | PreToolUse Bash | Detecta comandos destrutivos (`rm -rf`, `git reset --hard`, `git push --force`, `Remove-Item -Recurse -Force`, `format`, `diskpart`, `shutdown`) e exige confirmação explícita. |
| `hook-csv-warn.py` | PreToolUse Write | Avisa quando o Claude vai gerar `.csv` cru e sugere `.xlsx` formatado. Não bloqueia. |
| `hook-chrome-pdf-guard.py` | PreToolUse Bash | Bloqueia `chrome --headless --print-to-pdf` quando o caminho tem acentos (defeito `ERR_ACCESS_DENIED`) e orienta usar `html_para_pdf.py`. |
| `hook-read-guard.py` | PreToolUse Read | Bloqueia a leitura direta de PDFs acima de 500 KB (que trava a sessão) e manda converter com `pdf_para_txt.py`; detecta `.html` que na verdade são PDFs. |
| `hook-memory-size-guard.py` | SessionStart | Alerta quando o `MEMORY.md` passa de 195 linhas ou 22 KB (margem para o limite oficial de 200 linhas / 25 KB). |

### Instalação

Acrescente ao `~/.claude/settings.json`:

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

## Scripts utilitários

### `scripts/pdf_para_txt.py`
OCR seletivo: extrai o texto nativo onde ele existe e aplica o Tesseract (idioma `por`) só nas páginas que são imagem. Detecta a orientação da página, divide imagens grandes (acima de 8.000 px) e filtra cabeçalhos e rodapés dos sistemas processuais brasileiros (PJe, SEEU, Projudi, ePol).

```bash
python scripts/pdf_para_txt.py arquivo.pdf
```

### `scripts/html_para_pdf.py`
Converte HTML em PDF pelo Edge/Chrome em modo headless, contornando o defeito `ERR_ACCESS_DENIED 0x5` em caminhos com acentos (gera em `~/Downloads` e move com `shutil`).

```bash
python scripts/html_para_pdf.py entrada.html [saida.pdf] [--abrir]
```

### `scripts/buscar_no_pdf.py`
Busca textual em PDF pelo PyMuPDF, devolvendo o ID do PJe ou a Sequência do SEEU, o número da página e o contexto. Mais confiável que `pdftotext | grep` (sem problemas de codificação).

```bash
python scripts/buscar_no_pdf.py processo.pdf "termo1" "termo2"
python scripts/buscar_no_pdf.py processo.pdf -f termos.txt -i
```

### `scripts/normalizar_tipografia.py`
Normaliza a tipografia em massa em `.md/.html/.txt`: em-dash → en-dash, aspas retas → aspas curvas, `...` → `…`. Preserva blocos de código, comentários HTML e atributos de tags. Faz backup automático.

```bash
python scripts/normalizar_tipografia.py --path ./docs --only all --dry-run
```

## Dependências

```bash
pip install PyMuPDF pytesseract Pillow
```

E o [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) com `por.traineddata` (só para o `pdf_para_txt.py`).

## Licença

MIT. Veja [LICENSE](./LICENSE).

## Contribuições

*Issues* e *pull requests* são bem-vindos. Estes hooks foram extraídos de um fluxo real de produção (redação jurídica em português do Brasil) e generalizados.
