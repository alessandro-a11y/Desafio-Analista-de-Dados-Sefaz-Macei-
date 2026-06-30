from __future__ import annotations

import argparse
from pathlib import Path

try:
    from .extrair import extrair_dados
    from .utils import (
        consolidar_csvs,
        encontrar_csvs,
        gerar_resumo_completude,
        garantir_diretorio,
        raiz_projeto,
    )
except ImportError:
    from extrair import extrair_dados
    from utils import (
        consolidar_csvs,
        encontrar_csvs,
        gerar_resumo_completude,
        garantir_diretorio,
        raiz_projeto,
    )


def consolidar_dados(
    diretorio_extraidos: Path | None = None,
    diretorio_saida: Path | None = None,
    extrair_antes: bool = True,
) -> tuple[Path, Path]:
    raiz = raiz_projeto()
    diretorio_extraidos = diretorio_extraidos or raiz / "dados_extraidos"
    diretorio_saida = garantir_diretorio(diretorio_saida or raiz / "dados_processados")

    if extrair_antes:
        extrair_dados(diretorio_extraidos=diretorio_extraidos)

    csvs = encontrar_csvs(diretorio_extraidos)
    df = consolidar_csvs(csvs)

    caminho_parquet = diretorio_saida / "finbra_consolidado.parquet"
    caminho_resumo = diretorio_saida / "resumo_completude.csv"

    df.to_parquet(caminho_parquet, index=False)
    gerar_resumo_completude(df).to_csv(caminho_resumo, index=False, encoding="utf-8")

    return caminho_parquet, caminho_resumo


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Consolida os CSVs FINBRA em Parquet.")
    parser.add_argument("--extraidos", type=Path, default=None, help="Pasta com finbra.csv por ano.")
    parser.add_argument("--saida", type=Path, default=None, help="Pasta dos arquivos processados.")
    parser.add_argument(
        "--sem-extrair",
        action="store_true",
        help="Nao executa a etapa de descompactacao antes de consolidar.",
    )
    return parser


def main() -> None:
    args = criar_parser().parse_args()
    parquet, resumo = consolidar_dados(
        diretorio_extraidos=args.extraidos,
        diretorio_saida=args.saida,
        extrair_antes=not args.sem_extrair,
    )
    print(f"Base consolidada: {parquet}")
    print(f"Resumo de completude: {resumo}")


if __name__ == "__main__":
    main()
