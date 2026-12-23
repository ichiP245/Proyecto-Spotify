# My Own Wrapped: contexto para continuar en Claude Code

## Objetivo
App donde cada persona sube el `.zip` de datos que le da Spotify y obtiene gráficos y análisis de su historial de escucha que no aparecen en el Wrapped, con filtros y métricas a elección. Es un proyecto personal, con fines educativos y sin fines comerciales.

## Consigna
- La persona sube su .zip de Spotify y la app arma gráficos y análisis customizables.
- Dos versiones: HTML (principal) y Streamlit.
- Customización: **filtros + elegir métricas** (no un constructor de gráficos libre).

## Decisiones tomadas
- **HTML client-side como versión principal:** el zip se procesa en el navegador, sin subir nada a un servidor. Importa porque el archivo trae IP y otros datos personales. Se publica en GitHub Pages.
- **Streamlit como versión paralela:** más cómodo para iterar en Python, pero los datos viajan al servidor donde corra. Se puede usar en local (`python -m streamlit run streamlit_app/app.py`, desde la raíz) o en Streamlit Community Cloud, que necesita el repo en GitHub.
- **Librerías dentro del HTML:** cargarlas desde CDN falló al usarlo. JSZip y `plotly.js-cartesian-dist-min@2.35.2` están inlineados, así que `index.html` es un solo archivo de ~1,5 MB que funciona sin internet. Ese bundle de Plotly solo trae bar, scatter y heatmap. Para otros tipos (pie, treemap, sankey) hay que cambiar de bundle.
- **Privacidad:** nunca se usan ni se muestran `ip_addr` / `ip_addr_decrypted` ni `username`. La página no hace ninguna conexión de red.
- **Archivos subidos:** solo se leen `.zip` y `.json`, como datos (nada se ejecuta). Lo demás se ignora con aviso; también un zip inválido o un JSON de más de 200 MB.
- **Duración mínima:** por defecto una reproducción cuenta si dura ≥ 30 s (como Wrapped). Es configurable (0, 5, 30, 60, 120 s).
- **Saltos:** salteado = `reason_end === 'fwdbtn'` (botón siguiente). El campo `skipped` no se usa: en historiales viejos viene siempre en false y recién es confiable desde 2022. Los paneles y KPIs de saltos ignoran el filtro de duración mínima.
- **Archivos de video:** del Extended también se leen los `Streaming_History_Video_*.json`. Ahí están los podcasts que se reproducen como video y los videoclips; cada registro trae episodio o tema, así que se clasifica igual que el audio (en el zip real: 367 episodios y 525 temas, ninguno ambiguo ni repetido con el audio). Con eso, los minutos de 2026 dan igual en el Extended y en el Account data. Si hay Extended pero no vienen sus archivos de video, se muestra un aviso.
- **Formatos:** Extended streaming history (`Streaming_History_Audio_*.json`, campo `ts`) y Account data (`StreamingHistory_music_*` / `StreamingHistory_podcast_*`, campo `endTime`; `Playlist*.json`). Si hay Extended, se ignora el historial del Account data. Se descartan los registros sin track ni episodio (se informa cuántos). Se deduplica por `t|uri|ms`.
- **Zona horaria:** siempre la del dispositivo.
- **Estética:** inspirada en Spotify, solo modo oscuro. Fondo `#121212` con degradé verde arriba, tarjetas `#181818` sin borde, acento `#1ed760` con texto negro, botones y pestañas tipo píldora, tipografía Helvetica/Arial (peso 700 como máximo: con 800 Windows usa Arial Black). Series en `#1db954`, rampa verde para el heatmap y 8 colores categóricos para playlists validados con el skill dataviz sobre `#181818`. No se usa el logo de Spotify. Gráficos estáticos (solo hover y botón de descarga), sin vista de tabla.
- **Nombre:** My Own Wrapped (decidido en dic. 2026, sabiendo que la guía de Spotify desaconseja usar sus marcas en el nombre de apps de terceros).
- **Umbrales:** son constantes con nombre y los avisos se arman según los datos cargados, sin años ni fechas hardcodeados:
  - `SLOPE_MIN_DIAS=30`: años con menos días se omiten del ranking año a año.
  - `WARM_MESES=2`: los primeros meses del historial se omiten en Descubrimiento y Artistas nuevos.
  - `VIDA_MIN=15`, `ABANDONO_DIAS=90`, `LOOP_GAP` 30 min, obsesiones con `OBS_WEEKS=4`, `OBS_SHARE=.5` y `OBS_MIN=10`.

