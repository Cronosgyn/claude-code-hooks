#!/usr/bin/env python3
"""
Conversor PDF para TXT inteligente com OCR seletivo.

Extrai texto nativo de páginas com texto e aplica OCR (Tesseract)
apenas nas páginas que são imagem pura. Tudo automático.

Uso:
    python pdf_para_txt.py arquivo.pdf
    python pdf_para_txt.py arquivo1.pdf arquivo2.pdf
    python pdf_para_txt.py pasta_com_pdfs/

Dependências: PyMuPDF (fitz), pytesseract, Pillow
Tesseract OCR instalado com idioma português (por.traineddata)
"""

import sys
import os
import io
import re
import time

# Forçar UTF-8 no stdout do Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import fitz  # PyMuPDF
import pytesseract
from PIL import Image
from io import BytesIO
from pathlib import Path

# Configurar caminho do Tesseract no Windows
TESSERACT_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
]
for path in TESSERACT_PATHS:
    if os.path.exists(path):
        pytesseract.pytesseract.tesseract_cmd = path
        break

# Limiar: página com menos caracteres que isso é considerada "imagem"
LIMIAR_TEXTO = 30

# Padrões de cabeçalho/rodapé que NÃO contam como conteúdo real
# Inclui PJe, ePol/PF e SEEU
PADROES_CABECALHO_RODAPE = [
    # PJe
    "Documento id",
    "Num.",
    "Assinado eletronicamente por",
    "pje1g.trf1.jus.br",
    "pje2g.trf1.jus.br",
    "pje.trf1.jus.br",
    "ConsultaDocumento",
    "Número do documento:",
    "Numero do documento:",
    # ePol / Polícia Federal (carimbos de autenticação sobre páginas escaneadas)
    "Autenticado por Escrivao",
    "Autenticado por Escrivão",
    "servicos.pf.gov.br/assinatura",
    "SR/PF/GO",
    "SR/PF/",
    # Assinaturas digitais genéricas
    "Documento eletrônico assinado em",
    "Documento eletronico assinado em",
    "Documento assinado digitalmente",
    # SEEU (rodapé presente em TODA página do inteiro teor – engana OCR seletivo)
    "Validação em https://seeu",
    "Validacao em https://seeu",
    "SEEU - Processo:",
    "seeu.pje.jus.br",
    "Assinado digitalmente por",
    "certificado por SEEU",
    # Projudi / TJGO (metadados sobre páginas escaneadas de processos estaduais)
    "projudi.tjgo.jus.br",
    "Localizar pelo código:",
    "Localizar pelo codigo:",
    "Documento Assinado e Publicado Digitalmente",
    "Tribunal de Justiça do Estado de Goiás",
    "Tribunal de Justica do Estado de Goias",
    # Projudi genérico (outros estados que usam Projudi)
    "projudi.",
]


def linha_e_marcador(linha):
    """Detecta linhas que são apenas marcadores (não conteúdo real):
    - Padrões de cabeçalho/rodapé conhecidos
    - 'Fl. 123' ou 'Fls. 123' (numeração de folha)
    - Números de procedimento: '2025.0014972', '08295.003677/2025-18'
    - Linhas muito curtas (< 10 chars) que são só números/pontuação
    """
    linha_lower = linha.lower().strip()
    # Padrões conhecidos
    if any(pad.lower() in linha_lower for pad in PADROES_CABECALHO_RODAPE):
        return True
    # Numeração de folha: "Fl. 141", "Fls. 47", "FL 123"
    if re.match(r'^fls?\.?\s*\d+', linha_lower):
        return True
    # Numeração de página SEEU: "Página 123", "Pagina 123"
    if re.match(r'^p[aá]gina\s*\d+', linha_lower):
        return True
    # Referência de sequência SEEU: "[1.2] CONVERSÃO DE AUTOS..."
    if re.match(r'^\[\d+\.?\d*\]', linha.strip()):
        return True
    # Números de procedimento/IPL: "2025.0014972", "08295.003677/2025-18"
    if re.match(r'^[\d./\-]+$', linha.strip()):
        return True
    # Projudi: "Processo: 5319277-21.2021.8.09.0149"
    if re.match(r'^processo:\s*\d{5,}', linha_lower):
        return True
    # Projudi: "Movimentacao 29 : Juntada de Documento"
    if re.match(r'^movimenta[cç][aã]o\s*\d+', linha_lower):
        return True
    # Projudi: "Arquivo 3 : laudo_ic3.pdf"
    if re.match(r'^arquivo\s*\d+\s*:', linha_lower):
        return True
    # Projudi: "Usuário:  - Data: 14/08/2023 16:22:26" ou "Usuario:"
    if re.match(r'^usu[aá]rio:', linha_lower):
        return True
    # Projudi: "Assinado por NOME_COMPLETO" (case-insensitive no início)
    if re.match(r'^assinado por\s+\w', linha_lower):
        return True
    # Projudi/generico: "Valor: R$" (campo vazio ou com valor)
    if re.match(r'^valor:\s*r\$', linha_lower):
        return True
    # Projudi: tipo de processo "PROCESSO CRIMINAL -> Procedimento Comum..."
    if 'processo criminal ->' in linha_lower or 'procedimento comum' in linha_lower:
        return True
    # Projudi: nome de vara/comarca "TRINDADE - 2ª VARA CRIMINAL", "GOIANIA - 11ª VARA..."
    if re.match(r'^[a-záéíóúâêôãõç\s]+ - \d+[ªº°]?\s*(vara|juizado)', linha_lower):
        return True
    # Projudi: nome de comarca sem número de vara "TRINDADE - 2ª Vara Criminal"
    if re.match(r'^[a-záéíóúâêôãõç\s]+ - .*vara\b', linha_lower):
        return True
    # Linhas muito curtas (< 8 chars) – geralmente resíduos
    if len(linha.strip()) < 8:
        return True
    return False


