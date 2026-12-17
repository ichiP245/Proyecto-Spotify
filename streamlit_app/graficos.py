"""Figuras de Plotly con la estética de la app (los mismos colores que la versión HTML)."""
from html import escape

import pandas as pd
import plotly.graph_objects as go

FONDO, GRILLA, TEXTO, TEXTO2 = "#181818", "#2a2a2a", "#ffffff", "#b3b3b3"
VERDE, VERDE_VIVO = "#1db954", "#1ed760"
RAMPA = [[0, "#202422"], [.33, "#14532d"], [.66, "#1db954"], [1, "#a7f3c3"]]
# validada (daltonismo, contraste y luminosidad) sobre #181818
CATEGORIAS = ["#1db954", "#e24d8b", "#338ced", "#e76624", "#9887ef", "#d28e05", "#00a0b0", "#eb6263"]
FUENTE = '"Helvetica Neue", Helvetica, Arial, sans-serif'
DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
HORAS = [f"{h:02d}h" for h in range(24)]


# ---------- formatos ----------
def entero(v) -> str:
    return f"{v:,.0f}".replace(",", ".")


def horas(v) -> str:
    return f"{entero(v)} h" if v >= 100 else f"{v:.1f} h".replace(".", ",")


def pct(v) -> str:
    return f"{v:.1f}%".replace(".", ",")


def recortar(s, n=34) -> str:
    s = str(s)
    return s if len(s) <= n else s[:n - 1] + "…"


def config(nombre):
    """Gráficos estáticos: sin zoom ni arrastre. Quedan el hover y el botón para bajar la imagen."""
    return {"displaylogo": False, "scrollZoom": False, "doubleClick": False, "showAxisDragHandles": False,
            "modeBarButtons": [["toImage"]], "toImageButtonOptions": {"filename": nombre, "scale": 2}}


def _estilo(fig, alto, **layout):
    fig.update_layout(**{
        "height": alto, "margin": dict(l=48, r=16, t=28, b=36), "showlegend": False, "barcornerradius": 4,
        "paper_bgcolor": FONDO, "plot_bgcolor": FONDO, "font": dict(color=TEXTO2, size=12, family=FUENTE),
        "hoverlabel": dict(bgcolor="#333333", bordercolor="#333333", font=dict(color=TEXTO, size=13, family=FUENTE)),
        "modebar": dict(bgcolor="rgba(0,0,0,0)", color=TEXTO2, activecolor=TEXTO),
        "hovermode": "closest", "dragmode": False} | layout)
    fig.update_xaxes(gridcolor=GRILLA, linecolor=GRILLA, zeroline=False, fixedrange=True)
    fig.update_yaxes(gridcolor=GRILLA, linecolor=GRILLA, zeroline=False, fixedrange=True)
    return fig


# ---------- gráficos ----------
def ranking(s: pd.Series, titulo_x, fmt):
    """Barras horizontales numeradas."""
    nombres = [f"{i}. {n}" for i, n in enumerate(s.index, 1)]
    fig = go.Figure(go.Bar(
        x=s.values, y=list(range(len(s))), orientation="h", marker_color=VERDE, cliponaxis=False,
        text=[fmt(v) for v in s.values] if len(s) <= 15 else None, textposition="outside",
        hovertext=[f"{escape(n)}<br><b>{fmt(v)}</b>" for n, v in zip(nombres, s.values)], hoverinfo="text"))
    _estilo(fig, max(180, 60 + 27 * len(s)), margin=dict(l=8, r=64, t=28, b=30), bargap=.35)
    fig.update_xaxes(title=dict(text=titulo_x, font_size=11))
    fig.update_yaxes(tickvals=list(range(len(s))), ticktext=[escape(recortar(n)) for n in nombres],
                     autorange="reversed", automargin=True, showgrid=False)
    return fig


def barras(x, y, titulo_y, fmt, etiquetas=None, tope=None, linea=False):
    """Barras verticales (o línea). Si x son fechas, el eje es temporal."""
    hover = [f"{e}<br><b>{fmt(v)}</b>" for e, v in zip(x if etiquetas is None else etiquetas, y)]
    comun = dict(x=x, y=y, hovertext=hover, hoverinfo="text")
    fig = go.Figure(go.Scatter(**comun, mode="lines", line=dict(color=VERDE, width=2)) if linea
                    else go.Bar(**comun, marker_color=VERDE))
    _estilo(fig, 300, bargap=.3)
    fig.update_xaxes(showgrid=False, type="date" if isinstance(x, pd.DatetimeIndex) else "category")
    fig.update_yaxes(title=dict(text=titulo_y, font_size=11), rangemode="tozero")
    if tope:
        fig.update_yaxes(range=[0, tope])
    return fig


def mapa_calor(z: pd.DataFrame, fmt):
    texto = [[f"{DIAS[d]} {HORAS[h]} · {fmt(z.iat[d, h])}" for h in range(24)] for d in range(7)]
    fig = go.Figure(go.Heatmap(z=z.values, x=HORAS, y=DIAS, text=texto, hoverinfo="text", xgap=2, ygap=2,
                               colorscale=RAMPA, colorbar=dict(thickness=10, len=.9, outlinewidth=0)))
    _estilo(fig, 310, margin=dict(l=44, r=10, t=28, b=36))
    fig.update_xaxes(showgrid=False, type="category")
    fig.update_yaxes(showgrid=False, autorange="reversed")
    return fig


