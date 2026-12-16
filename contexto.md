# Spotify Explorer: contexto para continuar en Claude Code

## Objetivo
App donde la gente sube su `.zip` de datos de Spotify y obtiene gráficos y análisis de su historial de escucha, con posibilidad de customizar qué ver. Es un proyecto **recreativo**: lo van a usar Isidro y sus amigos para obtener análisis que no aparecen en el Wrapped de Spotify. No es un producto público.

## Consigna (lo que pidió el usuario)
- App donde la gente suba su .zip de Spotify y le arme gráficos y análisis que el usuario también pueda customizar.
- Puede ser un HTML; evaluar también Streamlit.
- Pidió **las dos versiones** (HTML y Streamlit).
- Customización elegida: **filtros + elegir métricas** (no un constructor de gráficos libre).
- Próximo paso: va a dar detalles de funcionalidades personalizadas que quiere agregar (todavía no las dio).

## Decisiones tomadas
- **HTML client-side como versión principal:** procesa el zip en el navegador, sin subir nada a un servidor. Importa porque el archivo trae IP y username. Se hostea gratis (GitHub Pages) y se comparte fácil.
- **Streamlit como versión paralela:** más cómodo para iterar en Python, pero los datos viajan al servidor donde corra. Se puede usar local sin cuenta (`streamlit run app.py`). Para hostearla gratis hace falta cuenta de GitHub (Streamlit Community Cloud) o Hugging Face Spaces.
- **Librerías incluidas dentro del HTML:** la primera versión las cargaba desde CDN y al usuario le falló ("plotly no está instalado" / no mostraba gráficos). Ahora JSZip y `plotly.js-cartesian-dist-min@2.35.2` están inlineados: `index.html` es un solo archivo de unos 1,4 MB y funciona sin internet. Ese bundle de Plotly solo trae bar, scatter y heatmap. Si se agregan otros tipos (pie, treemap, sankey, etc.) hay que cambiar de bundle.
- **Privacidad:** nunca se usan ni se muestran `ip_addr_decrypted` ni `username`.
- **Duración mínima:** por defecto una reproducción cuenta si dura ≥ 30 s (como Wrapped). Es configurable (0, 5, 30, 60, 120 s).
- **Saltos:** `skip = skipped === true || reason_end === 'fwdbtn'`. Los paneles y KPIs de saltos **ignoran** el filtro de duración mínima; si no, daba 0 % porque los saltos duran menos que 30 s.
- **Formatos soportados:** Extended streaming history (`Streaming_History_Audio_*.json`, campo `ts`) y Account data legacy (`StreamingHistory*.json`, campos `endTime`, `artistName`, `trackName`, `msPlayed`). Si hay extended, se ignora el legacy. Se descartan los de video y los registros sin track ni episodio (se informa cuántos). Se deduplica por `t|uri|ms`.
- **Plataformas:** se normalizan los strings (Android, iOS, Web player, Windows, macOS, Chromecast, etc.). La función existe duplicada en JS y Python.
- **Estética:** paleta del skill dataviz (azul `#257de0` para series, rampa azul para el heatmap), modo claro/oscuro automático en el HTML, marcas finas, una sola serie por gráfico, y vista de tabla en cada panel.
- **Zona horaria:** en el HTML, la del dispositivo o UTC. En Streamlit, selector con default `America/Argentina/Buenos_Aires`.

## Estado actual
Ambas versiones funcionan y fueron probadas con un zip **sintético** de 40.000 filas (2.050 sin metadata).
- **HTML:** probado en Chrome headless con la red bloqueada. Carga el zip, aplica filtros, el panel personalizado y la búsqueda funcionan, y la consola no tiene errores. Los números coinciden con Streamlit.
- **Streamlit:** probado levantando el servidor real y subiendo el zip con Playwright; 12 gráficos renderizan sin excepciones. El usuario **todavía no la probó**.
- **No probado:** con un zip real de Spotify, en celular, ni con historiales muy grandes (500k+ filas).
- Los paneles por defecto (15 en total) son: evolución en el tiempo, top artistas/temas/álbumes/podcasts, heatmap día × hora, hora del día, día de la semana, plataformas, % saltos por mes, artistas que más salteás (mín. 15 reproducciones), artistas nuevos por mes y panel personalizado. "Países" y "Cómo terminan las reproducciones" vienen desactivados por defecto.

