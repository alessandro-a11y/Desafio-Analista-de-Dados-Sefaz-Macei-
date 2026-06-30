from __future__ import annotations

import re
import zipfile
from pathlib import Path

import pandas as pd


ANOS_VALIDOS = range(2020, 2026)
COLUNAS_ORIGINAIS = {
    "Instituição": "instituicao",
    "Cod.IBGE": "cod_ibge",
    "UF": "uf",
    "População": "populacao",
    "Coluna": "estagio_despesa",
    "Conta": "conta",
    "Identificador da Conta": "identificador_conta",
    "Valor": "valor",
}

FUNCAO_RE = re.compile(r"^(?P<codigo>\d{2})\s*-\s*(?P<nome>.+)$")
SUBFUNCAO_RE = re.compile(r"^(?P<codigo>\d{2}\.\d{3})\s*-\s*(?P<nome>.+)$")
DEMAIS_SUBFUNCOES_RE = re.compile(r"^FU(?P<codigo>\d{2})\s*-\s*(?P<nome>.+)$")


def raiz_projeto() -> Path:
    return Path(__file__).resolve().parents[1]


def garantir_diretorio(caminho: Path) -> Path:
    caminho.mkdir(parents=True, exist_ok=True)
    return caminho


def ano_do_caminho(caminho: Path) -> int:
    for parte in caminho.parts:
        if parte.isdigit() and int(parte) in ANOS_VALIDOS:
            return int(parte)
    raise ValueError(f"Nao foi possivel identificar o ano em: {caminho}")


def encontrar_zips(diretorio_compactos: Path) -> list[Path]:
    zips = sorted(diretorio_compactos.glob("*/*.zip"))
    return [zip_path for zip_path in zips if ano_do_caminho(zip_path) in ANOS_VALIDOS]


def validar_membro_zip(destino: Path, membro: zipfile.ZipInfo) -> Path:
    caminho_destino = (destino / membro.filename).resolve()
    destino_resolvido = destino.resolve()
    if destino_resolvido != caminho_destino and destino_resolvido not in caminho_destino.parents:
        raise ValueError(f"Entrada insegura no zip: {membro.filename}")
    return caminho_destino


def extrair_zip_seguro(zip_path: Path, destino: Path, sobrescrever: bool = False) -> list[Path]:
    garantir_diretorio(destino)
    extraidos: list[Path] = []

    with zipfile.ZipFile(zip_path) as arquivo_zip:
        for membro in arquivo_zip.infolist():
            caminho_destino = validar_membro_zip(destino, membro)
            if membro.is_dir():
                garantir_diretorio(caminho_destino)
                continue
            garantir_diretorio(caminho_destino.parent)
            if caminho_destino.exists() and not sobrescrever:
                extraidos.append(caminho_destino)
                continue
            with arquivo_zip.open(membro) as origem, caminho_destino.open("wb") as saida:
                saida.write(origem.read())
            extraidos.append(caminho_destino)

    return extraidos


def encontrar_csvs(diretorio_extraidos: Path) -> list[Path]:
    csvs = sorted(diretorio_extraidos.glob("*/finbra.csv"))
    return [csv_path for csv_path in csvs if ano_do_caminho(csv_path) in ANOS_VALIDOS]


def ler_finbra_csv(caminho_csv: Path) -> pd.DataFrame:
    ano = ano_do_caminho(caminho_csv)
    df = pd.read_csv(
        caminho_csv,
        sep=";",
        skiprows=3,
        encoding="latin-1",
        decimal=",",
        thousands=".",
    )
    df = df.rename(columns=COLUNAS_ORIGINAIS)
    df["ano"] = ano
    return preparar_base(df)


def preparar_base(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    for coluna in ["instituicao", "uf", "estagio_despesa", "conta", "identificador_conta"]:
        df[coluna] = df[coluna].astype("string").str.strip()

    df["cod_ibge"] = df["cod_ibge"].astype("string").str.strip()
    df["populacao"] = pd.to_numeric(df["populacao"], errors="coerce").astype("Int64")
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce")

    df["capital"] = (
        df["instituicao"]
        .str.replace(r"^Prefeitura Municipal de\s+", "", regex=True)
        .str.replace(r"\s+-\s+[A-Z]{2}$", "", regex=True)
        .str.strip()
    )

    classificacao = df["conta"].apply(classificar_conta).apply(pd.Series)
    df = pd.concat([df, classificacao], axis=1)

    colunas_ordenadas = [
        "ano",
        "instituicao",
        "capital",
        "cod_ibge",
        "uf",
        "populacao",
        "estagio_despesa",
        "conta",
        "tipo_conta",
        "codigo_funcao",
        "nome_funcao",
        "codigo_subfuncao",
        "nome_subfuncao",
        "identificador_conta",
        "valor",
        "eh_total",
        "eh_demais_subfuncoes",
    ]
    return df[colunas_ordenadas]


def classificar_conta(conta: str) -> dict[str, object]:
    texto = "" if pd.isna(conta) else str(conta).strip()
    resultado = {
        "tipo_conta": "outra",
        "codigo_funcao": pd.NA,
        "nome_funcao": pd.NA,
        "codigo_subfuncao": pd.NA,
        "nome_subfuncao": pd.NA,
        "eh_total": False,
        "eh_demais_subfuncoes": False,
    }

    if texto in {"Despesas Exceto Intraorçamentárias", "Despesas Intraorçamentárias"}:
        resultado["tipo_conta"] = "total"
        resultado["eh_total"] = True
        return resultado

    demais = DEMAIS_SUBFUNCOES_RE.match(texto)
    if demais:
        resultado.update(
            {
                "tipo_conta": "demais_subfuncoes",
                "codigo_funcao": demais.group("codigo"),
                "nome_subfuncao": demais.group("nome"),
                "eh_demais_subfuncoes": True,
            }
        )
        return resultado

    subfuncao = SUBFUNCAO_RE.match(texto)
    if subfuncao:
        codigo = subfuncao.group("codigo")
        resultado.update(
            {
                "tipo_conta": "subfuncao",
                "codigo_funcao": codigo[:2],
                "codigo_subfuncao": codigo,
                "nome_subfuncao": subfuncao.group("nome"),
            }
        )
        return resultado

    funcao = FUNCAO_RE.match(texto)
    if funcao:
        resultado.update(
            {
                "tipo_conta": "funcao",
                "codigo_funcao": funcao.group("codigo"),
                "nome_funcao": funcao.group("nome"),
            }
        )
        return resultado

    return resultado


def consolidar_csvs(csvs: list[Path]) -> pd.DataFrame:
    if not csvs:
        raise FileNotFoundError("Nenhum finbra.csv encontrado para consolidacao.")
    bases = [ler_finbra_csv(csv_path) for csv_path in csvs]
    return pd.concat(bases, ignore_index=True)


def gerar_resumo_completude(df: pd.DataFrame) -> pd.DataFrame:
    resumo = (
        df.groupby("ano", as_index=False)
        .agg(
            capitais=("cod_ibge", "nunique"),
            linhas=("valor", "size"),
            valor_total=("valor", "sum"),
        )
        .sort_values("ano")
    )
    return resumo
