"""
StreamView Analytics · pipeline de datos (versión EFT)

Lee los dos CSV originales, aplica UNA sola regla de limpieza para todo el
proyecto y genera:
  - data/processed/catalogo_limpio.csv   (una fila por título)
  - data/processed/peliculas_financieras.csv
  - data/processed/streamview_data.json  (datos que usa el dashboard)
  - data/processed/cifras_clave.json      (cifras que citan informe, PPT e infografía)

Reglas (las mismas en dashboard, informe, presentación e infografía):
  1. Un título cuenta una sola vez: género principal = primer género listado;
     país principal = primer país listado.
  2. Faltantes de texto -> "No especificado" (se excluye de los rankings).
  3. Series duplicadas por show_id se eliminan (9 casos).
  4. Calificación: solo títulos con 10 votos o más. Un 0 con 0 votos significa
     "sin votos", no "nota cero".
  5. Popularidad, calificación y ROI se resumen con MEDIANA y siempre con su n.
  6. Finanzas solo para películas con presupuesto >= USD 10.000 e ingresos > 0.
     ROI = ingresos / presupuesto.
  7. Rankings: grupos con al menos 20 películas (finanzas) o 1% de la muestra.

Uso:  python src/pipeline.py      (desde la carpeta raíz del proyecto)
"""
import json
import os
from collections import Counter

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_M = os.path.join(ROOT, "data", "raw", "netflix_movies_detailed_up_to_2025.csv")
RAW_S = os.path.join(ROOT, "data", "raw", "netflix_tv_shows_detailed_up_to_2025.csv")
REF = os.path.join(ROOT, "data", "ref", "referencias_mapa_idiomas.json")
OUT = os.path.join(ROOT, "data", "processed")

NO_SPEC = "No especificado"
MIN_VOTES = 10
MIN_BUDGET = 10_000
MIN_N = 20


def first_item(v):
    if pd.isna(v) or str(v).strip() == "":
        return NO_SPEC
    return str(v).split(",")[0].strip() or NO_SPEC


def load_clean():
    m = pd.read_csv(RAW_M)
    s = pd.read_csv(RAW_S)
    s = s.drop_duplicates(subset="show_id", keep="first")
    df = pd.concat([m, s], ignore_index=True)
    df["genre"] = df["genres"].map(first_item)
    df["country_main"] = df["country"].map(first_item)
    df["director_main"] = df["director"].map(first_item)
    df["language"] = df["language"].fillna("xx")
    df["is_movie"] = (df["type"] == "Movie").astype(int)
    df["rated"] = df["vote_count"] >= MIN_VOTES
    df["rating"] = np.where(df["rated"], df["vote_average"], np.nan)
    df["show_id"] = df["show_id"].astype(str)
    return df


def financial(df):
    f = df[(df["is_movie"] == 1) & (df["budget"] >= MIN_BUDGET) & (df["revenue"] > 0)].copy()
    f["roi"] = f["revenue"] / f["budget"]
    f["profit"] = f["revenue"] - f["budget"]
    return f


