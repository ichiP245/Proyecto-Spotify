"""Spotify Explorer (Streamlit): subí tu .zip de Spotify y armá tus propios gráficos.

Correr:  pip install -r requirements.txt && streamlit run app.py
Los datos se procesan en memoria del servidor donde corre la app y no se guardan.
"""
import io
import json
import zipfile
from zoneinfo import available_timezones

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Spotify Explorer", page_icon="🎧", layout="wide")

BLUE = "#257de0"
SEQ = ["#cce3fd", "#84b9f3", "#338ced", "#1757ac", "#0e3d7e"]
DOW = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
MONTHS = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]


# ----------------------------------------------------------------------------
# Carga y parseo
# ----------------------------------------------------------------------------
def norm_platform(p) -> str:
    s = (p or "").lower()
    if not s:
        return "Desconocida"
    if "web_player" in s or "web player" in s:
        return "Web player"
    if "android" in s:
        return "Android"
    if s.startswith("ios") or "iphone" in s or "ipad" in s:
        return "iOS"
    if "osx" in s or "os x" in s or "macos" in s or "mac " in s:
        return "macOS"
    if "windows" in s:
        return "Windows"
    if "linux" in s:
        return "Linux"
    if "cast" in s:
        return "Chromecast"
    if "playstation" in s or "ps4" in s or "ps5" in s:
        return "PlayStation"
    if "tv" in s:
        return "TV"
    if any(k in s for k in ("sonos", "alexa", "echo", "speaker")):
        return "Parlante"
    return "Otro"


def _history_jsons(name: str, data: bytes):
    """Devuelve listas de registros (dict) de los JSON de historial que haya en el archivo."""
    out = []
    ok = lambda n: (  # noqa: E731
        any(k in n.lower() for k in ("streaminghistory", "streaming_history"))
        and "video" not in n.lower()
        and "__MACOSX" not in n
        and n.lower().endswith(".json")
    )
    if name.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for n in z.namelist():
                if ok(n):
                    out.append(json.loads(z.read(n)))
    elif name.lower().endswith(".json"):
        out.append(json.loads(data))
    return out


@st.cache_data(show_spinner="Leyendo tu historial…")
def load(files: tuple) -> tuple[pd.DataFrame, int]:
    ext, leg = [], []
    for name, data in files:
        for arr in _history_jsons(name, data):
            if not isinstance(arr, list) or not arr or not isinstance(arr[0], dict):
                continue
            if "ts" in arr[0]:
                ext.extend(arr)
            elif "endTime" in arr[0]:
                leg.extend(arr)
    dropped = 0
    if ext:
        df = pd.DataFrame(ext)
        for c in ["master_metadata_track_name", "episode_name", "episode_show_name",
                  "master_metadata_album_artist_name", "master_metadata_album_album_name",
                  "spotify_track_uri", "spotify_episode_uri", "platform", "conn_country",
                  "reason_start", "reason_end", "shuffle", "skipped"]:
            if c not in df:
                df[c] = None
        has_meta = df["master_metadata_track_name"].notna() | df["episode_name"].notna()
        dropped = int((~has_meta).sum())
        df = df[has_meta]
        out = pd.DataFrame({
            "t": pd.to_datetime(df["ts"], utc=True, errors="coerce"),
            "ms": pd.to_numeric(df["ms_played"], errors="coerce").fillna(0),
            "kind": (df["episode_name"].notna() | df["episode_show_name"].notna()).map({True: "podcast", False: "music"}),
            "artist": df["master_metadata_album_artist_name"],
            "track": df["master_metadata_track_name"],
            "album": df["master_metadata_album_album_name"],
            "show": df["episode_show_name"],
            "uri": df["spotify_track_uri"].fillna(df["spotify_episode_uri"]),
            "plat": df["platform"].map(norm_platform),
            "country": df["conn_country"],
            "re": df["reason_end"],
            "skip": (df["skipped"] == True) | (df["reason_end"] == "fwdbtn"),  # noqa: E712
            "shuffle": df["shuffle"] == True,  # noqa: E712
            "has_skip": df["skipped"].notna() | df["reason_end"].notna(),
        })
    elif leg:
        df = pd.DataFrame(leg)
        df = df[df.get("trackName").notna()]
        out = pd.DataFrame({
            "t": pd.to_datetime(df["endTime"], utc=True, errors="coerce"),
            "ms": pd.to_numeric(df["msPlayed"], errors="coerce").fillna(0),
            "kind": "music", "artist": df["artistName"], "track": df["trackName"],
            "album": None, "show": None, "uri": None, "plat": "Desconocida", "country": None,
            "re": None, "skip": False, "shuffle": False, "has_skip": False,
        })
    else:
        return pd.DataFrame(), 0
    out = out.dropna(subset=["t"]).drop_duplicates(subset=["t", "uri", "track", "ms"])
    return out.sort_values("t").reset_index(drop=True), dropped