def texto_e_apenas_cabecalho(texto):
    """Detecta se o texto extraído é apenas cabeçalho/rodapé/marcadores (PDF escaneado com overlay)."""
    linhas = [l.strip() for l in texto.split("\n") if l.strip()]
    if not linhas:
        return True
    linhas_conteudo = 0
    for linha in linhas:
        if not linha_e_marcador(linha):
            linhas_conteudo += 1
    # Se menos de 2 linhas de conteúdo real, é só cabeçalho/marcadores
    return linhas_conteudo < 2


def pagina_tem_texto(pagina):
    """Verifica se uma página tem texto nativo extraível (não apenas cabeçalho PJe)."""
    texto = pagina.get_text("text").strip()
    if len(texto) <= LIMIAR_TEXTO:
        return False, texto
    # Detectar armadilha: texto nativo que é só cabeçalho/rodapé do PJe
    if texto_e_apenas_cabecalho(texto):
        return False, texto
    return True, texto


def detectar_e_corrigir_orientacao(img):
    """Detecta orientação do texto e gira a imagem se necessário.
    Tesseract OSD retorna 'rotate' = graus clockwise para corrigir.
    PIL rotate() gira anti-horário, então usamos ângulo negativo."""
    try:
        osd = pytesseract.image_to_osd(img, output_type=pytesseract.Output.DICT)
        angulo = osd.get("rotate", 0)
        confianca = osd.get("orientation_conf", 0)
        if angulo and angulo != 0 and confianca > 1.0:
            # PIL rotate anti-horário, Tesseract clockwise -> negar
            img = img.rotate(-angulo, expand=True)
        return img, angulo
    except Exception:
        # OSD pode falhar em páginas com pouco texto – seguir sem rotação
        return img, 0


