# My Own Wrapped

Subí el historial que te da Spotify y explorá tus escuchas con gráficos y análisis que no aparecen en el Wrapped: tus tops, a qué hora escuchás, tus obsesiones, los artistas que descubriste y los que dejaste, rachas, loops y más. Todo se puede filtrar por fechas, tipo de contenido y duración mínima.

**Probala:** [my-own-wrapped.streamlit.app](https://my-own-wrapped.streamlit.app)

No hace falta crear una cuenta. Si querés verla antes de pedir tus datos, tocá «Probar con datos de ejemplo».

## Qué muestra

- **Resumen:** minutos y horas escuchadas, reproducciones, artistas y temas únicos, días con actividad, racha más larga, día más intenso, % de temas salteados y en aleatorio. Se puede bajar como imagen.
- **Tops:** artistas, temas, álbumes, artistas con más canciones distintas, podcasts y el ranking de tus artistas año a año.
- **Horarios:** mapa de calor por día y hora, por hora, por día de la semana y evolución en el tiempo.
- **Descubrimientos:** temas que más repetiste en un día, días seguidos con un mismo tema, loops, obsesiones, fidelidad a tu top, descubrimiento, artistas nuevos por mes, vida útil de cada artista y artistas abandonados.
- **Playlists:** cuánto escuchaste cada una de tus playlists, mes a mes (es un estimado).

## Cómo pedir tus datos a Spotify

1. Entrá a spotify.com → **Cuenta** → **Seguridad y privacidad** → **Privacidad de la cuenta** → **Descarga tus datos**.
2. Marcá **Datos de tu cuenta** (*Account data*) e **Historial de reproducción extendido** (*Extended streaming history*).
3. Tocá **Solicitar datos** y confirmá desde el mail que te manda Spotify.
4. Cuando llegue el mail con la descarga, bajá los `.zip` y subilos a la app tal como vienen. No hace falta extraer los archivos. Subí directamente el .zip.

| Archivo | Qué trae | Cuánto tarda |
|---|---|---|
| Historial de reproducción extendido | Todo tu historial, con álbumes, plataformas y saltos | Hasta 30 días |
| Datos de tu cuenta | El último año y tus playlists | Unos 5 días |

Con uno solo ya alcanza. Con los dos juntos tenés el análisis completo.

## Privacidad

- Tus datos se procesan en memoria mientras tenés la página abierta. No se guardan en disco ni en ninguna base de datos, y nadie más los ve.
- Spotify incluye tu IP y tu nombre de usuario en los archivos. La app los descarta al leerlos y nunca los usa.
- Solo se leen como datos los JSON con nombre de Spotify que vienen dentro del zip. Nada de lo que se sube se ejecuta.
- En la versión Streamlit, el archivo viaja al servidor donde corre la app. Si preferís que no salga de tu compu, podés correrla en tu compu o usar la versión HTML (ver abajo).

## Dos versiones

El proyecto tiene dos versiones que calculan exactamente lo mismo:

- **Streamlit** (`streamlit_app/`): la que está publicada, en Python con pandas y Plotly.
- **HTML** (`docs/`): una sola página que procesa todo en tu navegador, sin conectarse a internet. Bajá [`docs/index.html`](docs/index.html) y abrilo con Chrome, Edge o Firefox.

### Correr el Streamlit en tu compu

Probado con Python 3.13. Desde la raíz del repo:

```bash
pip install -r streamlit_app/requirements.txt
python -m streamlit run streamlit_app/app.py
```

### Modificar el HTML

Se edita `docs/src/index.src.html`. Después se corre `python docs/build.py`, que genera `docs/index.html` con las librerías (JSZip y Plotly) incluidas adentro.

### Comprobar que las dos versiones coinciden

```bash
pip install playwright
python -m playwright install chromium   # solo si no tenés Chrome
python tests/comparar_versiones.py
```

El script arma un historial inventado, lo carga en las dos versiones con varias combinaciones de filtros y compara cada número. Si algo no coincide, termina con error.

## Estructura

```
docs/                  versión HTML (GitHub Pages publica esta carpeta)
  src/index.src.html   el archivo que se edita
  build.py             genera docs/index.html
streamlit_app/         versión Streamlit
  app.py               interfaz
  datos.py             lectura del zip
  analisis.py          cálculos (pandas)
  graficos.py          gráficos (Plotly)
tests/                 comparación entre las dos versiones
.streamlit/            tema de Streamlit
```

## Aviso

Proyecto personal con fines educativos, sin fines comerciales. No está afiliado a Spotify ni respaldado por Spotify; «Spotify» es una marca de Spotify AB.

Autor: Isidro Perasso. Para consultas o sugerencias, abrí un [issue](../../issues).
