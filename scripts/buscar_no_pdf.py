#!/usr/bin/env python3
"""
Busca termos diretamente em PDF via PyMuPDF, retornando ID PJe e pagina.

Mais confiavel que converter para TXT + grep, pois:
- Sem problemas de encoding ou bytes nulos
- Extrai rodape PJe (Num. XXXXXXXXX - Pag. X) automaticamente
- Mostra contexto ao redor do termo encontrado

Uso:
    python buscar_no_pdf.py arquivo.pdf "termo1" "termo2" ...
    python buscar_no_pdf.py arquivo.pdf -f termos.txt  (um termo por linha)

Exemplos:
    python buscar_no_pdf.py processo.pdf "16/03/2017" "Joao da Silva"
    python buscar_no_pdf.py processo.pdf "termo1" "termo2" "termo3"

Dependencias: PyMuPDF (fitz)
"""

import sys
import os
import io
import re

# Forcar UTF-8 no stdout do Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import fitz


def extrair_rodape_pje(texto):
    """Extrai ID PJe do rodape da pagina (formato: Num. XXXXXXXXX - Pag. X)."""
    # Buscar padrao PJe
    matches = re.findall(r"Num\.\s*(\d+)\s*-\s*P.g\.\s*(\d+)", texto)
    if matches:
        num, pag = matches[-1]  # Ultimo match (rodape fica no final)
        return f"Num. {num} - Pag. {pag}"
    # Buscar padrao SEEU
    matches_seeu = re.findall(r"\[Seq\.\s*([\d.]+)\]", texto)
    if matches_seeu:
        return f"Seq. {matches_seeu[-1]}"
    return None


def buscar_no_pdf(caminho_pdf, termos, contexto=80, case_insensitive=False):
    """Busca termos no PDF e retorna resultados com ID PJe e contexto."""
    doc = fitz.open(caminho_pdf)
    total = len(doc)

    for termo in termos:
        print(f"=== {termo} ===")
        found = False
        termo_busca = termo.lower() if case_insensitive else termo

        for i in range(total):
            page = doc[i]
            text = page.get_text()
            text_busca = text.lower() if case_insensitive else text

            if termo_busca in text_busca:
                rodape = extrair_rodape_pje(text)
                id_fmt = f"[ID {rodape.split('Num. ')[1].split(' - ')[0]} - pag. {rodape.split('Pag. ')[1]}]" if rodape and "Num." in rodape else f"({rodape})" if rodape else "(sem ID)"

                idx = text_busca.find(termo_busca)
                ctx = text[max(0, idx - contexto):idx + len(termo) + contexto]
                ctx = ctx.replace("\n", " ").strip()

                print(f"  Pag PDF {i+1:>3} {id_fmt}")
                print(f"    ...{ctx}...")
                found = True

        if not found:
            print("  NAO ENCONTRADO")
        print()

    doc.close()


def main():
    if len(sys.argv) < 3:
        print("Uso: python buscar_no_pdf.py <arquivo.pdf> <termo1> [termo2] ...")
        print("     python buscar_no_pdf.py <arquivo.pdf> -f <termos.txt>")
        print("     python buscar_no_pdf.py <arquivo.pdf> -i <termo>  (case insensitive)")
        sys.exit(1)

    caminho = sys.argv[1]
    if not os.path.exists(caminho):
        print(f"ERRO: Arquivo nao encontrado: {caminho}")
        sys.exit(1)

    # Parsear argumentos
    termos = []
    case_insensitive = False
    i = 2
    while i < len(sys.argv):
        arg = sys.argv[i]
        if arg == "-f" and i + 1 < len(sys.argv):
            with open(sys.argv[i + 1], "r", encoding="utf-8") as f:
                termos.extend([l.strip() for l in f if l.strip()])
            i += 2
        elif arg == "-i":
            case_insensitive = True
            i += 1
        else:
            termos.append(arg)
            i += 1

    if not termos:
        print("ERRO: Nenhum termo informado.")
        sys.exit(1)

    print(f"Buscando {len(termos)} termo(s) em {os.path.basename(caminho)}...")
    print(f"{'(case insensitive)' if case_insensitive else ''}")
    print()
    buscar_no_pdf(caminho, termos, case_insensitive=case_insensitive)


if __name__ == "__main__":
    main()