# ----------------------------------------------------------------------------
# Helpers de métricas y gráficos
# ----------------------------------------------------------------------------
METRICS = {
    "Horas": "hours", "Reproducciones": "plays", "Artistas únicos": "artists",
    "Temas únicos": "tracks", "% salteados": "skip", "Min. por reproducción": "avgmin",
}


def metric_agg(df: pd.DataFrame, by, metric: str) -> pd.Series:
    g = df.groupby(by, observed=True)
    if metric == "hours":
        return g["ms"].sum() / 3.6e6
    if metric == "plays":
        return g.size()
    if metric == "artists":
        return g["artist"].nunique()
    if metric == "tracks":
        return df.assign(_k=df["artist"].fillna("") + "|" + df["track"].fillna("")).groupby(by, observed=True)["_k"].nunique()
    if metric == "skip":
        return g["skip"].mean() * 100
    if metric == "avgmin":
        return g["ms"].mean() / 60000
    raise ValueError(metric)


def style(fig, height=320):
    fig.update_layout(height=height, margin=dict(l=8, r=8, t=8, b=8), showlegend=False,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="rgba(128,128,128,.2)", zeroline=False)
    return fig


def bar_h(s: pd.Series, ylabel: str, fmt: str = ".1f"):
    s = s.iloc[::-1]
    fig = go.Figure(go.Bar(x=s.values, y=[str(i)[:40] for i in s.index], orientation="h", marker_color=BLUE,
                           text=[format(v, fmt) for v in s.values], textposition="outside", cliponaxis=False,
                           hovertext=[f"{i}<br><b>{format(v, fmt)}</b>" for i, v in s.items()], hoverinfo="text"))
    fig.update_xaxes(title=ylabel)
    return style(fig, max(200, 60 + 28 * len(s)))


def chart(fig, key, table: pd.DataFrame | None = None):
    st.plotly_chart(fig, use_container_width=True, key=key, config={"displaylogo": False})
    if table is not None:
        with st.expander("Ver como tabla"):
            st.dataframe(table, use_container_width=True)


def top_panel(df, key_series, metric, n, title, ylabel, fmt=".1f"):
    st.subheader(title)
    s = metric_agg(df.assign(_k=key_series), "_k", metric).sort_values(ascending=False).head(n)
    if s.empty:
        st.info("Sin datos para estos filtros.")
        return
    chart(bar_h(s, ylabel, fmt), "top_" + title, s.rename(ylabel).reset_index().rename(columns={"_k": "Nombre"}))


# ----------------------------------------------------------------------------
# UI
# ----------------------------------------------------------------------------
st.title("🎧 Spotify Explorer")
st.caption("Subí tu historial de Spotify y armá tus propios gráficos y análisis. "
           "Spotify → Cuenta → Privacidad → «Descargar tus datos» → Extended streaming history.")

uploads = st.file_uploader("Tu .zip de Spotify (podés subir varios)", type=["zip", "json"], accept_multiple_files=True)
if not uploads:
    st.info("Esperando tu archivo. El Extended streaming history da el historial completo y datos de saltos; "
            "el Account data solo trae el último año.")
    st.stop()

try:
    df_all, dropped = load(tuple((u.name, u.getvalue()) for u in uploads))
except Exception as e:  # zip corrupto, JSON inválido, etc.
    st.error(f"No pude leer los archivos: {e}")
    st.stop()
if df_all.empty:
    st.error("No encontré historial de reproducciones. Buscá archivos Streaming_History_Audio_*.json o StreamingHistory*.json dentro del zip.")
    st.stop()
st.success(f"{len(df_all):,} reproducciones cargadas" + (f" ({dropped:,} registros sin metadata omitidos)." if dropped else "."))

