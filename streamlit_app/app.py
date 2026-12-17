"""Spotify Explorer (Streamlit): la interfaz.

Correr desde la raíz del repo:  python -m streamlit run streamlit_app/app.py

datos.py lee el zip, analisis.py calcula y graficos.py dibuja. Los datos viven en la memoria de la sesión de cada
persona (no se usa st.cache_data, que se comparte entre sesiones) y no se escriben en disco.
"""
from datetime import timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import analisis as an
import graficos as gr
from datos import cargar, con_hora_local, ejemplo

st.set_page_config(page_title="Spotify Explorer", page_icon="🎧", layout="wide")
st.html("""<style>
.stApp{background:linear-gradient(#1d5a35,#121212 380px) no-repeat #121212}
header[data-testid=stHeader]{background:transparent}
.stMainBlockContainer{max-width:1280px;padding-top:3.5rem}
h1{letter-spacing:-.035em!important;font-weight:700!important}
[class*=st-key-panel_]{background:#181818;border-radius:8px;padding:18px}
[data-testid=stMultiSelect] [data-tag],[data-testid=stMultiSelect] [data-tag] *{color:#000!important}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}
.kpi{background:#181818;border-radius:8px;padding:14px 16px}
.kpi .v{font-size:27px;line-height:1.2;font-weight:700;letter-spacing:-.03em}
.kpi .l{font-size:13px;color:#b3b3b3}.kpi .d{font-size:12px;color:#b3b3b3;margin-top:2px}
.kpi:first-child{grid-column:span 2;grid-row:span 2;background:#1ed760;color:#000;display:flex;flex-direction:column;justify-content:space-between;padding:20px}
.kpi:first-child .l{color:#000;font-size:17px;font-weight:700}
.kpi:first-child .v{font-size:clamp(44px,6vw,80px);line-height:1;letter-spacing:-.05em}
@media (max-width:640px){.st-key-deslizable{overflow-x:auto}.st-key-fig_anual{min-width:860px}.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.kpi:first-child{grid-row:auto;gap:14px}.kpi .v{font-size:22px}}
</style>""")

METRICAS = {"Horas escuchadas": ("horas", "Horas", gr.horas), "Reproducciones": ("plays", "Reproducciones", gr.entero)}
GRANOS = {"Día": ("dia", "%d/%m/%Y"), "Semana": ("semana", "semana del %d/%m/%Y"), "Mes": ("mes", "%m/%Y"), "Año": ("anio", "%Y")}
DURACIONES = {0: "Cualquier duración", 5: "≥ 5 s", 30: "≥ 30 s (como Wrapped)", 60: "≥ 60 s", 120: "≥ 2 min"}
PERIODOS = {"Todo": None, "Este año": "anio", "Últimos 12 meses": 365, "Últimos 90 días": 90, "Últimos 30 días": 30, "Personalizado": None}
TIPOS = {"Música y podcasts": None, "Solo música": "music", "Solo podcasts": "podcast"}
PANELES = {
    "Tops": ["Top artistas", "Top temas", "Top álbumes", "Top podcasts", "Ranking año a año", "Más repetidos en un día",
             "Días seguidos con un tema", "Temas en loop"],
    "Horarios": ["Día × hora", "Por hora del día", "Por día de la semana", "Evolución en el tiempo"],
    "Evolución": ["Obsesiones", "Fidelidad a tu top", "Descubrimiento", "Artistas nuevos", "Vida útil", "Abandonados"],
    "Otros": ["Artistas que más salteás", "Panel personalizado"],
    "Playlists": ["Playlists mes a mes"],
}
FECHA = st.column_config.DateColumn(format="DD/MM/YYYY")


def zona_horaria() -> str:
    """La del navegador de quien mira la página."""
    try:
        return ZoneInfo(st.context.timezone).key
    except Exception:   # el navegador no la informó o no existe en este sistema
        return "America/Argentina/Buenos_Aires"


# ---------- carga ----------
st.title("Spotify Explorer")
st.markdown("Subí tu historial de Spotify y armá tus propios gráficos y análisis.")

subidos = st.file_uploader("Tu .zip de Spotify (podés subir varios juntos)", type=["zip", "json"], accept_multiple_files=True)
if subidos:
    st.session_state.pop("ejemplo", None)