def build_dashboard_json(df, f):
    ref = json.load(open(REF, encoding="utf-8"))
    genres = [g for g, _ in Counter(df["genre"]).most_common()]
    countries = [c for c, _ in Counter(df["country_main"]).most_common()]
    langs = [l for l, _ in Counter(df["language"]).most_common()]
    directors = [d for d, _ in Counter(df["director_main"]).most_common()]
    gi = {g: i for i, g in enumerate(genres)}
    ci = {c: i for i, c in enumerate(countries)}
    li = {l: i for i, l in enumerate(langs)}
    di = {d: i for i, d in enumerate(directors)}
    catalog = [
        [int(1 - r.is_movie), gi[r.genre], ci[r.country_main], li[r.language], di[r.director_main],
         int(r.release_year), round(float(r.popularity), 2), round(float(r.vote_average), 2),
         int(r.vote_count), str(r.title)]
        for r in df.itertuples()
    ]
    fin = [
        [gi[r.genre], int(r.release_year), float(r.budget), float(r.revenue), round(float(r.roi), 3),
         float(r.profit), str(r.title), round(float(r.popularity), 2), round(float(r.vote_average), 2),
         ci[r.country_main]]
        for r in f.itertuples()
    ]
    return {
        "dims": {"genres": genres, "countries": countries, "languages": langs,
                 "languageNames": ref["languageNames"], "directors": directors,
                 "years": [int(df.release_year.min()), int(df.release_year.max())],
                 "countryCentroids": ref["countryCentroids"], "worldLand": ref["worldLand"]},
        "catalog": catalog,
        "financial": fin,
        "meta": {"total_catalog": len(df), "total_movies": int(df.is_movie.sum()),
                 "total_tv": int((1 - df.is_movie).sum()),
                 "n_countries": int((df.country_main != NO_SPEC).groupby(df.country_main).any().sum()),
                 "n_languages": int(df.language.nunique()), "n_genres": len(genres),
                 "financial_n": len(f), "min_budget_threshold": MIN_BUDGET, "min_votes": MIN_VOTES,
                 "rated_n": int(df.rated.sum())},
    }


def summarize(roi):
    roi = np.sort(np.asarray(roi))
    n = len(roi)
    return {"n": n, "mediana": float(np.median(roi)), "p25": float(np.percentile(roi, 25)),
            "p75": float(np.percentile(roi, 75)), "pierde_pct": float(100 * (roi < 1).mean()),
            "duplica_pct": float(100 * (roi >= 2).mean())}


def key_figures(df, f):
    out = {}
    out["catalogo"] = {"titulos": len(df), "peliculas": int(df.is_movie.sum()),
                       "series": int((1 - df.is_movie).sum()), "series_duplicadas_eliminadas": 9,
                       "con_nota_10_votos": int(df.rated.sum()),
                       "series_con_nota": int(df[(df.is_movie == 0)].rated.sum()),
                       "peliculas_con_nota": int(df[(df.is_movie == 1)].rated.sum()),
                       "sin_votos": int((df.vote_count == 0).sum())}
    # calificación por año (mediana, >=10 votos)
    r = df[df.rated]
    trend = r.groupby(["release_year", "is_movie"])["rating"].agg(["median", "count"]).reset_index()
    out["nota_por_anio"] = trend.to_dict(orient="records")
    # comparación con el cálculo antiguo (promedio con ceros)
    old = df.groupby(["release_year", "is_movie"])["vote_average"].mean().reset_index()
    out["nota_por_anio_calculo_antiguo"] = old.to_dict(orient="records")
    # audiencia por género y formato
    aud = []
    for (mv, g), grp in df[df.genre != NO_SPEC].groupby(["is_movie", "genre"]):
        rated = grp[grp.rated]
        aud.append({"formato": "Película" if mv else "Serie", "genero": g, "n": len(grp),
                    "pop_mediana": float(grp.popularity.median()),
                    "nota_mediana": float(rated.rating.median()) if len(rated) else None,
                    "n_con_nota": len(rated)})
    out["audiencia_genero"] = aud
    # finanzas
    out["finanzas_total"] = summarize(f.roi) | {"roi_promedio": float(f.roi.mean()), "roi_max": float(f.roi.max())}
    pop_div = float(f.popularity.median())
    roi_div = float(f.roi.median())
    gen = []
    for g, grp in f[f.genre != NO_SPEC].groupby("genre"):
        if len(grp) < MIN_N:
            continue
        st = summarize(grp.roi)
        st.update({"genero": g, "pop_mediana": float(grp.popularity.median())})
        hi_r, hi_p = st["mediana"] >= roi_div, st["pop_mediana"] >= pop_div
        st["cuadrante"] = ("Priorizar" if hi_r and hi_p else "Licenciar o comprar" if hi_r
                           else "Controlar presupuesto" if hi_p else "Evitar")
        gen.append(st)
    out["finanzas_genero"] = sorted(gen, key=lambda x: -x["mediana"])
    out["matriz_cortes"] = {"roi_mediano": roi_div, "pop_mediana": pop_div}
    cty = []
    for c, grp in f[f.country_main != NO_SPEC].groupby("country_main"):
        if len(grp) < MIN_N:
            continue
        st = summarize(grp.roi)
        st.update({"pais": c, "pop_mediana": float(grp.popularity.median())})
        cty.append(st)
    out["finanzas_pais"] = sorted(cty, key=lambda x: -x["mediana"])
    brackets = [("Menos de USD 1M", 0, 1e6), ("USD 1–10M", 1e6, 1e7), ("USD 10–50M", 1e7, 5e7),
                ("Más de USD 50M", 5e7, 1e13)]
    out["finanzas_tramo"] = [summarize(f[(f.budget >= lo) & (f.budget < hi)].roi) | {"tramo": t}
                             for t, lo, hi in brackets]
    gt = []
    for g in ["Horror", "Animation", "Documentary", "Action", "Drama", "Thriller", "Comedy"]:
        for t, lo, hi in brackets:
            grp = f[(f.genre == g) & (f.budget >= lo) & (f.budget < hi)]
            if len(grp) >= 5:
                gt.append(summarize(grp.roi) | {"genero": g, "tramo": t})
    out["finanzas_genero_tramo"] = gt
    return out


