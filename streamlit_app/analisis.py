"""Los análisis: cada función recibe reproducciones (DataFrame) y devuelve una tabla lista para graficar.

Acá no hay nada de Streamlit ni de Plotly, así que se puede usar también desde un notebook:
    from datos import cargar, con_hora_local
    h = cargar([("mi.zip", open("mi.zip", "rb").read())])
    df = con_hora_local(h.df, "America/Argentina/Buenos_Aires")
"""
import pandas as pd

HORA_MS = 3.6e6
WARM_MESES = 2          # meses iniciales del historial que se omiten (ahí todo cuenta como nuevo)
SKIP_MIN = 15           # reproducciones mínimas para el ranking de salteados
VIDA_MIN = 15           # reproducciones mínimas para vida útil y abandonados
ABANDONO_DIAS = 90
LOOP_GAP = pd.Timedelta(minutes=30)
OBS_SEMANAS, OBS_PARTE, OBS_MIN = 4, .5, 10
SLOPE_N, SLOPE_MIN_DIAS = 25, 30

UN_DIA = pd.Timedelta(days=1)


# ---------- base ----------
def filtrar(df, *, tipo=None, plataformas=None, texto=""):
    m = pd.Series(True, index=df.index)
    if tipo:
        m &= df["kind"] == tipo
    if plataformas is not None:
        m &= df["plat"].isin(plataformas)
    if texto.strip():
        m &= df["busqueda"].str.contains(texto.strip().lower(), regex=False)
    return df[m]


def en_rango(df, desde, hasta):
    return df[df["dia"].between(desde, hasta)]


def musica(df, col="artist"):
    return df[(df["kind"] == "music") & df[col].notna()]


def medir(df, por, metrica):
    """Horas ('horas') o cantidad de reproducciones ('plays') por grupo."""
    g = df.groupby(por, sort=False)
    return g["ms"].sum() / HORA_MS if metrica == "horas" else g.size().astype(float)


def top(df, por, metrica, n):
    return medir(df[df[por].notna()], por, metrica).sort_values(ascending=False, kind="stable").head(n)


def meses(desde, hasta):
    return pd.date_range(desde.replace(day=1), hasta.replace(day=1), freq="MS")


def sin_arranque(eje, inicio_historial):
    """Saca del eje los primeros WARM_MESES del historial. Devuelve (eje, aclaración)."""
    arranque = pd.date_range(inicio_historial.replace(day=1), periods=WARM_MESES, freq="MS")
    fuera = eje[eje.isin(arranque)]
    nota = ""
    if len(fuera):
        nota = (f" · se omite{'n' if len(fuera) > 1 else ''} {' y '.join(fuera.strftime('%m/%Y'))}, "
                "el arranque de tu historial (ahí todo cuenta como nuevo)")
    return eje[~eje.isin(arranque)], nota


# ---------- resumen ----------
def resumen(df, df_saltos, desde, hasta):
    """Los números de las tarjetas. df_saltos: las mismas reproducciones sin el filtro de duración."""
    por_dia = df.groupby("dia")["ms"].sum()
    corte = por_dia.index.to_series().diff() != UN_DIA
    mus = df_saltos[df_saltos["kind"] == "music"]
    periodo = (hasta - desde).days + 1
    ms = df["ms"].sum()
    return {
        "minutos": ms / 6e4, "horas": ms / HORA_MS, "dias_audio": ms / 864e5, "plays": len(df),
        "artistas": df["artist"].nunique(), "temas": df["tema"].nunique(),
        "dias": len(por_dia), "periodo": periodo, "pct_dias": 100 * len(por_dia) / periodo,
        "prom_dia": ms / HORA_MS / len(por_dia), "racha": int(corte.cumsum().value_counts().max()),
        "dia_top": por_dia.idxmax(), "dia_top_h": por_dia.max() / HORA_MS,
        "salteados": 100 * mus["skip"].mean() if mus["has_skip"].any() else None,
        "aleatorio": 100 * mus["shuffle"].mean() if mus["shuffle"].any() else None,
    }


# ---------- horarios ----------
def en_el_tiempo(df, metrica, gran):
    """gran: 'dia', 'semana' (arranca el lunes), 'mes' o 'anio'. Rellena con 0 los períodos sin escuchas."""
    if gran == "semana":
        clave, freq = df["dia"] - pd.to_timedelta(df["dow"], unit="D"), "7D"
    elif gran == "anio":
        clave, freq = pd.to_datetime(df["anio"].astype(str) + "-01-01"), "YS"
    else:
        clave, freq = df[gran], {"dia": "D", "mes": "MS"}[gran]
    s = medir(df.assign(_k=clave), "_k", metrica)
    return s.reindex(pd.date_range(s.index.min(), s.index.max(), freq=freq), fill_value=0.0)