elif st.session_state.get("ejemplo"):
    if st.button("Salir de los datos de ejemplo"):
        del st.session_state["ejemplo"]
        st.rerun()
elif st.button("Probar con datos de ejemplo"):
    st.session_state["ejemplo"] = True
    st.rerun()

fuente = tuple(u.file_id for u in subidos) if subidos else "ejemplo" if st.session_state.get("ejemplo") else None
if fuente is None:
    for k in ("historial", "fuente"):
        st.session_state.pop(k, None)
    st.info("Sirve el **Extended streaming history** (recomendado: trae todo tu historial) o el **Account data** "
            "(último año y tus playlists).\n\n¿Cómo lo pido? Spotify → Cuenta → Privacidad → «Descargar tus datos». "
            "El Extended tarda hasta 30 días.")
    st.caption("En esta versión el archivo viaja al servidor donde corre la app (si la corrés en tu compu, es tu compu). "
               "Se procesa en memoria y no se guarda en disco.")
    st.stop()

if st.session_state.get("fuente") != fuente:
    with st.spinner("Leyendo tu historial…"):
        h = ejemplo() if fuente == "ejemplo" else cargar([(u.name, u.getvalue()) for u in subidos])
        ignorados = f" Se ignoró: {', '.join(h.ignorados)}." if h.ignorados else ""
        if h.df.empty:
            st.error("No encontré historial de reproducciones en esos archivos. Subí el .zip que te manda Spotify "
                     "(adentro tiene archivos `Streaming_History_Audio_*.json` o `StreamingHistory*.json`)." + ignorados)
            st.stop()
        h.df = con_hora_local(h.df, zona_horaria())
        st.session_state.update(historial=h, fuente=fuente)
        for k in ("periodo", "rango", "plataformas", "playlists", "colores_pl"):   # filtros que dependen del archivo
            st.session_state.pop(k, None)

h = st.session_state["historial"]
TODO = h.df
if fuente == "ejemplo":
    st.caption("Datos de ejemplo generados al azar (no son reales).")
else:
    st.caption(f"{gr.entero(len(TODO))} reproducciones cargadas."
               + (f" {gr.entero(h.omitidos)} registros sin metadata omitidos." if h.omitidos else "")
               + (f" Se ignoró: {', '.join(h.ignorados)}." if h.ignorados else ""))
if h.solo_cuenta:
    st.info("Subiste el «Account data» (último año). No trae álbumes, plataformas ni saltos, así que esos paneles no aparecen. "
            "Con el «Extended streaming history» tenés todo tu historial y esos datos.")

# ---------- filtros ----------
INICIO, FIN = TODO["dia"].iloc[0], TODO["dia"].iloc[-1]
d0, d1 = INICIO.date(), FIN.date()


def aplicar_periodo():
    p = PERIODOS[st.session_state["periodo"]]
    if st.session_state["periodo"] != "Personalizado":
        desde = d0 if p is None else d1.replace(month=1, day=1) if p == "anio" else d1 - timedelta(days=p)
        st.session_state["rango"] = (max(desde, d0), d1)


def rango_a_mano():
    st.session_state["periodo"] = "Personalizado"


with st.sidebar:
    st.header("Filtros")
    st.session_state.setdefault("rango", (d0, d1))
    st.selectbox("Período", list(PERIODOS), key="periodo", on_change=aplicar_periodo)
    if d0 < d1:
        desde, hasta = st.slider("Fechas", d0, d1, key="rango", format="DD/MM/YYYY", on_change=rango_a_mano)
    else:
        desde, hasta = d0, d1
    tipo = TIPOS[st.selectbox("Contenido", list(TIPOS))]
    min_seg = st.selectbox("Cuenta como reproducción si dura…", list(DURACIONES), index=2, format_func=DURACIONES.get)
    metrica, nombre_m, fmt = METRICAS[st.selectbox("Métrica principal", list(METRICAS))]
    gran, fmt_fecha = GRANOS[st.selectbox("Agrupar tiempo por", list(GRANOS), index=2)]
    n = st.selectbox("Top N", [5, 10, 15, 25, 50], index=1)
    todas = sorted(TODO["plat"].unique())
    plats = st.multiselect("Plataformas", todas, key="plataformas", placeholder="Todas") if len(todas) > 1 else []
    texto = st.text_input("Buscar artista / tema / podcast", placeholder="ej. Daft Punk")
    ocultos = st.multiselect("Ocultar paneles", [p for ps in PANELES.values() for p in ps], placeholder="Ninguno")

