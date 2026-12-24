"""Baixa o texto oficial e completo do Código Penal no site do Planalto.

Uso:
    python atualizar_codigo_penal.py
    python atualizar_codigo_penal.py --arquivo pagina.html   (página salva pelo navegador)

Grava dados/codigo_penal_oficial.json. A redação riscada (revogada) é descartada.
"""
import argparse
import json
import re
import sys
import urllib.request
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

URL = "https://www.planalto.gov.br/ccivil_03/decreto-lei/del2848compilado.htm"
DESTINO = Path(__file__).resolve().parent / "dados" / "codigo_penal_oficial.json"
MINIMO = 300
BLOCOS = {"p", "br", "div", "tr", "td", "h1", "h2", "h3", "h4", "li", "blockquote", "center"}
VAZIAS = {"br", "img", "hr", "meta", "link", "input", "col"}


class Leitor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.saida, self.pilha = [], []

    def handle_starttag(self, tag, attrs):
        if tag in BLOCOS:
            self.saida.append("\n")
        if tag in VAZIAS:
            return
        estilo = (dict(attrs).get("style") or "").replace(" ", "").lower()
        fora = tag in ("strike", "s", "del", "script", "style", "title") or "line-through" in estilo
        if tag == "p":                       # <p> abre sem fechar o anterior em HTML antigo
            self._fecha("p")
        self.pilha.append((tag, fora))

    def _fecha(self, tag):
        for i in range(len(self.pilha) - 1, -1, -1):
            if self.pilha[i][0] == tag:
                del self.pilha[i]
                break

    def handle_endtag(self, tag):
        if tag in BLOCOS:
            self.saida.append("\n")
        self._fecha(tag)

    def handle_data(self, dado):
        if not any(fora for _, fora in self.pilha):
            self.saida.append(re.sub(r"\s+", " ", dado))


def extrai(html):
    leitor = Leitor()
    leitor.feed(html)
    linhas = [re.sub(r"\s+", " ", l).strip() for l in "".join(leitor.saida).split("\n")]
    linhas = [l for l in linhas if l]
    artigos, atual, anterior, ultimo = {}, None, "", (0, "")
    for l in linhas:
        m = re.match(r"Art\s*\.?\s*(\d{1,3})\s*(?:[ºo°]\.?(?=[\s.\-–]))?\s*(?:-\s*([A-Z])(?=[\s.\-–º°]|$))?\s*[.\-–]*\s*(.*)", l)
        if m:
            chave = (int(m[1]), m[2] or "")
            # Só aceita artigo que segue a ordem: evita artigos citados de outras leis.
            if chave >= ultimo and chave[0] - ultimo[0] <= 15:
                numero = m[1] + (f"-{m[2]}" if m[2] else "")
                rubrica = anterior if len(anterior) < 160 and not re.match(r"(§|Pena|[IVXL]+\s*[-–]|[a-z]\)|Par[áa]grafo|\(|T[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|Art)", anterior) and not re.search(r"[;:.]$", anterior) else ""
                rubrica = re.sub(r"\s*\((?:Reda[çc][ãa]o|Inclu[íi]d|Vide|Revogad)[^)]*\)", "", rubrica).strip()
                if atual and rubrica and atual["texto"].endswith(anterior):
                    atual["texto"] = atual["texto"][: -len(anterior)].strip()
                atual = dict(numero=numero, rubrica=rubrica, texto=l)
                artigos[numero] = atual
                ultimo, anterior = chave, l
                continue
        if atual and not re.match(r"(PARTE (GERAL|ESPECIAL)|T[ÍI]TULO |CAP[ÍI]TULO |SE[ÇC][ÃA]O )", l):
            atual["texto"] += "\n" + l
        anterior = l
    return list(artigos.values())


def decodifica(bruto):
    try:
        return bruto.decode("utf-8")
    except UnicodeDecodeError:
        return bruto.decode("windows-1252", errors="replace")


def main():
    ap = argparse.ArgumentParser(description="Atualiza o texto oficial do Código Penal.")
    ap.add_argument("--arquivo", help="página do Planalto salva em HTML")
    op = ap.parse_args()
    try:
        if op.arquivo:
            bruto = Path(op.arquivo).read_bytes()
        else:
            req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (rag-codigo-penal)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                bruto = r.read()
    except OSError as e:
        sys.exit(f"Não foi possível obter a página: {e}\nSalve {URL} pelo navegador e use --arquivo pagina.html")
    artigos = extrai(decodifica(bruto))
    if len(artigos) < MINIMO:
        sys.exit(f"Só {len(artigos)} artigos reconhecidos; o esperado é pelo menos {MINIMO}. Nada foi alterado.")
    DESTINO.write_text(json.dumps(dict(baixado_em=date.today().strftime("%d/%m/%Y"), fonte=URL, artigos=artigos), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(artigos)} artigos gravados em {DESTINO.name}. Reinicie o aplicativo.")


if __name__ == "__main__":
    main()