### Ronda 2 (04/12/2026), probada con el Account data real de Isidro (nov 2024 a nov 2025)
- Rango de fechas: barra con dos manijas en lugar de Desde/Hasta. Se quitó el selector de zona horaria (siempre la del dispositivo).
- Gráficos estáticos: sin zoom ni pan; la barra de Plotly solo tiene el botón de descarga.
- Account data: ahora se leen también los podcasts (`StreamingHistory_podcast_*`). Ese formato no trae álbum, plataforma, país ni saltos: esos paneles se ocultan y aparece un aviso. Plataformas se oculta si hay una sola.
- "Artistas nuevos" lo calcula la app (primera aparición en el historial cargado). Con el Account data los primeros meses salen inflados y el panel lo avisa.
- Paneles nuevos: playlists mes a mes (estimado: el historial no dice desde qué playlist sonó un tema; se cruza tema + artista con `Playlist1.json`, desde la fecha en que se agregó; top 5 de los últimos 12 meses por defecto, máximo 8), ranking top 25 de artistas año a año (slope, se resalta al pasar el mouse) y tabla de temas más repetidos en un mismo día.
- Streamlit **no** está actualizada con estos cambios: se porta cuando el HTML esté cerrado.

### Ronda 3 (04/12/2026)
- Pestañas: Tops, Horarios, Evolución y Otros. Los filtros y KPIs quedan arriba y afectan a todas. Solo se dibuja la pestaña activa.
- Número de ranking a la izquierda en todos los tops (barras y slope).
- Playlists: se excluyen las que tienen todos los temas de un mismo álbum (discos guardados como playlist, ej. "Listen Again"). El archivo no trae dueño.
- Botón "Descargar resumen como imagen" (PNG de 1080×1350, dibujado en canvas): minutos, días activos, artistas, canciones, top 5 artistas y top 5 canciones. Respeta los filtros.
- Paneles nuevos: días seguidos con un mismo tema, temas en loop (sin otro tema en el medio y con menos de 30 min de pausa), obsesiones (más del 50 % de las escuchas en ≤ 4 semanas, por artista o tema), fidelidad (% del mes que se llevan los top N del mes), descubrimiento (% del mes en temas nunca escuchados antes), vida útil de artistas y artistas abandonados (≥ 15 reproducciones y 90 días sin sonar).
- Pendiente para cuando llegue el Extended: paneles de saltos.

### Ronda 4 (16/12/2026): Extended streaming history real (`my_spotify_data.zip`, dic 2017 a dic 2026)
- 84.100 registros de audio, unos 84k cargados (iOS, Windows y Web player; 745 de podcasts; países AR, UY, ES, IT, US y otros). Las carpetas `Video_*` se ignoran: el filtro de nombres descarta todo lo que diga "video". Carga en unos 6 s.
- **Salteado = `reason_end === 'fwdbtn'`** (botón siguiente). El campo `skipped` es 0% entre 2017 y 2021 y recién es confiable desde 2022, así que no se usa. Los subtítulos de los paneles de saltos lo aclaran.
- Pestaña nueva **Playlists**, separada del resto porque las playlists vienen solo en el Account data (`Playlist1.json`). Si no se subió, la pestaña muestra un aviso explicando qué zip pedir, en vez de un gráfico vacío. El panel "Elegir paneles" ya no muestra grupos vacíos.
- Los motivos de fin (`REASONS`) están traducidos al castellano en el panel "Cómo terminan las reproducciones".
- Slope: se omiten los años con menos de 30 días de datos (por ejemplo 2017, que arranca el 19/12), y el subtítulo lo avisa.
- El KPI "Día más intenso" muestra la fecha como dd/mm/aaaa.
- Probado con Playwright con los dos zips por separado (Extended sin playlists y Account data con playlists). Ninguna pestaña quedó vacía y la consola no dio errores.
- Pendiente del usuario: pedir el Account data nuevo, que trae las playlists actualizadas, y subir los dos zips juntos.