desde, hasta = pd.Timestamp(desde), pd.Timestamp(hasta)
nombre_min = nombre_m.lower()
sin_minimo = an.filtrar(TODO, tipo=tipo, plataformas=plats or None, texto=texto)
base = sin_minimo[sin_minimo["ms"] >= min_seg * 1000]      # todas las fechas: sirve para saber qué es nuevo
df = an.en_rango(base, desde, hasta)
df_saltos = an.en_rango(sin_minimo, desde, hasta)          # los saltos ignoran la duración mínima
if df.empty:
    st.warning("No hay datos con estos filtros.")
    st.stop()

# ---------- resumen ----------
r = an.resumen(df, df_saltos, desde, hasta)
kpis = [
    ("Minutos escuchados", gr.entero(r["minutos"]), ""),
    ("Horas escuchadas", gr.entero(r["horas"]), f"≈ {gr.entero(r['dias_audio'])} días de audio"),
    ("Reproducciones", gr.entero(r["plays"]), ""), ("Artistas únicos", gr.entero(r["artistas"]), ""),
    ("Temas únicos", gr.entero(r["temas"]), ""), ("Días con actividad", gr.entero(r["dias"]), ""),
    ("% de días con actividad", f"{r['pct_dias']:.0f}%", f"de los {gr.entero(r['periodo'])} días del período"),
    ("Promedio por día activo", gr.horas(r["prom_dia"]), ""),
    ("Racha más larga", f"{gr.entero(r['racha'])} días", "escuchando todos los días"),
    ("Día más intenso", f"{r['dia_top']:%d/%m/%Y}", gr.horas(r["dia_top_h"])),
]
if r["salteados"] is not None:
    kpis.append(("Temas salteados", gr.pct(r["salteados"]), "sin filtrar por duración"))
if r["aleatorio"] is not None:
    kpis.append(("En aleatorio", f"{r['aleatorio']:.0f}%", ""))
st.html('<div class="kpis">' + "".join(
    f'<div class="kpi"><div class="l">{a}</div><div class="v">{b}</div><div class="d">{c}</div></div>' for a, b, c in kpis) + "</div>")

with st.expander("Resumen como imagen"):
    solo_musica = df[df["kind"] == "music"]
    mejores = solo_musica[solo_musica["tema"].isin(an.top(solo_musica, "tema", metrica, 5).index)].drop_duplicates("tema").set_index("tema")
    st.caption("Usa los filtros elegidos. Para bajarla, tocá la cámara que aparece arriba a la derecha de la imagen.")
    st.plotly_chart(gr.tarjeta(
        "Mi Spotify",
        [f"{desde:%d/%m/%Y} → {hasta:%d/%m/%Y} ({gr.entero(r['periodo'])} días)", f"Cuenta como reproducción si dura: {DURACIONES[min_seg].split(' (')[0].lower()}"],
        [("Minutos escuchados", gr.entero(r["minutos"])), ("Días con actividad", gr.entero(r["dias"])),
         ("Artistas", gr.entero(solo_musica["artist"].nunique())), ("Canciones", gr.entero(solo_musica["tema"].nunique()))],
        list(an.top(solo_musica, "artist", metrica, 5).index),
        [(mejores.at[t, "track"], mejores.at[t, "artist"] or "") for t in an.top(solo_musica, "tema", metrica, 5).index],
        f"Spotify Explorer · ranking por {nombre_min}"),
        width="content", theme=None, key="tarjeta", config=gr.config("mi-spotify"))


# ---------- paneles ----------
def panel(nombre, titulo, sub=""):
    """Tarjeta con título. Devuelve None si la persona ocultó el panel."""
    if nombre in ocultos:
        return None
    c = st.container(key="panel_" + nombre.replace(" ", "_"))
    c.markdown(f"**{titulo}**")
    if sub:
        c.caption(sub)
    return c


def mostrar(c, fig, tabla, nombre, donde=None):
    (donde or c).plotly_chart(fig, theme=None, key="fig_" + nombre, config=gr.config("spotify-" + nombre))
    with c.expander("Ver como tabla"):
        st.dataframe(tabla, hide_index=True)


