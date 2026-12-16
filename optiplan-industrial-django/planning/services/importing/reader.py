"""Leitura da planilha: acha o cabeçalho de cada aba PELO NOME das colunas (normalizado), sem posição fixa.

Somente leitura (openpyxl, valores em cache): nenhuma macro é executada e o arquivo original não é alterado.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
import warnings
from dataclasses import dataclass, field

from openpyxl.utils import range_boundaries

HEADER_SCAN_ROWS = 40
MAX_COLS = 150

# campo canônico -> nomes aceitos (comparados sem acento, caixa ou pontuação). O PRIMEIRO é o nome real da planilha de referência.
ALIASES = {
    "produtos": {
        "official_code": ["Codigo Oficial"], "code": ["Codigo"], "name": ["Produto"], "family": ["Familia"],
        "project_code": ["Cod Projeto"], "site": ["Site"], "has_route": ["Tem Rota"], "scenario": ["Cenário"],
    },
    "rotas": {
        "product_code": ["Codigo PA"], "product_name": ["Descrição PA", "Decricao"], "stage": ["Etapa"],
        "sequence": ["Sequencia Interna Etapa"], "equipment": ["Equipamento"], "official": ["Rota Oficial"],
        "considered": ["Rota Considerada"], "lot": ["Lote Padrao PA CX", "Lote Padrao"],
        "speed": ["Velocidade Und PA/Hs", "Velocidade unidades / hrs", "Velocidade Und/Hs"], "utilization": ["Utilizacao"],
    },
    "equipamentos": {
        "name": ["Equipamento"], "site": ["Site"], "sector": ["Setor"], "stage": ["Etapa"], "period": ["Periodo"], "shift": ["Turno"],
        "oee": ["OEE"], "oee_cogtive": ["OEE COGTIVE"], "hours_available": ["Horas Disp"], "hours_debit": ["Horas de Debito"],
        "effective_time": ["Tempo Efetivo"], "setup_h": ["Padrão Setup h"], "troca_h": ["Padrão Troca de Lote h"],
        "campaign_lots": ["Campanha Máxima Validada Numero lotes"], "tag": ["TAG"],
    },
}
# grupos "qualquer um destes" obrigatórios por aba
REQUIRED = {
    "produtos": [["name"], ["official_code", "code"]],
    "rotas": [["product_code"], ["stage"], ["sequence"], ["equipment"]],
    "equipamentos": [["name"]],
}
SHEET_NAMES = {"produtos": "produtos", "rotas": "rotas", "equipamentos": "equipamentos"}
FORMAT_FIELDS = {"oee", "oee_cogtive"}


class WorkbookError(Exception):
    """Falha de estrutura (aba ou cabeçalho não encontrados), com mensagem para o usuário."""


def normalize(text) -> str:
    s = unicodedata.normalize("NFKD", str(text if text is not None else ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s.casefold()).strip()


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass
class RawRow:
    number: int
    values: dict
    formats: dict = field(default_factory=dict)


@dataclass
class SheetData:
    sheet: str
    kind: str
    header_row: int
    columns: dict                  # campo canônico -> (índice da coluna, cabeçalho original)
    rows: list
    blank_rows: int = 0
    unmapped: list = field(default_factory=list)
    missing_optional: list = field(default_factory=list)


def open_workbook(path: str):
    import openpyxl
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return openpyxl.load_workbook(path, data_only=True, keep_vba=False)


def _find_sheet(wb, kind: str):
    for ws in wb.worksheets:
        if normalize(ws.title) == SHEET_NAMES[kind]:
            return ws
    raise WorkbookError(f"Aba '{kind.capitalize()}' não encontrada. Abas existentes: {[w.title for w in wb.worksheets]}.")


def _map_columns(cells, kind):
    by_name = {}
    for idx, c in enumerate(cells):
        n = normalize(c.value)
        if n and n not in by_name:
            by_name[n] = (idx, str(c.value).strip())
    cols = {}
    for canon, aliases in ALIASES[kind].items():
        for a in aliases:
            hit = by_name.get(normalize(a))
            if hit:
                cols[canon] = hit
                break
    return cols


def _satisfied(cols, kind) -> bool:
    return all(any(f in cols for f in group) for group in REQUIRED[kind])


def read_sheet(wb, kind: str) -> SheetData:
    ws = _find_sheet(wb, kind)
    max_col = min(ws.max_column or 1, MAX_COLS)
    best = None
    for r, row in enumerate(ws.iter_rows(min_row=1, max_row=min(ws.max_row or 1, HEADER_SCAN_ROWS), max_col=max_col), start=1):
        cols = _map_columns(row, kind)
        if _satisfied(cols, kind) and (best is None or len(cols) > len(best[1])):
            best = (r, cols)
    if best is None:
        raise WorkbookError(f"Cabeçalho da aba '{ws.title}' não encontrado nas primeiras {HEADER_SCAN_ROWS} linhas. "
                            f"Colunas obrigatórias (qualquer uma de cada grupo): {[[ALIASES[kind][f][0] for f in g] for g in REQUIRED[kind]]}.")
    header_row, cols = best
    last = ws.max_row or header_row
    for table in ws.tables.values():                 # se o cabeçalho for o de uma tabela estruturada, a tabela delimita os dados
        c1, r1, c2, r2 = range_boundaries(table.ref)
        if r1 == header_row:
            last = r2
            break
    header_cells = next(ws.iter_rows(min_row=header_row, max_row=header_row, max_col=max_col))
    used = {i for i, _ in cols.values()}
    unmapped = [str(c.value).strip() for i, c in enumerate(header_cells) if c.value not in (None, "") and i not in used]
    rows, blank = [], 0
    for r, cells in enumerate(ws.iter_rows(min_row=header_row + 1, max_row=last, max_col=max_col), start=header_row + 1):
        values = {canon: cells[idx].value for canon, (idx, _) in cols.items()}
        if all(v in (None, "") or (isinstance(v, str) and not v.strip()) for v in values.values()):
            blank += 1
            continue
        fmts = {canon: cells[idx].number_format for canon, (idx, _) in cols.items() if canon in FORMAT_FIELDS}
        rows.append(RawRow(r, values, fmts))
    optional_missing = [f for f in ALIASES[kind] if f not in cols]
    return SheetData(ws.title, kind, header_row, cols, rows, blank, unmapped, optional_missing)
