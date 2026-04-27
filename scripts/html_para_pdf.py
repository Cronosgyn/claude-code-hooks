#!/usr/bin/env python3
"""
html_para_pdf.py - Converte HTML em PDF via Edge/Chrome headless,
abstraindo o bug de escrita em caminhos com acentos.

Bug conhecido:
  Chrome/Edge headless retornam "Acesso negado" (ERR 0x5) ao tentar gravar
  PDF em diretorio cujo caminho contenha caracteres acentuados (ex: "Saude/").
  URL-encoding o argumento NAO resolve - o binario crasha silenciosamente.

Workaround (automatizado por este script):
  1. Copia o HTML para ~/Downloads/temp-conv-<timestamp>.html
  2. Gera PDF em ~/Downloads/temp-conv-<timestamp>.pdf
  3. Move PDF para o destino final (acentos OK para `mv`)
  4. Remove o HTML temporario
  5. Se --abrir: abre o PDF no visualizador padrao

Uso:
  python html_para_pdf.py entrada.html [saida.pdf] [--abrir]

Se saida.pdf nao for fornecido, usa o mesmo nome do HTML trocando .html por .pdf.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path


EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def escolher_browser() -> str:
    for candidato in (EDGE, CHROME):
        if os.path.exists(candidato):
            return candidato
    sys.exit("erro: nem Edge nem Chrome encontrados nos caminhos padrao.")


def html_para_pdf(html: Path, pdf: Path, abrir: bool = False) -> None:
    if not html.exists():
        sys.exit(f"erro: HTML nao encontrado: {html}")

    downloads = Path.home() / "Downloads"
    downloads.mkdir(exist_ok=True)

    ts = int(time.time() * 1000)
    tmp_html = downloads / f"temp-conv-{ts}.html"
    tmp_pdf = downloads / f"temp-conv-{ts}.pdf"

    try:
        shutil.copy2(html, tmp_html)
        browser = escolher_browser()
        url = "file:///" + urllib.parse.quote(str(tmp_html).replace("\\", "/"))
        cmd = [
            browser,
            "--headless",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={tmp_pdf}",
            url,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if not tmp_pdf.exists():
            sys.stderr.write(proc.stderr + "\n")
            sys.exit(f"erro: browser headless falhou. Exit={proc.returncode}")

        pdf.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(tmp_pdf), str(pdf))
        print(f"ok: PDF gerado em {pdf}")

        if abrir:
            os.startfile(str(pdf))  # type: ignore[attr-defined]
    finally:
        if tmp_html.exists():
            tmp_html.unlink()
        if tmp_pdf.exists():
            tmp_pdf.unlink()


def main() -> None:
    ap = argparse.ArgumentParser(description="HTML para PDF (workaround acentos)")
    ap.add_argument("html", type=Path, help="caminho do HTML de entrada")
    ap.add_argument("pdf", type=Path, nargs="?", help="caminho do PDF de saida (padrao: mesmo do HTML)")
    ap.add_argument("--abrir", action="store_true", help="abrir o PDF gerado")
    args = ap.parse_args()

    pdf = args.pdf or args.html.with_suffix(".pdf")
    html_para_pdf(args.html.resolve(), pdf.resolve(), args.abrir)


if __name__ == "__main__":
    main()