def lineas(t: pd.DataFrame, colores: dict, titulo_y, fmt):
    """Una línea por columna. colores: columna -> posición en CATEGORIAS (el color sigue a la playlist)."""
    fig = go.Figure()
    for col in t.columns:
        fig.add_scatter(x=t.index, y=t[col], name=escape(recortar(col, 28)), mode="lines+markers",
                        line=dict(color=CATEGORIAS[colores[col]], width=2), marker=dict(size=6), hoverinfo="text",
                        hovertext=[f"{escape(col)}<br>{m:%m/%Y}<br><b>{fmt(v)}</b>" for m, v in t[col].items()])
    _estilo(fig, 400, showlegend=True,
            legend=dict(orientation="h", x=0, y=-.1, yanchor="top", font_color=TEXTO))
    fig.update_xaxes(type="date", showgrid=False)
    fig.update_yaxes(title=dict(text=titulo_y, font_size=11), rangemode="tozero")
    return fig


def ranking_anual(puesto: pd.DataFrame, valor: pd.DataFrame, seguido, n, fmt):
    """Slope chart: todas las líneas en gris y la del artista elegido en verde."""
    anios = list(puesto.columns)
    x = list(range(len(anios)))
    fig = go.Figure()
    for artista in sorted(puesto.index, key=lambda a: a == seguido):   # el elegido se dibuja último, arriba
        es = artista == seguido
        hover = [f"<b>{escape(artista)}</b><br>{a}: #{p:.0f} · {fmt(v)}" if pd.notna(p) else ""
                 for a, p, v in zip(anios, puesto.loc[artista], valor.loc[artista])]
        fig.add_scatter(x=x, y=puesto.loc[artista].values, mode="lines+markers", connectgaps=False,
                        line=dict(color=VERDE if es else TEXTO2, width=3 if es else 1.5), marker_size=8,
                        opacity=1 if es else .3, hovertext=hover, hoverinfo="text")
    notas = []
    for lado, i, corr in (("right", 0, -10), ("left", len(anios) - 1, 10)):
        for artista, p in puesto[anios[i]].dropna().items():
            nombre, num = escape(recortar(artista, 22)), f"<b>{p:.0f}</b>"
            notas.append(dict(x=i, y=p, text=f"{nombre}  {num}" if lado == "right" else f"{num}  {nombre}",
                              showarrow=False, xanchor=lado, xshift=corr,
                              font=dict(size=11, color=VERDE_VIVO if artista == seguido else TEXTO2)))
    _estilo(fig, n * 24 + 90, margin=dict(l=170, r=170, t=44, b=16), annotations=notas)
    fig.update_xaxes(range=[-.05, len(anios) - .95], tickvals=x, ticktext=[str(a) for a in anios],
                     side="top", tickfont=dict(color=TEXTO, size=13))
    fig.update_yaxes(range=[n + .7, .3], showgrid=False, showticklabels=False)
    return fig


def tarjeta(titulo, bajada, numeros, artistas, temas, pie):
    """Resumen para compartir. Se baja con el botón de cámara a 1080×1350."""
    ancho, alto, fondo, gris = 540, 675, "#14301f", "#c4d0c8"
    fig = go.Figure(go.Scatter(x=[0], y=[0], mode="markers", marker_opacity=0, hoverinfo="skip"))
    _estilo(fig, alto, width=ancho, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor=fondo, plot_bgcolor=fondo)
    fig.update_xaxes(visible=False, range=[0, ancho])
    fig.update_yaxes(visible=False, range=[alto, 0])

    def texto(x, y, s, tam, color=TEXTO):
        fig.add_annotation(x=x, y=y, text=s, showarrow=False, xanchor="left", yanchor="middle",
                           font=dict(size=tam, color=color))

    texto(36, 50, f"<b>{titulo}</b>", 32)
    for i, s in enumerate(bajada):
        texto(36, 82 + i * 19, s, 14 - 2 * i, gris)
    for i, (etiqueta, v) in enumerate(numeros):
        x, y = 36 + (i % 2) * 237, 128 + (i // 2) * 85
        fig.add_shape(type="rect", x0=x, y0=y, x1=x + 231, y1=y + 76, fillcolor="rgba(0,0,0,.38)", line_width=0)
        texto(x + 12, y + 20, etiqueta, 13, gris)
        texto(x + 12, y + 50, f"<b>{v}</b>", 29)
    for x, nombre, filas in ((36, "Top artistas", [(a, "") for a in artistas]), (279, "Top canciones", temas)):
        texto(x, 326, f"<b>{nombre}</b>", 16, VERDE_VIVO)
        for i, (a, b) in enumerate(filas):
            y = 364 + i * 52
            texto(x, y, f"<b>{i + 1}</b>", 20, gris)
            texto(x + 26, y, f"<b>{escape(recortar(a, 21))}</b>", 15)
            if b:
                texto(x + 26, y + 19, escape(recortar(b, 30)), 12, gris)
    texto(36, 650, pie, 11, gris)
    return fig