def dia_por_hora(df, metrica):
    return medir(df, ["dow", "hora"], metrica).unstack(fill_value=0).reindex(
        index=range(7), columns=range(24), fill_value=0)


def por_hora(df, metrica):
    return medir(df, "hora", metrica).reindex(range(24), fill_value=0)


def por_dia_semana(df, metrica):
    return medir(df, "dow", metrica).reindex(range(7), fill_value=0)


# ---------- tops ----------
def ranking_anual(df, metrica, n=SLOPE_N):
    """Puesto de cada artista en el top n de cada año. None si no hay al menos 2 años."""
    mus = musica(df)
    dias = mus.groupby("anio")["dia"].nunique()
    anios, omitidos = list(dias.index), []
    buenos = [a for a in anios if dias[a] >= SLOPE_MIN_DIAS]
    if len(buenos) >= 2:   # un año con pocos días (p. ej. el primero) arma un ranking sin sentido
        omitidos, anios = [a for a in anios if a not in buenos], buenos
    if len(anios) < 2:
        return None
    tops = {a: top(mus[mus["anio"] == a], "artist", metrica, n) for a in anios}
    puesto = pd.DataFrame({a: pd.Series(range(1, len(s) + 1), index=s.index, dtype=float) for a, s in tops.items()})
    puesto = puesto.sort_values([anios[-1], anios[0]])
    n_meses = mus.groupby("anio")["mes"].nunique()
    return {"puesto": puesto, "valor": pd.DataFrame(tops).reindex(puesto.index), "omitidos": omitidos,
            "incompletos": [a for a in (anios[0], anios[-1]) if n_meses[a] < 12]}


def repetidos_en_un_dia(df, n):
    g = musica(df, "track").groupby(["tema", "dia"], sort=False).size().rename("veces").reset_index()
    return g[g["veces"] > 1].sort_values(["veces", "dia"], ascending=False, kind="stable").head(n).reset_index(drop=True)


def dias_seguidos(df, n):
    d = musica(df, "track")[["tema", "dia"]].drop_duplicates().sort_values(["tema", "dia"])
    corte = (d["tema"] != d["tema"].shift()) | (d["dia"].diff() != UN_DIA)
    r = d.groupby(corte.cumsum()).agg(
        tema=("tema", "first"), desde=("dia", "min"), hasta=("dia", "max"), dias=("dia", "size"))
    return r[r["dias"] >= 2].sort_values(["dias", "hasta"], ascending=False, kind="stable").head(n).reset_index(drop=True)


def loops(df, todo, n):
    """todo: todas las reproducciones del rango (sin búsqueda ni otros filtros), para que un tema que el filtro
    oculta igual corte el loop. Después se muestran solo los temas que están en df."""
    k = todo["tema"].where(todo["kind"] == "music")
    pausa = todo["t"] - pd.to_timedelta(todo["ms"], unit="ms") - todo["t"].shift()   # t es el final de cada una
    sigue = k.notna() & (k == k.shift()) & (pausa <= LOOP_GAP)
    r = pd.DataFrame({"tema": k, "dia": todo["dia"]}).groupby((~sigue).cumsum()).agg(
        tema=("tema", "first"), dia=("dia", "first"), veces=("dia", "size"))
    r = r[(r["veces"] >= 2) & r["tema"].isin(musica(df, "track")["tema"].unique())]
    return r.sort_values(["veces", "dia"], ascending=False, kind="stable").head(n).reset_index(drop=True)


