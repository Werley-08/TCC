#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import csv
import math
import statistics
from collections import Counter
from pathlib import Path


RAIZ_ANALISE = Path(__file__).resolve().parent.parent
METRICAS = {
    "cbo": ("CBO", "Acoplamento"),
    "fanin": ("Fan-In", "Acoplamento"),
    "fanout": ("Fan-Out", "Acoplamento"),
    "lcom*": ("LCOM*", "Coesão"),
    "rfc": ("RFC", "Complexidade / interação"),
    "wmc": ("WMC", "Complexidade estrutural"),
}
COLUNAS_CK = {"file", "class", "type", "totalMethodsQty", "totalFieldsQty", *METRICAS}
SISTEMAS = {"SISO": ("Em camadas", "com.siso."), "Roomie": ("Hexagonal", "com.project.roomie.")}
CAMPOS_RESUMO = [
    "sistema", "metrica", "atributo", "n_classes", "n_validos", "n_indefinidos",
    "media", "mediana", "desvio_padrao", "minimo", "maximo",
]


def argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analisa métricas CK das classes de produção dos sistemas.")
    parser.add_argument(
        "--siso", type=Path, default=RAIZ_ANALISE / "dados/brutos/SISO/class.csv",
        help="CSV original do SISO",
    )
    parser.add_argument(
        "--roomie", type=Path, default=RAIZ_ANALISE / "dados/brutos/Roomie/class.csv",
        help="CSV original do Roomie",
    )
    parser.add_argument(
        "--saida", type=Path, default=RAIZ_ANALISE,
        help="Raiz da análise: cria dados/processados e graficos",
    )
    return parser.parse_args()


def ler_csv(caminho: Path, sistema: str) -> list[dict[str, str]]:
    if not caminho.is_file():
        raise FileNotFoundError(f"CSV de {sistema} não encontrado: {caminho}")
    with caminho.open("r", encoding="utf-8-sig", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)
        if not leitor.fieldnames:
            raise ValueError(f"CSV sem cabeçalho: {caminho}")
        faltantes = COLUNAS_CK - set(leitor.fieldnames)
        if faltantes:
            raise ValueError(f"Colunas ausentes em {caminho}: {', '.join(sorted(faltantes))}")
        linhas = list(leitor)
    if not linhas:
        raise ValueError(f"CSV sem registros: {caminho}")
    # Verifica TODAS as classes nomeadas, não apenas as primeiras 15 linhas.
    prefixo = SISTEMAS[sistema][1]
    nomes = [str(linha.get("class") or "") for linha in linhas]
    if not any(nome.startswith(prefixo) for nome in nomes):
        raise ValueError(f"O arquivo {caminho} não parece conter classes de {sistema}. Verifique --siso/--roomie.")
    if any(nome and not nome.startswith(prefixo) for nome in nomes):
        raise ValueError(f"O arquivo {caminho} contém classes que não parecem pertencer a {sistema}.")
    return linhas


def numero(valor_bruto: str | None, metrica: str, classe: str) -> float | None:
    texto = (valor_bruto or "").strip()
    if not texto or texto.lower() == "nan":
        return None
    try:
        valor = float(texto)
    except ValueError as exc:
        raise ValueError(f"Valor não numérico para {metrica} em {classe}: {texto!r}") from exc
    if not math.isfinite(valor) or valor < 0:
        raise ValueError(f"Valor inválido para {metrica} em {classe}: {texto!r}")
    if metrica == "lcom*" and valor > 1:
        raise ValueError(f"LCOM* fora de [0,1] em {classe}: {valor}")
    return valor


def selecionar_classes(sistema: str, linhas: list[dict[str, str]]) -> tuple[list[dict], Counter]:
    dados: list[dict] = []
    excluidos: Counter = Counter()
    nomes: set[str] = set()
    for linha in linhas:
        tipo = (linha.get("type") or "").strip().lower()
        if tipo != "class":
            excluidos[f"tipo {tipo or '(vazio)'}"] += 1
            continue

        caminho = (linha.get("file") or "").replace("\\", "/").lower()
        if "/src/test/" in caminho:
            excluidos["classe de teste"] += 1
            continue
        if "/src/main/" not in caminho:
            excluidos["fora de src/main"] += 1
            continue

        nome = (linha.get("class") or "").strip()
        if not nome:
            raise ValueError(f"Classe de produção sem identificação em {sistema}.")
        if nome in nomes:
            raise ValueError(f"Classe duplicada no {sistema}: {nome}")
        nomes.add(nome)

        registro = {
            "sistema": sistema,
            "arquitetura": SISTEMAS[sistema][0],
            "classe": nome,
            "arquivo": linha.get("file") or "",
            "totalMethodsQty": numero(linha["totalMethodsQty"], "totalMethodsQty", nome),
            "totalFieldsQty": numero(linha["totalFieldsQty"], "totalFieldsQty", nome),
        }
        for metrica in METRICAS:
            registro[metrica] = numero(linha[metrica], metrica, nome)
        dados.append(registro)

    if not dados:
        raise ValueError(f"Nenhuma classe de produção encontrada no {sistema}.")
    return dados, excluidos


def resumir(sistema: str, metrica: str, registros: list[dict]) -> dict:
    valores = [r[metrica] for r in registros if r[metrica] is not None]
    n = len(valores)
    nome, atributo = METRICAS[metrica]
    # Não imputar NaN. Classes sem valor de LCOM* continuam nas demais métricas.
    return {
        "sistema": sistema,
        "metrica": nome,
        "atributo": atributo,
        "n_classes": len(registros),
        "n_validos": n,
        "n_indefinidos": len(registros) - n,
        "media": statistics.mean(valores) if n else None,
        "mediana": statistics.median(valores) if n else None,
        "desvio_padrao": statistics.pstdev(valores) if n else None,
        "minimo": min(valores) if n else None,
        "maximo": max(valores) if n else None,
    }