# ---- Filtros (sidebar) ----
sb = st.sidebar
sb.header("Filtros")
tzs = sorted(available_timezones())
tz = sb.selectbox("Zona horaria", tzs, index=tzs.index("America/Argentina/Buenos_Aires") if "America/Argentina/Buenos_Aires" in tzs else tzs.index("UTC"))
df_all = df_all.assign(local=df_all["t"].dt.tz_convert(tz))
df_all["date"] = df_all["local"].dt.date
dmin, dmax = df_all["date"].min(), df_all["date"].max()
rng = sb.date_input("Período", (dmin, dmax), min_value=dmin, max_value=dmax)
d0, d1 = (rng if isinstance(rng, tuple) and len(rng) == 2 else (dmin, dmax))
kind = sb.radio("Contenido", ["Música y podcasts", "Solo música", "Solo podcasts"])
minsec = sb.select_slider("Cuenta como reproducción si dura ≥ (seg)", [0, 5, 30, 60, 120], value=30)
plats = sorted(df_all["plat"].unique())
sel_plats = sb.multiselect("Plataformas", plats, default=plats)
q = sb.text_input("Buscar artista / tema / podcast")
sb.divider()
metric_label = sb.radio("Métrica principal", ["Horas", "Reproducciones"], horizontal=True)
metric = METRICS[metric_label]
gran = sb.selectbox("Agrupar tiempo por", ["Día", "Semana", "Mes", "Año"], index=2)
topn = sb.select_slider("Top N", [5, 10, 15, 25, 50], value=10)
PANELS = ["Evolución en el tiempo", "Top artistas", "Top temas", "Top álbumes", "Top podcasts", "Día × hora",
          "Por hora del día", "Por día de la semana", "Plataformas", "Países", "% salteados por mes",
          "Artistas que más salteás", "Artistas nuevos por mes", "Cómo terminan las reproducciones", "Panel personalizado"]
panels = sb.multiselect("Paneles a mostrar", PANELS, default=[p for p in PANELS if p not in ("Países", "Cómo terminan las reproducciones")])

# ---- Aplicar filtros ----
m = df_all["plat"].isin(sel_plats)
if kind == "Solo música":
    m &= df_all["kind"] == "music"
elif kind == "Solo podcasts":
    m &= df_all["kind"] == "podcast"
if q.strip():
    hay = df_all[["artist", "track", "show", "album"]].fillna("").agg(" ".join, axis=1).str.lower()
    m &= hay.str.contains(q.strip().lower(), regex=False)
base_nomin = df_all[m]
dr = (base_nomin["date"] >= d0) & (base_nomin["date"] <= d1)
skip_df = base_nomin[dr]                       # para saltos: sin filtro de duración
base = base_nomin[base_nomin["ms"] >= minsec * 1000]
df = base[(base["date"] >= d0) & (base["date"] <= d1)]
has_skip = bool(df_all["has_skip"].any())
if df.empty:
    st.warning("No hay datos con estos filtros.")
    st.stop()

# ---- KPIs ----
days = df.groupby("date")["ms"].sum()
ds = pd.Series(sorted(days.index))
streak = best = 1
for a, b in zip(ds, ds[1:]):
    streak = streak + 1 if (b - a).days == 1 else 1
    best = max(best, streak)
mus = skip_df[skip_df["kind"] == "music"]
k = st.columns(4)
k[0].metric("Horas escuchadas", f"{df['ms'].sum() / 3.6e6:,.0f}")
k[1].metric("Reproducciones", f"{len(df):,}")
k[2].metric("Artistas únicos", f"{df['artist'].nunique():,}")
k[3].metric("Temas únicos", f"{(df['artist'].fillna('') + '|' + df['track'].fillna('')).nunique():,}")
k = st.columns(4)
k[0].metric("Días con actividad", f"{len(days):,}", help=f"Promedio: {days.mean() / 3.6e6:.1f} h por día activo")
k[1].metric("Racha más larga", f"{best} días")
k[2].metric("Día más intenso", str(days.idxmax()), help=f"{days.max() / 3.6e6:.1f} h ese día")
if has_skip and len(mus):
    k[3].metric("Temas salteados", f"{100 * mus['skip'].mean():.1f}%")
st.divider()

# ---- Paneles ----
def show(name: str) -> bool:
    return name in panels


if show("Evolución en el tiempo"):
    st.subheader(f"Evolución en el tiempo · {metric_label.lower()}")
    freq = {"Día": "D", "Semana": "W-MON", "Mes": "MS", "Año": "YS"}[gran]
    loc = df.set_index("local")
    ser = (loc["ms"].resample(freq).sum() / 3.6e6) if metric == "hours" else loc["ms"].resample(freq).size()
    x = ser.index.tz_localize(None)
    fig = go.Figure(go.Scatter(x=x, y=ser.values, mode="lines", line=dict(color=BLUE, width=2)) if gran in ("Día", "Semana")
                    else go.Bar(x=x, y=ser.values, marker_color=BLUE))
    fig.update_yaxes(title=metric_label, rangemode="tozero")
    chart(style(fig), "time", ser.rename(metric_label).reset_index())