def tabla(c, t, columnas, vacio, **config):
    """columnas: nombre interno -> título. Numera las filas desde 1."""
    if t.empty:
        c.info(vacio)
        return
    t = t[list(columnas)].rename(columns=columnas)
    t.insert(0, "#", range(1, len(t) + 1))
    fechas = {k: FECHA for k in t.columns if pd.api.types.is_datetime64_any_dtype(t[k])}
    c.dataframe(t, hide_index=True, height="content", column_config={"#": st.column_config.NumberColumn(width=40)} | fechas | config)


def panel_top(nombre, columna, que):
    s = an.top(df, columna, metrica, n)
    if nombre == "Top podcasts" and s.empty:
        return
    if c := panel(nombre, f"Top {n} {que}"):
        if s.empty:
            c.info("Sin datos para estos filtros.")
        else:
            mostrar(c, gr.ranking(s, nombre_m, fmt), s.rename(nombre_m).rename_axis("Nombre").reset_index(), columna)


def panel_mensual(nombre, titulo, sub, s, titulo_y, f, tope=None):
    if c := panel(nombre, titulo, sub):
        if s.empty:
            c.info("El rango elegido cae entero en el arranque de tu historial, donde todo cuenta como nuevo.")
        else:
            et = s.index.strftime("%m/%Y")
            mostrar(c, gr.barras(s.index, s.values, titulo_y, f, et, tope),
                    pd.DataFrame({"Mes": et, titulo_y: s.values}), titulo_y)


def entero_pct(v):
    return f"{v:.0f}%"


def tab_tops():
    a, b = st.columns(2)
    with a:
        panel_top("Top artistas", "artist", "artistas")
    with b:
        panel_top("Top temas", "tema", "temas")
    a, b = st.columns(2)
    with a:
        if TODO["album"].notna().any():
            panel_top("Top álbumes", "disco", "álbumes")
    with b:
        panel_top("Top podcasts", "show", "podcasts")

    rk = an.ranking_anual(df, metrica)
    notas = []
    if rk and rk["incompletos"]:
        notas.append("años incompletos en tus datos: " + ", ".join(map(str, rk["incompletos"])))
    if rk and rk["omitidos"]:
        notas.append(f"se omite {', '.join(map(str, rk['omitidos']))} (menos de {an.SLOPE_MIN_DIAS} días con datos en tu archivo)")
    if c := panel("Ranking año a año", f"Tu top {an.SLOPE_N} de artistas, año a año", " · ".join(notas)):
        if rk is None:
            c.info("Hace falta historial de al menos 2 años. El Extended streaming history trae todo desde que creaste la cuenta.")
        else:
            artistas = list(rk["puesto"].index)
            constante = artistas.index(rk["puesto"].notna().sum(axis=1).idxmax())   # arranca con el que está en más años
            seguido = c.selectbox("Seguir a un artista", artistas, index=constante, width=320)
            t = rk["puesto"].astype("Int64").rename(columns=str).rename_axis("Artista").reset_index()
            mostrar(c, gr.ranking_anual(rk["puesto"], rk["valor"], seguido, an.SLOPE_N, fmt), t, "anual",
                    donde=c.container(key="deslizable"))   # en celular se desliza de costado

    if c := panel("Más repetidos en un día", "Temas que más repetiste en un mismo día", "cuenta reproducciones según el filtro de duración mínima"):
        tabla(c, an.repetidos_en_un_dia(df, max(n, 10)), {"tema": "Tema", "dia": "Fecha", "veces": "Reproducciones"},
              "Ningún tema se repitió en un mismo día con estos filtros.")
    a, b = st.columns(2)
    with a:
        if c := panel("Días seguidos con un tema", "Días seguidos con un mismo tema", "una racha se corta el primer día que no lo escuchaste"):
            tabla(c, an.dias_seguidos(df, n), {"tema": "Tema", "desde": "Desde", "hasta": "Hasta", "dias": "Días"},
                  "Ningún tema sonó dos días seguidos con estos filtros.")
    with b:
        if c := panel("Temas en loop", "Temas en loop", "veces seguidas sin otro tema en el medio (ni más de 30 min de pausa)"):
            seguido_de = an.en_rango(TODO[TODO["ms"] >= min_seg * 1000], desde, hasta)
            tabla(c, an.loops(df, seguido_de, n), {"tema": "Tema", "dia": "Fecha", "veces": "Veces seguidas"},
                  "No hay temas escuchados dos veces seguidas con estos filtros.")