# ---------- evolución ----------
def obsesiones(df, por, hasta, n):
    """Artistas o temas (por='artist'|'tema') con más de la mitad de sus escuchas en OBS_SEMANAS o menos."""
    lunes0 = pd.Timestamp(1970, 1, 5)
    d = musica(df, por)
    d = d.assign(sem=(d["dia"] - lunes0).dt.days // 7)
    tot = d.groupby(por).size()
    d = d[d[por].isin(tot[tot >= OBS_MIN].index)]
    ultima = (hasta - lunes0).days // 7
    filas = []
    for k, g in d.groupby(por, sort=False):
        sem = g["sem"].value_counts().to_dict()
        ini = max(sorted(sem), key=lambda w: sum(sem.get(w + j, 0) for j in range(OBS_SEMANAS)))
        ventana = [w for w in range(ini, ini + OBS_SEMANAS) if w in sem]
        pico = sum(sem[w] for w in ventana)
        if pico < OBS_MIN or pico / len(g) < OBS_PARTE:
            continue
        filas.append((k, lunes0 + 7 * ini * UN_DIA, lunes0 + (7 * ventana[-1] + 6) * UN_DIA, pico, 100 * pico / len(g),
                      ultima - ventana[-1] < OBS_SEMANAS))
    r = pd.DataFrame(filas, columns=["nombre", "desde", "hasta", "pico", "parte", "en_curso"])
    return r.sort_values("pico", ascending=False, kind="stable").head(n).reset_index(drop=True)


def fidelidad(df, metrica, n, desde, hasta):
    """% de cada mes que se llevan los n artistas más escuchados de ese mes."""
    v = medir(musica(df), ["mes", "artist"], metrica)
    del_top = v.sort_values(ascending=False).groupby("mes").head(n).groupby("mes").sum()
    return (100 * del_top / v.groupby("mes").sum()).reindex(meses(desde, hasta)).fillna(0)


def descubrimiento(df, base, metrica, desde, hasta, inicio):
    """% de cada mes en temas que nunca habían sonado. base: igual que df pero sin recortar por fecha."""
    primero = musica(base, "track").groupby("tema")["mes"].min()
    d = musica(df, "track")
    nuevos = medir(d[d["tema"].map(primero) == d["mes"]], "mes", metrica)
    eje, nota = sin_arranque(meses(desde, hasta), inicio)
    return (100 * nuevos / medir(d, "mes", metrica)).reindex(eje).fillna(0), nota


def artistas_nuevos(base, desde, hasta, inicio):
    primero = musica(base).groupby("artist")["mes"].min()
    eje, nota = sin_arranque(meses(desde, hasta), inicio)
    return primero.value_counts().reindex(eje, fill_value=0), nota


def _tramo(df):
    g = musica(df).groupby("artist", sort=False)["dia"].agg(["min", "max", "size"])
    g = g.set_axis(["primera", "ultima", "plays"], axis=1).rename_axis("artista").reset_index()
    return g[g["plays"] >= VIDA_MIN].copy()


def vida_util(df, n):
    g = _tramo(df)
    g["meses"] = (g["ultima"] - g["primera"]).dt.days / 30.44
    return g.sort_values(["meses", "plays"], ascending=False, kind="stable").head(n).reset_index(drop=True)


def abandonados(df, n):
    g = _tramo(df)
    g["hace"] = (df["dia"].max() - g["ultima"]).dt.days
    return g[g["hace"] >= ABANDONO_DIAS].sort_values("plays", ascending=False, kind="stable").head(n).reset_index(drop=True)


# ---------- otros ----------
def mas_salteados(df_saltos, n):
    g = musica(df_saltos).groupby("artist", sort=False)["skip"].agg(["mean", "size"])
    return (100 * g.loc[g["size"] >= SKIP_MIN, "mean"]).sort_values(ascending=False, kind="stable").head(n)


def unicos(df, vista, n):
    """vista: 'temas_artista', 'temas_anio' o 'artistas_anio'."""
    d = musica(df)
    d = d[d["track"].notna()]
    if vista == "temas_artista":
        return d.groupby("artist", sort=False)["tema"].nunique().sort_values(ascending=False, kind="stable").head(n)
    return d.groupby("anio")["tema" if vista == "temas_anio" else "artist"].nunique()


# ---------- playlists ----------
def cruzar_playlists(df, playlists):
    """El historial no dice desde qué playlist sonó cada tema. Aproximación: una reproducción suma a una playlist si
    el tema está en ella y sonó después de que lo agregaste. Si está en dos playlists, suma en las dos."""
    c = df.loc[df["nk"].notna(), ["nk", "dia", "mes", "ms"]].merge(playlists, on="nk")
    return c[c["dia"] >= c["desde"]]


def orden_playlists(todo, playlists):
    """Horas por playlist en los últimos 12 meses del historial, de mayor a menor (incluye las que dan 0)."""
    ult = todo[(todo["ms"] >= 30_000) & (todo["dia"] > todo["dia"].max() - pd.DateOffset(years=1))]
    nombres = playlists["playlist"].unique()
    return medir(cruzar_playlists(ult, playlists), "playlist", "horas").reindex(nombres, fill_value=0).sort_values(
        ascending=False, kind="stable")


def playlists_por_mes(df, playlists, elegidas, metrica, desde, hasta):
    c = cruzar_playlists(df, playlists[playlists["playlist"].isin(elegidas)])
    return medir(c, ["mes", "playlist"], metrica).unstack(fill_value=0).reindex(
        index=meses(desde, hasta), columns=elegidas, fill_value=0)