## Estado actual (HTML y Streamlit iguales)
- **Fechas:** además de la barra con dos manijas, hay dos campos de fecha exacta (Desde / Hasta) sincronizados con la barra y con «Período». Una fecha fuera del historial se ajusta al borde; si «desde» queda después de «hasta», se corre la otra.
- **Por defecto:** «Solo música». No hay selector para ocultar paneles ni botones/desplegables de «Ver como tabla».
- **Pestañas:** Tops (artistas, temas, álbumes y artistas con más canciones distintas en 2×2; podcasts abajo si hay; ranking año a año), Horarios, Descubrimientos (temas repetidos en un día, días seguidos, loops, obsesiones, fidelidad, descubrimiento, artistas nuevos, vida útil, abandonados) y Playlists. Las tablas de Descubrimientos son fijas y muestran el Top N.
- **KPIs:** minutos, horas, reproducciones, artistas únicos, temas únicos, días con actividad, % de días con actividad, promedio por día activo, racha más larga, día más intenso, % salteados y % en aleatorio.
- **Filtros:** período, fechas, contenido, duración mínima, métrica, granularidad, top N, plataformas (se oculta si hay una sola) y búsqueda.
- **Horarios:** mapa de calor día × hora, por hora, por día de la semana y evolución en el tiempo.
- **Playlists:** horas o reproducciones por playlist y mes. Es un estimado: cruza tema + artista con `Playlist1.json` desde la fecha en que se agregó. Se excluyen las playlists que son un solo álbum. Sin Account data, la pestaña muestra un aviso.
- **Imagen resumen:** respeta los filtros. Título: «My Own Wrapped» en el Streamlit, todavía «Mi Spotify» en el HTML.
- **Solo Account data:** no trae álbumes, plataformas ni saltos, así que no aparecen el top de álbumes, el filtro de plataformas ni el % salteados (se avisa).
- **Datos de ejemplo:** botón para probar sin subir nada. En el Streamlit hay además «Limpiar datos de ejemplo», que vuelve a la pantalla de subida; en el HTML todavía no (se sale recargando).
- Se sacaron la pestaña Otros, «Artistas que más salteás» y el panel personalizado. También, a pedido, plataformas, países, % salteados por mes y cómo terminan las reproducciones. Países se sacó porque `conn_country` es el país de la conexión según la IP, no dónde estaba la persona: escalas, eSIM, VPN y reproducciones offline dan países inesperados.
- **Pie de página:** proyecto personal educativo, sin fines comerciales, no afiliado a Spotify.

### Qué archivo del zip se usa para qué
- Extended: `Streaming_History_Audio_*.json` y `Streaming_History_Video_*.json` son todo el historial.
- Account data: `StreamingHistory_music_*.json` y `StreamingHistory_podcast_*.json` (último año, solo si no hay Extended) y `Playlist*.json` (pestaña Playlists). El resto del zip no se lee.


## Estado actual del Streamlit
- Mismos filtros, pestañas, paneles y umbrales que el HTML. Comparado panel por panel contra el HTML con los mismos zips (Extended + Account data, y Account data solo) y 4 combinaciones de filtros: todos los números coinciden.
- **Si se cambia un cálculo, hay que cambiarlo en las dos versiones** (`docs/src/index.src.html` y `streamlit_app/analisis.py`).
- **Diferencias con el HTML:** los filtros van en la barra lateral; en el ranking año a año el artista se elige en un desplegable (no con el mouse); la imagen resumen es un gráfico de Plotly que se baja con el botón de cámara.
- **Privacidad:** los datos viven en `st.session_state`, uno por persona. No usar `st.cache_data` con los datos: ese caché se comparte entre sesiones. La IP y el usuario se descartan al leer el archivo.
- Solo se calcula la pestaña elegida. Probado con Streamlit 1.68, pandas 2.3 y plotly 7.2.

## Comparar las dos versiones
`python tests/comparar_versiones.py` arma un zip sintético (sin datos personales), lo carga en `docs/index.html` (con Playwright, en un Chrome sin ventana) y en `streamlit_app/analisis.py`, y compara KPIs y paneles con varias combinaciones de filtros. Sale con error si algo no coincide. También acepta zips reales: `python tests/comparar_versiones.py ruta1.zip ruta2.zip` (no imprime datos de escucha, solo qué chequeo falló). Necesita `pip install playwright` y, si no hay Chrome instalado, `python -m playwright install chromium`.

## Archivos
- `docs/`: **versión HTML.** Se llama así porque GitHub Pages solo puede publicar la raíz del repo o una carpeta `docs/`.
  - `docs/src/index.src.html`: el archivo a editar. `docs/src/vendor/`: `jszip.min.js` y `plotly-cartesian.min.js`.
  - `docs/build.py`: genera `docs/index.html` inlineando las librerías. Correr `python docs/build.py` después de cada cambio.
  - `docs/index.html`: la app completa en un solo archivo. No se edita a mano.
- `streamlit_app/`: **versión Streamlit.**
  - `app.py`: la interfaz. `datos.py`: lee el zip. `analisis.py`: los cálculos (solo pandas, sirve también en un notebook). `graficos.py`: las figuras de Plotly.
  - `requirements.txt`: Streamlit Community Cloud lo busca en la carpeta de `app.py`.
- `.streamlit/config.toml`: tema de Streamlit. Tiene que estar en la raíz.
- `tests/comparar_versiones.py`: compara HTML y Streamlit (ver arriba).
- `.gitignore`: excluye `*.zip` y los JSON de datos de Spotify. Los datos personales nunca se suben al repo.

## Qué falta
1. Activar GitHub Pages (Settings → Pages → rama main, carpeta `/docs`).
2. Publicar el Streamlit, si se quiere (Community Cloud, archivo principal `streamlit_app/app.py`).
3. Cuando llegue un Account data nuevo: probar los dos zips juntos.
4. Ideas no hechas: cómo arrancás los temas (`reason_start`), escucha offline y sesión privada (`incognito_mode`).

## Forma de trabajo
- Idioma: español rioplatense, tono cercano.
- Al entregar código, listar solo los archivos modificados o nuevos.
- Evaluar alternativas antes de decidir, y después avanzar con lo elegido.