def tab_horarios():
    if c := panel("Día × hora", f"Cuándo escuchás · día × hora · {nombre_min}"):
        z = an.dia_por_hora(df, metrica)
        mostrar(c, gr.mapa_calor(z, fmt), z.set_axis(gr.HORAS, axis=1).set_axis(gr.DIAS).rename_axis("Día").round(1).reset_index(), "calor")
    a, b = st.columns(2)
    with a:
        if c := panel("Por hora del día", f"Por hora del día · {nombre_min}"):
            s = an.por_hora(df, metrica)
            mostrar(c, gr.barras(gr.HORAS, s.values, nombre_m, fmt), pd.DataFrame({"Hora": gr.HORAS, nombre_m: s.values}), "hora")
    with b:
        if c := panel("Por día de la semana", f"Por día de la semana · {nombre_min}"):
            s = an.por_dia_semana(df, metrica)
            mostrar(c, gr.barras(gr.DIAS, s.values, nombre_m, fmt), pd.DataFrame({"Día": gr.DIAS, nombre_m: s.values}), "dow")
    if c := panel("Evolución en el tiempo", f"Evolución en el tiempo · {nombre_min}"):
        s = an.en_el_tiempo(df, metrica, gran)
        et = s.index.strftime(fmt_fecha)
        mostrar(c, gr.barras(s.index, s.values, nombre_m, fmt, et, linea=gran in ("dia", "semana")),
                pd.DataFrame({"Período": et, nombre_m: s.values}), "tiempo")


def tab_evolucion():
    if c := panel("Obsesiones", "Obsesiones: los que tuvieron un pico y se apagaron",
                  f"más de la mitad de todo lo que lo escuchaste pasó en ≤ {an.OBS_SEMANAS} semanas (mín. {an.OBS_MIN} reproducciones en ese pico)"):
        por = c.segmented_control("Ver obsesiones por", ["Artistas", "Temas"], default="Artistas", required=True, label_visibility="collapsed")
        t = an.obsesiones(df, "artist" if por == "Artistas" else "tema", hasta, n)
        t["en_curso"] = t["en_curso"].map({True: "todavía en curso", False: ""})
        tabla(c, t, {"nombre": por[:-1], "desde": "Desde", "hasta": "Hasta", "pico": "Reproducciones en el pico",
                     "parte": "% de todas sus escuchas", "en_curso": "Estado"},
              "No encontré obsesiones con estos filtros.",
              **{"% de todas sus escuchas": st.column_config.NumberColumn(format="%.0f%%")})
    a, b = st.columns(2)
    with a:
        panel_mensual("Fidelidad a tu top", f"Fidelidad: cuánto se llevan tus {n} artistas más escuchados de cada mes",
                      f"% de tus {nombre_min} del mes · alto = pocos artistas; bajo = más variado",
                      an.fidelidad(df, metrica, n, desde, hasta), "% del mes", entero_pct, 100)
    with b:
        s, nota = an.descubrimiento(df, base, metrica, desde, hasta, INICIO)
        panel_mensual("Descubrimiento", "Descubrimiento: % de cada mes en temas que nunca habías escuchado",
                      "el resto del mes fue música que ya conocías" + nota, s, "% en temas nuevos", entero_pct, 100)
    s, nota = an.artistas_nuevos(base, desde, hasta, INICIO)
    panel_mensual("Artistas nuevos", "Artistas nuevos por mes",
                  f"primera vez que aparecen en tu historial (desde {INICIO:%d/%m/%Y})" + nota, s, "Artistas nuevos", gr.entero)
    a, b = st.columns(2)
    with a:
        if c := panel("Vida útil", "Vida útil de tus artistas",
                      f"meses entre la primera y la última vez que lo escuchaste (mín. {an.VIDA_MIN} reproducciones)"):
            tabla(c, an.vida_util(df, n), {"artista": "Artista", "primera": "Primera", "ultima": "Última", "meses": "Meses"},
                  f"Ningún artista llega a {an.VIDA_MIN} reproducciones con estos filtros.",
                  Meses=st.column_config.NumberColumn(format="%.1f"))
    with b:
        if c := panel("Abandonados", "Artistas que abandonaste",
                      f"al menos {an.VIDA_MIN} escuchas y ninguna en los últimos {an.ABANDONO_DIAS} días del rango"):
            tabla(c, an.abandonados(df, n), {"artista": "Artista", "plays": "Reproducciones", "ultima": "Última vez", "hace": "Hace (días)"},
                  "No abandonaste a nadie: ningún artista con suficientes escuchas dejó de sonar.")