### Ronda 5 (16/12/2026)
- KPIs: "Minutos escuchados" agregado. "Días con actividad" muestra el % sobre los días del período elegido.
- Descubrimiento y Artistas nuevos omiten los primeros `WARM_MESES`=2 meses del historial cargado, porque en el arranque todo cuenta como nuevo. Se calcula a partir del zip (`warmMonths()`), y la aclaración aparece solo si el rango los incluye.
- Los picos de artistas nuevos de dic/2020 y dic/2022 son reales, no un bug. En dic/2020 fueron unos 70 artistas en dos días, elegidos a mano y casi nunca vueltos a escuchar. En dic/2022 fue un día con autoplay de música clásica y la canción del Mundial.
- Paneles eliminados: Plataformas, Países, % salteados por mes, Cómo terminan las reproducciones. El filtro de plataformas sigue estando.
- Panel personalizado: un solo selector "Ver" con Temas únicos por artista, Temas únicos por año y Artistas únicos por año. Sigue el botón "Bajar CSV".
- Los umbrales son constantes con nombre y los avisos se arman según los datos cargados (`SLOPE_MIN_DIAS`, `WARM_MESES`). No hay años ni fechas hardcodeados.

### Ronda 6 (16/12/2026)
- KPIs separados en tres cuadros: "Días con actividad", "% de días con actividad" (sobre los días del período) y "Promedio por día activo".
- "Evolución en el tiempo" pasó a la pestaña Horarios.
- Países: `conn_country` es el país de la conexión (según la IP), no dónde estaba el usuario. Por eso aparecen países inesperados: escalas, eSIM o roaming que salen por la IP de otro país, VPN y reproducciones offline que se registran al reconectarse. El panel quedó eliminado.

### Qué archivo del zip se usa para qué
- Extended: `Streaming_History_Audio_*.json` es todo el historial (sin video). Si está, se ignora el historial del Account data.
- Account data: `StreamingHistory_music_*.json` y `StreamingHistory_podcast_*.json` (último año, se usan solo si no hay Extended) y `Playlist*.json` (panel de playlists). El resto del zip no se lee.

## Archivos y para qué sirve cada uno
- `src/index.src.html`: **el archivo a editar.** Código propio; las librerías se cargan desde `src/vendor/`.
- `build.py`: genera `index.html` inlineando `src/vendor/*.js`. Correr `python build.py` después de cada cambio.
- `index.html`: la app web completa, en un solo archivo (HTML + CSS + JS propio, más JSZip y Plotly inlineados). Generado por `build.py`, no editar a mano. Lógica principal: parseo (`parseExtended`, `parseLegacy`, `readFiles`), filtros (`baseFilter`, `inRange`), agregación (`agg`, `METRICS`), paneles (`buildSpec`, `customSpec`, `PANELS`), render (`drawCard`, `render`) y eventos al final. El panel personalizado se define en un `<template id="customtpl">`.
- `app.py`: versión Streamlit con los mismos paneles y filtros (en la sidebar). Usa pandas y plotly. `load()` está cacheada con `st.cache_data`.
- `requirements.txt`: `streamlit>=1.40`, `pandas>=2.1`, `plotly>=5.20`.
- `contexto.md`: este archivo.

### Fuera del repo (solo existían en el entorno de pruebas, no se entregaron)
- Una plantilla de `index.html` con las librerías por CDN, y `make_zip.py`, que genera el zip sintético.
- Un script de Playwright que carga el zip, toca filtros y saca capturas.
- Recomendado al continuar: separar el código propio de las librerías (por ejemplo `src/index.src.html` con `<script src>` más un script `build.py` que inlinea JSZip y Plotly). Así se evita editar un archivo con dos líneas gigantes minificadas.

## Qué falta
1. El usuario dice "estamos" y se arma el repo en GitHub. El `.gitignore` excluye `*.zip`, los JSON de datos (`Streaming_History*`, `StreamingHistory*`, `Playlist*.json`, etc.) y carpetas de datos extraídos. Se publica `index.html` en GitHub Pages.
2. Pasar todo a Streamlit (`app.py` está desactualizado respecto del HTML; hay plotly 7.2 instalado, hay que revisar compatibilidad). Streamlit Community Cloud necesita el repo en GitHub.
3. Cuando llegue el Account data nuevo: probar los dos zips juntos y que la pestaña Playlists tome las playlists actuales.
4. Ideas no hechas: cómo arrancás los temas (`reason_start`), escucha offline y sesión privada (`incognito_mode`).

## Preferencias del usuario
- Idioma: español rioplatense, tono cercano.
- **Al entregar código, pasarle solo los archivos modificados o nuevos, no todos cada vez.**
- Tiene skills de Python; estudia en el ITBA. Publica gráficos y análisis de datos en X.
- Prefiere que se evalúen alternativas antes de decidir (pidió "evaluar Streamlit"), pero después quiere avanzar con lo elegido.
