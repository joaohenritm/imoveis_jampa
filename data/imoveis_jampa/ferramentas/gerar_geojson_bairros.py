"""Gera imoveis/geo/bairros_joao_pessoa.geojson a partir da malha de bairros do IBGE (Censo 2022).

Só precisa rodar de novo se o IBGE atualizar a malha.
    1. Baixe https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/bairros/shp/UF/PB_bairros_CD2022.zip
    2. Descompacte e rode:  python ferramentas/gerar_geojson_bairros.py <pasta>/PB_bairros_CD2022
"""
import json
import sys
from pathlib import Path

import shapefile  # pip install pyshp

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from imoveis import normalizar as norm  # noqa: E402

DESTINO = Path(__file__).resolve().parent.parent / "imoveis" / "geo" / "bairros_joao_pessoa.geojson"
TOLERANCIA = 0.00012  # ~13 m: simplifica o contorno sem perder a forma


def simplificar_anel(pts, tol):
    """Anel fechado: divide no ponto mais distante do início e simplifica cada metade."""
    if len(pts) < 5:
        return pts
    x0, y0 = pts[0]
    k = max(range(len(pts)), key=lambda i: (pts[i][0] - x0) ** 2 + (pts[i][1] - y0) ** 2)
    return simplificar(pts[: k + 1], tol)[:-1] + simplificar(pts[k:], tol)


def simplificar(pts, tol):
    """Douglas-Peucker (linha aberta)."""
    if len(pts) < 3:
        return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    dx, dy = x2 - x1, y2 - y1
    norma = (dx * dx + dy * dy) ** 0.5 or 1e-12
    dmax, idx = 0, 0
    for i in range(1, len(pts) - 1):
        x, y = pts[i]
        d = abs(dy * x - dx * y + x2 * y1 - y2 * x1) / norma
        if d > dmax:
            dmax, idx = d, i
    if dmax <= tol:
        return [pts[0], pts[-1]]
    return simplificar(pts[: idx + 1], tol)[:-1] + simplificar(pts[idx:], tol)


def main(caminho):
    sf = shapefile.Reader(caminho, encoding="utf-8")
    feats = []
    for sr in sf.shapeRecords():
        rec = sr.record.as_dict()
        if rec["NM_MUN"] != "João Pessoa":
            continue
        geo = sr.shape.__geo_interface__
        polys = geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]
        novos = []
        for poly in polys:
            aneis = []
            for anel in poly:
                s = simplificar_anel([tuple(p) for p in anel], TOLERANCIA)
                if len(s) >= 4:
                    aneis.append([[round(x, 5), round(y, 5)] for x, y in s])
            if aneis:
                novos.append(aneis)
        feats.append({
            "type": "Feature",
            "properties": {"bairro": norm.bairro(rec["NM_BAIRRO"]), "nome_ibge": rec["NM_BAIRRO"],
                           "cd_bairro": rec["CD_BAIRRO"]},
            "geometry": {"type": "MultiPolygon", "coordinates": novos},
        })
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False,
                                  separators=(",", ":")), encoding="utf-8")
    print(f"{len(feats)} bairros -> {DESTINO} ({DESTINO.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main(sys.argv[1])