c1, c2 = st.columns(2)
with c1:
    if show("Top artistas"):
        top_panel(df[df["artist"].notna()], df.loc[df["artist"].notna(), "artist"], metric, topn, f"Top {topn} artistas", metric_label)
    if show("Top álbumes"):
        a = df[df["album"].notna()]
        top_panel(a, a["album"] + " — " + a["artist"].fillna(""), metric, topn, f"Top {topn} álbumes", metric_label)
with c2:
    if show("Top temas"):
        a = df[df["track"].notna()]
        top_panel(a, a["track"] + " — " + a["artist"].fillna(""), metric, topn, f"Top {topn} temas", metric_label)
    if show("Top podcasts") and df["show"].notna().any():
        a = df[df["show"].notna()]
        top_panel(a, a["show"], metric, topn, f"Top {topn} podcasts", metric_label)

if show("Día × hora"):
    st.subheader(f"Cuándo escuchás · día × hora · {metric_label.lower()}")
    t = df.assign(dow=df["local"].dt.dayofweek, hour=df["local"].dt.hour)
    z = (t.groupby(["dow", "hour"])["ms"].sum() / 3.6e6 if metric == "hours" else t.groupby(["dow", "hour"]).size()) \
        .unstack(fill_value=0).reindex(index=range(7), columns=range(24), fill_value=0)
    fig = go.Figure(go.Heatmap(z=z.values, x=[f"{h:02d}h" for h in range(24)], y=DOW, xgap=2, ygap=2,
                               colorscale=[[0, SEQ[0]], [.33, SEQ[1]], [.66, SEQ[2]], [1, SEQ[4]]],
                               colorbar=dict(thickness=10, outlinewidth=0)))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    chart(style(fig, 300), "heat", z.set_axis(DOW, axis=0).set_axis([f"{h:02d}h" for h in range(24)], axis=1))

c1, c2 = st.columns(2)
with c1:
    if show("Por hora del día"):
        st.subheader(f"Por hora del día · {metric_label.lower()}")
        s = metric_agg(df, df["local"].dt.hour, metric).reindex(range(24), fill_value=0)
        fig = go.Figure(go.Bar(x=[f"{h:02d}h" for h in s.index], y=s.values, marker_color=BLUE))
        chart(style(fig), "hora", s.rename(metric_label).reset_index())
with c2:
    if show("Por día de la semana"):
        st.subheader(f"Por día de la semana · {metric_label.lower()}")
        s = metric_agg(df, df["local"].dt.dayofweek, metric).reindex(range(7), fill_value=0)
        fig = go.Figure(go.Bar(x=DOW, y=s.values, marker_color=BLUE))
        chart(style(fig), "dow", s.rename(metric_label).reset_index(drop=True))

c1, c2 = st.columns(2)
with c1:
    if show("Plataformas"):
        top_panel(df, df["plat"], metric, 12, f"Plataformas · {metric_label.lower()}", metric_label)
with c2:
    if show("Países") and df["country"].notna().any():
        top_panel(df[df["country"].notna()], df.loc[df["country"].notna(), "country"], metric, topn, f"Países · {metric_label.lower()}", metric_label)

c1, c2 = st.columns(2)
with c1:
    if show("% salteados por mes"):
        st.subheader("% de temas salteados por " + gran.lower())
        if not has_skip:
            st.info("Tu archivo no incluye datos de saltos (el Account data no los trae; el Extended sí).")
        else:
            freq = {"Día": "D", "Semana": "W-MON", "Mes": "MS", "Año": "YS"}[gran]
            s = mus.set_index("local")["skip"].resample(freq).mean().dropna() * 100
            fig = go.Figure(go.Bar(x=s.index.tz_localize(None), y=s.values, marker_color=BLUE))
            fig.update_yaxes(title="% salteados", rangemode="tozero")
            chart(style(fig), "skipmes", s.rename("% salteados").reset_index())
with c2:
    if show("Artistas que más salteás"):
        st.subheader("Artistas que más salteás")
        st.caption("mínimo 15 reproducciones")
        if not has_skip:
            st.info("Tu archivo no incluye datos de saltos.")
        else:
            g = mus[mus["artist"].notna()].groupby("artist")["skip"].agg(["mean", "size"])
            s = (g[g["size"] >= 15]["mean"] * 100).sort_values(ascending=False).head(topn)
            if s.empty:
                st.info("Ningún artista llega a 15 reproducciones con estos filtros.")
            else:
                chart(bar_h(s, "% salteados"), "skipart", s.rename("% salteados").reset_index())