def ppt_chart_data(k):
    """Series que usa la presentación (src/presentacion.js)."""
    import pandas as pd
    t = pd.DataFrame(k["nota_por_anio"]); o = pd.DataFrame(k["nota_por_anio_calculo_antiguo"])
    yrs = list(range(2010, 2025))
    g = lambda d, y, mv, col: round(float(d[(d.release_year == y) & (d.is_movie == mv)][col].iloc[0]), 2)
    return {"years": yrs,
            "new_tv": [g(t, y, 0, "median") for y in yrs], "new_mv": [g(t, y, 1, "median") for y in yrs],
            "old_tv": [g(o, y, 0, "vote_average") for y in yrs], "old_mv": [g(o, y, 1, "vote_average") for y in yrs],
            "roi_genre": [[x["genero"], round(x["mediana"], 2), x["n"]] for x in k["finanzas_genero"]],
            "tramos": [[x["tramo"], round(x["pierde_pct"]), round(100 - x["pierde_pct"] - x["duplica_pct"]),
                        round(x["duplica_pct"]), x["n"], round(x["mediana"], 2)] for x in k["finanzas_tramo"]]}


def main():
    os.makedirs(OUT, exist_ok=True)
    df = load_clean()
    f = financial(df)
    cols = ["show_id", "type", "title", "genre", "country_main", "language", "release_year",
            "popularity", "vote_average", "vote_count", "rated", "rating", "budget", "revenue"]
    df[cols].to_csv(os.path.join(OUT, "catalogo_limpio.csv"), index=False, encoding="utf-8-sig")
    f[cols + ["roi", "profit"]].to_csv(os.path.join(OUT, "peliculas_financieras.csv"), index=False, encoding="utf-8-sig")
    with open(os.path.join(OUT, "streamview_data.json"), "w", encoding="utf-8") as fh:
        json.dump(build_dashboard_json(df, f), fh, ensure_ascii=False, separators=(",", ":"))
    k = key_figures(df, f)
    with open(os.path.join(OUT, "cifras_clave.json"), "w", encoding="utf-8") as fh:
        json.dump(k, fh, ensure_ascii=False, indent=1, default=float)
    with open(os.path.join(OUT, "datos_graficos_ppt.json"), "w", encoding="utf-8") as fh:
        json.dump(ppt_chart_data(json.loads(json.dumps(k, default=float))), fh, ensure_ascii=False)
    print(f"Catálogo: {len(df)} títulos · películas con finanzas: {len(f)}")


if __name__ == "__main__":
    main()
