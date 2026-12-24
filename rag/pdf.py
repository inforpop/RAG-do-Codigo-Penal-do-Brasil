"""Leitura do PDF em memória; nada é gravado em disco."""
import io
import re

from pypdf import PdfReader

MAX_PAGINAS = 80


class ErroPdf(ValueError):
    pass


def le_pdf(dados):
    if b"%PDF-" not in dados[:1024]:
        raise ErroPdf("O arquivo enviado não é um PDF válido.")
    try:
        leitor = PdfReader(io.BytesIO(dados))
        if leitor.is_encrypted and not leitor.decrypt(""):
            raise ErroPdf("O PDF está protegido por senha. Envie uma versão sem senha.")
        total = len(leitor.pages)
        if total > MAX_PAGINAS:
            raise ErroPdf(f"O PDF tem {total} páginas. O limite é {MAX_PAGINAS}; envie só a parte que interessa.")
        paginas = [p.extract_text() or "" for p in leitor.pages]
    except ErroPdf:
        raise
    except Exception as e:  # PDFs corrompidos geram erros muito variados no pypdf
        raise ErroPdf("Não foi possível ler o PDF. O arquivo pode estar corrompido.") from e
    if len(re.sub(r"\s", "", "".join(paginas))) < 60:
        raise ErroPdf("O PDF não tem texto legível. Se for digitalizado (imagem), passe antes por um programa de OCR.")
    return paginas


ABREV = r"(?<!\bart)(?<!\barts)(?<!\binc)(?<!\bn)(?<!\bnº)(?<!\bDr)(?<!\bDra)(?<!\bSr)(?<!\bSra)(?<!\bMin)(?<!\bp)(?<!\bfl)(?<!\bfls)(?<!\bpar)(?<!\bRel)"
MARCO = r"(?=(?:Art\.?\s*\d|ART\.?\s*\d|§|Par[áa]grafo [úu]nico|PARÁGRAFO ÚNICO|[IVXL]{1,6}\s*[-–—]\s|[a-z]\)\s))"


def trechos(paginas):
    """Divide em dispositivos e frases, guardando a página onde cada um começa."""
    saida, resto = [], ""
    pag_resto = 1
    for num, bruto in enumerate(paginas, 1):
        t = re.sub(r"(\w)-\n(\w)", r"\1\2", bruto)
        t = re.sub(r"\n\s*(?:p[áa]gina\s*)?\d{1,3}(?:\s*(?:/|de)\s*\d{1,3})?\s*(?=\n|$)", "\n", t, flags=re.I)
        t = re.sub(r"\n\s*" + MARCO, "\n\x00", t)     # dispositivo no começo da linha
        t = re.sub(r"\n\s*\n", "\x00", t)
        t = re.sub(r"[^\S\x00]+", " ", t)
        partes = []
        for bloco in t.split("\x00"):
            partes += re.split(ABREV + r"(?<=[.;!?])\s+(?=[\"“A-ZÀ-Ú§])", bloco, flags=re.I if False else 0)
        partes = [p.strip() for p in partes if p.strip()]
        if resto and partes and not re.match(MARCO, partes[0]):
            partes[0] = resto + " " + partes[0]       # frase que atravessa a página
            inicio = pag_resto
        else:
            if resto:
                saida.append((pag_resto, resto))
            inicio = num
        resto = ""
        if partes and not re.search(r"[.;:!?\"”]$", partes[-1]):
            resto = partes.pop()
            pag_resto = inicio if not partes else num
        for i, p in enumerate(partes):
            saida.append((inicio if i == 0 else num, p))
    if resto:
        saida.append((pag_resto, resto))
    return [dict(pagina=p, texto=t[:1500]) for p, t in saida if len(t) > 12]