c1, c2 = st.columns(2)
with c1:
    if show("Artistas nuevos por mes"):
        st.subheader("Artistas nuevos por mes")
        st.caption("primera vez que aparecen en tu historial")
        mu = base[(base["kind"] == "music") & base["artist"].notna()]
        first = mu.groupby("artist")["local"].min().dt.tz_localize(None).dt.to_period("M").dt.to_timestamp()
        first = first[(first >= pd.Timestamp(d0).replace(day=1)) & (first <= pd.Timestamp(d1))]
        if first.empty:
            st.info("Sin datos.")
        else:
            s = first.value_counts().sort_index().asfreq("MS", fill_value=0)
            fig = go.Figure(go.Bar(x=s.index, y=s.values, marker_color=BLUE))
            fig.update_yaxes(title="Artistas nuevos", rangemode="tozero")
            chart(style(fig), "nuevos", s.rename("Artistas nuevos").reset_index())
with c2:
    if show("Cómo terminan las reproducciones") and df["re"].notna().any():
        st.subheader("Cómo terminan las reproducciones")
        st.caption("trackdone = terminó solo · fwdbtn = salteado")
        s = df["re"].value_counts().head(12)
        chart(bar_h(s, "Reproducciones", ",.0f"), "razones", s.rename("Reproducciones").reset_index())

# ---- Panel personalizado ----
if show("Panel personalizado"):
    st.divider()
    st.subheader("Panel personalizado")
    DIMS = {
        "Artista": ("artist", True), "Tema": ("track", True), "Álbum": ("album", True), "Podcast": ("show", True),
        "Año": ("year", False), "Mes (cronológico)": ("month", False), "Mes del año": ("moy", False),
        "Día de la semana": ("dow", False), "Hora del día": ("hour", False), "Plataforma": ("plat", True),
        "País": ("country", True), "Música vs podcast": ("kind", True),
    }
    c = st.columns(4)
    dim_l = c[0].selectbox("Agrupar por", list(DIMS))
    met_l = c[1].selectbox("Medir", list(METRICS))
    ctype = c[2].selectbox("Tipo de gráfico", ["Barras", "Barras horizontales", "Línea"])
    order = c[3].selectbox("Orden", ["Automático", "Por valor", "Por etiqueta"])
    dim, entity = DIMS[dim_l]
    mt = METRICS[met_l]
    src = skip_df if mt == "skip" else df
    lc = src["local"]
    key = {
        "artist": src["artist"], "track": src["track"] + " — " + src["artist"].fillna(""),
        "album": src["album"] + " — " + src["artist"].fillna(""), "show": src["show"],
        "year": lc.dt.year, "month": lc.dt.strftime("%Y-%m"), "moy": lc.dt.month, "dow": lc.dt.dayofweek,
        "hour": lc.dt.hour, "plat": src["plat"], "country": src["country"],
        "kind": src["kind"].map({"music": "Música", "podcast": "Podcast"}),
    }[dim]
    s = metric_agg(src.assign(_k=key).dropna(subset=["_k"]), "_k", mt)
    by_value = order == "Por valor" or (order == "Automático" and entity)
    s = s.sort_values(ascending=False) if by_value else s.sort_index()
    if entity and by_value:
        s = s.head(topn)
    s.index = [MONTHS[i - 1] if dim == "moy" else DOW[i] if dim == "dow" else f"{i:02d}h" if dim == "hour" else str(i) for i in s.index]
    if s.empty:
        st.info("Sin datos para esta combinación.")
    else:
        fmt = ".1f" if mt in ("hours", "skip", "avgmin") else ",.0f"
        if ctype == "Barras horizontales":
            fig = bar_h(s, met_l, fmt)
        else:
            fig = go.Figure(go.Scatter(x=s.index, y=s.values, mode="lines+markers", line=dict(color=BLUE, width=2)) if ctype == "Línea"
                            else go.Bar(x=s.index, y=s.values, marker_color=BLUE))
            fig.update_yaxes(title=met_l, rangemode="tozero")
            style(fig)
        chart(fig, "custom", s.rename(met_l).rename_axis(dim_l).reset_index())
        st.download_button("Bajar CSV", s.rename(met_l).rename_axis(dim_l).reset_index().to_csv(index=False).encode(), "spotify-panel.csv", "text/csv")

st.caption("🔒 Los datos se procesan en memoria y no se guardan. En Streamlit corren en el servidor donde esté la app; "
           "si querés que nada salga de tu dispositivo, usá la versión HTML.")