def salvar_csv(caminho: Path, colunas: list[str], linhas: list[dict]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", newline="", encoding="utf-8-sig") as arq:
        escritor = csv.DictWriter(arq, fieldnames=colunas, extrasaction="ignore")
        escritor.writeheader()
        for linha in linhas:
            # Arredondamento apenas na exportação; cálculos mantêm a precisão original.
            escritor.writerow({
                coluna: ("" if linha.get(coluna) is None else
                         f"{linha[coluna]:.6f}" if coluna in {"media", "mediana", "desvio_padrao", "minimo", "maximo"}
                         and isinstance(linha.get(coluna), (int, float)) else linha.get(coluna, ""))
                for coluna in colunas
            })


def gerar_boxplots(pasta: Path, dados: dict[str, list[dict]]) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise RuntimeError("Matplotlib não instalado. Execute: python -m pip install matplotlib") from exc

    pasta.mkdir(parents=True, exist_ok=True)
    for metrica, (rotulo, _atributo) in METRICAS.items():
        grupos = [[r[metrica] for r in dados[sistema] if r[metrica] is not None] for sistema in SISTEMAS]
        if not all(grupos):
            print(f"[AVISO] Sem valores para boxplot de {rotulo} nos dois sistemas.")
            continue
        etiquetas = [f"{nome} (n={len(valores)})" for nome, valores in zip(SISTEMAS, grupos)]
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.boxplot(grupos, tick_labels=etiquetas, showmeans=True)
        ax.set_title(f"{rotulo} — distribuição por sistema")
        ax.set_ylabel(rotulo)
        ax.grid(axis="y", alpha=0.25)
        if metrica == "lcom*":
            ax.set_ylim(-0.03, 1.03)
        else:
            ax.set_ylim(bottom=0)
        fig.tight_layout()
        fig.savefig(pasta / f"boxplot_{metrica.replace('*', '_estrela')}.png", dpi=180)
        plt.close(fig)


def executar() -> None:
    args = argumentos()
    if args.siso.resolve() == args.roomie.resolve():
        raise ValueError("SISO e Roomie não podem apontar para o mesmo CSV.")
    if args.saida.resolve() in {args.siso.resolve(), args.roomie.resolve()}:
        raise ValueError("O destino da análise deve ser uma pasta, não um dos CSVs de entrada.")

    dados: dict[str, list[dict]] = {}
    auditorias = {}
    for sistema, caminho in (("SISO", args.siso), ("Roomie", args.roomie)):
        linhas = ler_csv(caminho, sistema)
        registros, excluidos = selecionar_classes(sistema, linhas)
        dados[sistema] = registros
        auditorias[sistema] = (len(linhas), excluidos)

    resumos = [resumir(sistema, metrica, dados[sistema]) for sistema in SISTEMAS for metrica in METRICAS]
    pasta_csv = args.saida / "dados" / "processados"
    pasta_graficos = args.saida / "graficos"
    salvar_csv(
        pasta_csv / "estatisticas_descritivas.csv", CAMPOS_RESUMO, resumos,
    )
    campos_classes = ["sistema", "arquitetura", "classe", "arquivo", "totalMethodsQty", "totalFieldsQty", *METRICAS]
    salvar_csv(
        pasta_csv / "classes_analisadas.csv", campos_classes,
        [linha for sistema in SISTEMAS for linha in dados[sistema]],
    )
    gerar_boxplots(pasta_graficos, dados)

    print("\nANÁLISE CONCLUÍDA — apenas classes de produção; desvio padrão populacional (n).")
    for sistema, registros in dados.items():
        originais, excluidos = auditorias[sistema]
        print(f"\n{sistema}: {originais} registros originais; {len(registros)} classes analisadas; "
              f"{sum(excluidos.values())} registros excluídos.")
        for motivo, total in sorted(excluidos.items()):
            print(f"  Excluídos — {motivo}: {total}")
        for resumo in (r for r in resumos if r["sistema"] == sistema):
            print(f"  {resumo['metrica']:7} | válidos={resumo['n_validos']:2} | "
                  f"indefinidos={resumo['n_indefinidos']:2} | média={resumo['media']:.4f}" if resumo['media'] is not None
                  else f"  {resumo['metrica']:7} | nenhum valor definido")
        pares = [(r["cbo"], r["fanout"]) for r in registros if r["cbo"] is not None and r["fanout"] is not None]
        iguais = sum(a == b for a, b in pares)
        print(f"  CBO vs Fan-Out: {iguais}/{len(pares)} classes com valores idênticos.")
        if pares and iguais == len(pares):
            print("  [ATENÇÃO] CBO e Fan-Out coincidem integralmente neste sistema. "
                  "Não interpretar como evidências independentes.")
        for metrica in METRICAS:
            indefinidos = [r for r in registros if r[metrica] is None]
            if indefinidos and metrica != "lcom*":
                print(f"  [ATENÇÃO] {len(indefinidos)} valores indefinidos em {METRICAS[metrica][0]}.")
            if metrica == "lcom*" and indefinidos:
                sem_metodos = sum(r["totalMethodsQty"] == 0 for r in indefinidos)
                print(f"  LCOM*: {sem_metodos}/{len(indefinidos)} registros indefinidos "
                      "possuem totalMethodsQty=0.")
    print(f"\nDois CSVs: {pasta_csv.resolve()}")
    print(f"Seis boxplots: {pasta_graficos.resolve()}")


if __name__ == "__main__":
    executar()