def tab_otros():
    if TODO["has_skip"].any() and (c := panel("Artistas que más salteás", "Artistas que más salteás",
                                              f"mínimo {an.SKIP_MIN} reproducciones · salteado = pasaste con el botón siguiente")):
        s = an.mas_salteados(df_saltos, n)
        if s.empty:
            c.info(f"Ningún artista llega a {an.SKIP_MIN} reproducciones con estos filtros.")
        else:
            mostrar(c, gr.ranking(s, "% salteados", gr.pct), s.rename("% salteados").rename_axis("Artista").reset_index(), "salteados")
    if c := panel("Panel personalizado", "Panel personalizado"):
        vistas = {"Temas únicos por artista": ("temas_artista", "Temas únicos", "Artista"),
                  "Temas únicos por año": ("temas_anio", "Temas únicos", "Año"),
                  "Artistas únicos por año": ("artistas_anio", "Artistas únicos", "Año")}
        vista, que, eje = vistas[c.selectbox("Ver", list(vistas), width=320)]
        s = an.unicos(df, vista, n)
        if s.empty:
            c.info("Sin datos con estos filtros.")
        else:
            fig = (gr.ranking(s, que, gr.entero) if vista == "temas_artista"
                   else gr.barras([str(a) for a in s.index], s.values, que, gr.entero))
            mostrar(c, fig, s.rename(que).rename_axis(eje).reset_index(), "personalizado")


def tab_playlists():
    if h.playlists.empty:
        st.info("Esta pestaña usa tus playlists, que vienen en el otro zip de Spotify: **«Datos de la cuenta»** (Account data, "
                "archivo `Playlist1.json`). Pedilo en spotify.com → Cuenta → Privacidad y subilo junto con el historial extendido.")
        return
    c = panel("Playlists mes a mes", f"Tus playlists mes a mes · {nombre_min}",
              "estimado: suma cuando escuchás un tema que está en la playlist (después de agregarlo), sin importar desde dónde le diste play")
    if not c:
        return
    orden = an.orden_playlists(TODO, h.playlists)
    elegidas = c.multiselect("Playlists (hasta 8, ordenadas por horas en los últimos 12 meses)", list(orden.index), key="playlists",
                             default=list(orden[orden > 0].index[:5]), max_selections=len(gr.CATEGORIAS), persist_state="session",
                             help=f"Se ocultan {h.playlists_album} que son álbumes guardados." if h.playlists_album else None)
    # el color sigue a la playlist: sacar una no repinta las demás
    antes = st.session_state.get("colores_pl", {})
    colores = {p: antes[p] for p in elegidas if p in antes}
    for p in elegidas:
        if p not in colores:
            colores[p] = min(set(range(len(gr.CATEGORIAS))) - set(colores.values()))
    st.session_state["colores_pl"] = colores
    if not elegidas:
        c.info("Elegí al menos una playlist.")
        return
    t = an.playlists_por_mes(df, h.playlists, elegidas, metrica, desde, hasta)
    mostrar(c, gr.lineas(t, colores, nombre_m, fmt), t.round(1).set_axis(t.index.strftime("%m/%Y")).rename_axis("Mes").reset_index(), "playlists")


# Solo se calcula la pestaña elegida, así los filtros responden rápido
pestana = st.segmented_control("Sección", list(PANELES), default="Tops", required=True, label_visibility="collapsed", key="pestana")
{"Tops": tab_tops, "Horarios": tab_horarios, "Evolución": tab_evolucion, "Otros": tab_otros, "Playlists": tab_playlists}[pestana]()

st.caption(f"Fechas y horas en la zona horaria de tu dispositivo ({zona_horaria()}). En esta versión los datos se procesan en la "
           "memoria del servidor donde corre la app y no se guardan en disco. Si querés que nada salga de tu dispositivo, usá la versión HTML.")
st.caption("Proyecto personal con fines educativos, sin fines comerciales. No está afiliado a Spotify ni respaldado por Spotify; "
           "“Spotify” es una marca de Spotify AB.")
