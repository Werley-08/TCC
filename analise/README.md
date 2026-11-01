# Análise das métricas estruturais — TCC II

Esta pasta reúne os arquivos utilizados no processamento e na análise das métricas estruturais extraídas dos sistemas **SISO** (arquitetura em camadas) e **Roomie** (arquitetura hexagonal). A análise integra o TCC *Aplicação de Métricas Estruturais para Avaliação de Modularidade em Sistemas Orientados a Objetos: um estudo comparativo entre arquitetura em camadas e arquitetura hexagonal*.

O objetivo é descrever e comparar indicadores de **acoplamento**, **coesão** e **complexidade estrutural**, utilizando métricas em nível de classe obtidas pela ferramenta [CK](https://github.com/mauricioaniche/ck).

## Organização dos arquivos

```text
analise/
├── dados/
│   ├── brutos/
│   │   ├── siso_classes.csv
│   │   └── roomie_classes.csv
│   └── processados/
│       ├── estatisticas_descritivas.csv
│       ├── classes_analisadas.csv
│       ├── graficos/
│           ├── boxplot_cbo.png
│           ├── boxplot_fanin.png
│           ├── boxplot_fanout.png
│           ├── boxplot_lcom_estrela.png
│           ├── boxplot_rfc.png
│           └── boxplot_wmc.png
├── scripts/
│   └── analise_metricas.py
└── README.md
```

Os arquivos em `dados/brutos/` são as saídas originais da CK e **não devem ser alterados manualmente**. As pastas `dados/processados/` e `dados/processados/graficos/` são preenchidas pelo script.

## Requisitos e execução

- Python 3.10 ou superior.
- Biblioteca `matplotlib`.
- Dois arquivos CSV extraídos pela CK, com os nomes indicados na estrutura acima.

Na pasta `analise/`, execute:

```bash
python -m pip install matplotlib
python scripts/analise_metricas.py
```

O script aceita caminhos alternativos, caso seja necessário:

```bash
python scripts/analise_metricas.py \
  --siso dados/brutos/siso_classes.csv \
  --roomie dados/brutos/roomie_classes.csv \
  --saida .
```

> Os caminhos padrão funcionam independentemente da pasta a partir da qual o script é chamado. Já os caminhos informados pelos argumentos são interpretados relativamente ao diretório de execução.

## Métricas e processamento

| Atributo analisado | Métricas |
| --- | --- |
| Acoplamento estrutural | CBO, Fan-In e Fan-Out |
| Coesão interna | LCOM* |
| Complexidade estrutural e interação | RFC e WMC |

O script aplica os seguintes procedimentos:

1. Lê os CSVs originais e valida a presença das colunas necessárias, a identificação dos sistemas e os valores numéricos.
2. Seleciona apenas registros cujo tipo é `class` e cujo caminho está em `src/main/`, excluindo interfaces, enums, classes de teste e outros registros fora desse escopo.
3. Verifica a ocorrência de classes duplicadas.
4. Para cada sistema e métrica, calcula **média, mediana, desvio padrão populacional, mínimo e máximo**, além das quantidades de valores válidos e indefinidos.
5. Gera dois CSVs processados e seis boxplots, um por métrica, comparando os dois sistemas.
6. Exibe no terminal um resumo da filtragem, das observações válidas e indefinidas e da comparação entre CBO e Fan-Out.

**Tratamento de valores indefinidos:** valores vazios ou `NaN` são mantidos como indefinidos e não entram nas estatísticas da respectiva métrica. Isso é especialmente relevante para a LCOM*. A classe permanece nas análises das demais métricas quando seus valores estão definidos. O script **não substitui `NaN` por zero** e **não exclui valores extremos**.

**Desvio padrão:** utiliza-se exclusivamente a fórmula **populacional** (`n` no denominador), pois são analisadas todas as classes de produção selecionadas em cada sistema.

## Arquivos produzidos

- **`dados/processados/estatisticas_descritivas.csv`:** uma linha por sistema e métrica, com número de classes, observações válidas e indefinidas, média, mediana, desvio padrão populacional, mínimo e máximo.
- **`dados/processados/classes_analisadas.csv`:** identificação das classes incluídas e respectivos valores das seis métricas, além de informações auxiliares de métodos e atributos.
- **`graficos/boxplot_*.png`:** seis boxplots comparativos. Valores indefinidos são omitidos apenas do gráfico da métrica correspondente.

Os cálculos utilizam os valores originais; somente a escrita das estatísticas no CSV aplica arredondamento para seis casas decimais.