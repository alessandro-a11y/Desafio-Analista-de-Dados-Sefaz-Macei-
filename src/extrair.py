from __future__ import annotations

import argparse
from pathlib import Path

try:
    from .utils import encontrar_zips, extrair_zip_seguro, raiz_projeto
except ImportError:
    from utils import encontrar_zips, extrair_zip_seguro, raiz_projeto


def extrair_dados(
    diretorio_compactos: Path | None = None,
    diretorio_extraidos: Path | None = None,
    sobrescrever: bool = False,
) -> list[Path]:
    raiz = raiz_projeto()
    diretorio_compactos = diretorio_compactos or raiz / "dados_compactos"
    diretorio_extraidos = diretorio_extraidos or raiz / "dados_extraidos"

    arquivos_extraidos: list[Path] = []
    for zip_path in encontrar_zips(diretorio_compactos):
        ano = zip_path.parent.name
        destino_ano = diretorio_extraidos / ano
        arquivos_extraidos.extend(extrair_zip_seguro(zip_path, destino_ano, sobrescrever))

    return arquivos_extraidos


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Descompacta os arquivos FINBRA por ano.")
    parser.add_argument("--compactos", type=Path, default=None, help="Pasta com os ZIPs.")
    parser.add_argument("--saida", type=Path, default=None, help="Pasta de dados extraidos.")
    parser.add_argument(
        "--sobrescrever",
        action="store_true",
        help="Substitui arquivos ja extraidos.",
    )
    return parser


def main() -> None:
    args = criar_parser().parse_args()
    arquivos = extrair_dados(args.compactos, args.saida, args.sobrescrever)
    print(f"{len(arquivos)} arquivo(s) disponivel(is) em dados_extraidos.")


if __name__ == "__main__":
    main()