def ocr_pagina(pagina, dpi=300):
    """Renderiza página como imagem, corrige orientação e aplica OCR.

    Trata imagens muito altas (ex: screenshots do SIS/FireShot salvos como PDF de
    página única) que excedem limites do Tesseract e da PIL (>89MB de pixels).
    Nesses casos, divide a imagem em tiles verticais com overlap e faz OCR em cada
    tile separadamente, concatenando os resultados.
    """
    # Limite máximo de pixels em qualquer dimensão aceito pelo Tesseract
    # (ImageTooLargeError ocorre acima de ~10.000px com DPI 300)
    LIMITE_PIXELS = 8000

    mat = fitz.Matrix(dpi / 72, dpi / 72)
    pix = pagina.get_pixmap(matrix=mat)
    img = Image.open(BytesIO(pix.tobytes("png")))

    # Verificar se a imagem excede o limite do Tesseract
    largura, altura = img.size
    if largura > LIMITE_PIXELS or altura > LIMITE_PIXELS:
        # Dividir em tiles verticais com overlap de 100px para não cortar palavras
        textos_tiles = []
        tile_h = LIMITE_PIXELS - 100  # altura de cada tile com margem
        n_tiles = max(1, -(-altura // tile_h))  # divisão inteira para cima (ceil)
        for i in range(n_tiles):
            top = i * tile_h
            bottom = min(top + LIMITE_PIXELS, altura)
            tile = img.crop((0, top, largura, bottom))
            try:
                texto_tile = pytesseract.image_to_string(tile, lang="por")
                textos_tiles.append(texto_tile.strip())
            except Exception as e:
                textos_tiles.append(f"[ERRO OCR tile {i}: {e}]")
        return "\n".join(t for t in textos_tiles if t).strip()

    # Fluxo normal: imagem dentro do limite
    img, angulo_corrigido = detectar_e_corrigir_orientacao(img)
    texto = pytesseract.image_to_string(img, lang="por")
    resultado = texto.strip()
    # Se resultado vazio/curto e houve rotação, tentar sem rotação como fallback
    if len(resultado) < LIMIAR_TEXTO and angulo_corrigido != 0:
        pix2 = pagina.get_pixmap(matrix=mat)
        img2 = Image.open(BytesIO(pix2.tobytes("png")))
        texto2 = pytesseract.image_to_string(img2, lang="por")
        if len(texto2.strip()) > len(resultado):
            resultado = texto2.strip()
    return resultado


def converter_pdf(caminho_pdf):
    """Converte PDF para TXT com OCR seletivo. Retorna caminho do TXT."""
    caminho_pdf = Path(caminho_pdf)
    if not caminho_pdf.exists():
        print(f"  ERRO: Arquivo não encontrado: {caminho_pdf}")
        return None

    caminho_txt = caminho_pdf.with_suffix(".txt")
    doc = fitz.open(str(caminho_pdf))
    total = len(doc)

    print(f"  Arquivo: {caminho_pdf.name}")
    print(f"  Páginas: {total}")

    resultado = []
    pags_texto = 0
    pags_ocr = 0
    pags_cabecalho = 0  # páginas com só cabeçalho PJe (armadilha)
    inicio = time.time()

    # Amostragem: verificar primeiras 5 páginas para detectar armadilha em massa
    armadilha_detectada = False
    if total > 5:
        amostra_cabecalho = 0
        for i in range(min(5, total)):
            texto_raw = doc[i].get_text("text").strip()
            if len(texto_raw) > LIMIAR_TEXTO and texto_e_apenas_cabecalho(texto_raw):
                amostra_cabecalho += 1
        if amostra_cabecalho >= 3:
            armadilha_detectada = True
            print(f"  AVISO: PDF escaneado com cabeçalho/rodapé nativo detectado!")
            print(f"         Aplicando OCR em todas as páginas (pode demorar)...")

    for i, pagina in enumerate(doc):
        num = i + 1
        tem_texto, texto = pagina_tem_texto(pagina)

        # Se armadilha detectada na amostragem, forçar OCR em páginas que
        # parecem texto-nativo mas são só cabeçalho/rodapé (overlay sobre scan)
        if armadilha_detectada and tem_texto:
            texto_raw = pagina.get_text("text").strip()
            if texto_e_apenas_cabecalho(texto_raw):
                tem_texto = False

        if tem_texto:
            resultado.append(f"--- Pagina {num}/{total} [texto nativo] ---\n")
            resultado.append(texto)
            pags_texto += 1
        else:
            # Contar páginas-armadilha separadamente
            texto_raw = pagina.get_text("text").strip()
            if len(texto_raw) > LIMIAR_TEXTO and texto_e_apenas_cabecalho(texto_raw):
                pags_cabecalho += 1
                tag = "OCR (cabeçalho PJe detectado)"
            else:
                tag = "sem texto"
            if pags_ocr == 0 or (pags_ocr + pags_cabecalho) % 10 == 0:
                print(f"    Página {num}/{total}: {tag}, aplicando OCR...", end="", flush=True)
            else:
                print(f"    {num}/{total}...", end="", flush=True)
            texto_ocr = ocr_pagina(pagina)
            # Log se houve detecção de rotação (para debug)
            # (a função ocr_pagina já corrige internamente)
            if texto_ocr:
                resultado.append(f"--- Pagina {num}/{total} [OCR] ---\n")
                resultado.append(texto_ocr)
            else:
                resultado.append(f"--- Pagina {num}/{total} [pagina em branco ou ilegivel] ---\n")
            pags_ocr += 1
            print(" OK")

        resultado.append("\n\n")

    doc.close()
    elapsed = time.time() - inicio

    # Salvar TXT (remover bytes nulos e carriage returns que PyMuPDF pode inserir)
    conteudo = "".join(resultado)
    conteudo = conteudo.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    with open(caminho_txt, "w", encoding="utf-8", newline="\n") as f:
        f.write(conteudo)

    if pags_cabecalho > 0:
        print(f"  Resultado: {pags_texto} págs texto nativo + {pags_ocr} págs OCR ({pags_cabecalho} eram cabeçalho PJe)")
    else:
        print(f"  Resultado: {pags_texto} págs texto nativo + {pags_ocr} págs OCR")
    print(f"  Tempo: {elapsed:.1f}s")
    print(f"  Salvo em: {caminho_txt}")

    return str(caminho_txt)


def main():
    if len(sys.argv) < 2:
        print("Uso: python pdf_para_txt.py <arquivo.pdf | pasta/>")
        sys.exit(1)

    arquivos = []
    for arg in sys.argv[1:]:
        p = Path(arg)
        if p.is_dir():
            arquivos.extend(sorted(p.glob("*.pdf")))
        elif p.is_file() and p.suffix.lower() == ".pdf":
            arquivos.append(p)
        else:
            print(f"  Ignorando: {arg}")

    if not arquivos:
        print("Nenhum PDF encontrado.")
        sys.exit(1)

    print(f"=== Conversor PDF para TXT com OCR seletivo ===")
    print(f"    {len(arquivos)} arquivo(s) para processar\n")

    for pdf in arquivos:
        converter_pdf(pdf)
        print()

    print("=== Concluído ===")


if __name__ == "__main__":
    main()
