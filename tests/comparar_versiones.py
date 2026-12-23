"""Compara las dos versiones de My Own Wrapped: el HTML (docs/index.html, en un Chrome sin ventana) contra el Streamlit
(streamlit_app/analisis.py), con los mismos archivos y varias combinaciones de filtros.

Uso, desde la raíz del repo:
    python tests/comparar_versiones.py                 # con un zip sintético (sin datos personales)
    python tests/comparar_versiones.py a.zip b.zip     # con tus zips reales (solo dice qué chequeo falló, no muestra datos)

Necesita: pip install playwright (y, si no tenés Chrome instalado, python -m playwright install chromium).
Sale con código 1 si algún número no coincide.
"""
import io
import json
import random
import sys
import tempfile
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "streamlit_app"))
sys.stdout.reconfigure(encoding="utf-8")

import pandas as pd  # noqa: E402
import analisis as an  # noqa: E402
import graficos as gr  # noqa: E402
from datos import cargar, con_hora_local  # noqa: E402

ZONA = "America/Argentina/Buenos_Aires"
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")


# ---------- datos sintéticos ----------
def sinteticos(carpeta: Path) -> dict[str, list[Path]]:
    """Arma tres zips inventados: Extended (audio + video), Extended sin video y Account data (historial + playlists)."""
    rnd = random.Random(7)
    ini, fin = date(2023, 2, 1), date(2025, 6, 30)
    dias = (fin - ini).days
    artistas = []
    for i in range(40):
        desde = ini + timedelta(days=rnd.randrange(0, dias - 60) if i >= 12 else 0)
        hasta = fin if rnd.random() < .7 else desde + timedelta(days=rnd.randrange(60, max(61, (fin - desde).days)))
        discos = [[f"Tema {i}-{d}-{t}" for t in range(rnd.randrange(3, 9))] for d in range(rnd.randrange(1, 4))]
        artistas.append({"nombre": f"Artista {i:02d}", "desde": desde, "hasta": min(hasta, fin), "discos": discos, "peso": rnd.random() ** 2})
    shows = [(f"Podcast {s}", [f"Episodio {s}-{e}" for e in range(30)]) for s in "ABC"]
    plataformas = ["Android OS 14 API 34 (Samsung, SM-A546E)", "Windows 10 (10.0.19045; x64)", "web_player windows 10;chrome", "iOS 17.2 (iPhone15,3)"]
    obsesion = (date(2024, 4, 1), date(2024, 5, 20), artistas[5])

    def tema_de(a):
        d = rnd.randrange(len(a["discos"]))
        t = rnd.choice(a["discos"][d])
        return t, f"Disco {a['nombre'][-2:]}-{d}", f"spotify:track:{a['nombre'][-2:]}{t.replace(' ', '').replace('-', '')}"

    audio, video, cuenta_m, cuenta_p = [], [], [], []
    for k in range(dias + 1):
        dia = ini + timedelta(days=k)
        if rnd.random() < .2:
            continue
        vivos = [a for a in artistas if a["desde"] <= dia <= a["hasta"]]
        reloj = datetime(dia.year, dia.month, dia.day, rnd.randrange(6, 20), rnd.randrange(60), tzinfo=timezone.utc)
        n, repetir = rnd.randrange(1, 22), 0
        for _ in range(n):
            if repetir:                         # loops y temas repetidos en un día
                repetir -= 1
            elif rnd.random() < .12:
                show, eps = rnd.choice(shows)
                previo = None
                ep, ms = rnd.choice(eps), rnd.randrange(20_000, 3_000_000)
            else:
                if obsesion[0] <= dia <= obsesion[1] and rnd.random() < .75:
                    a = obsesion[2]
                else:
                    a = rnd.choices(vivos, [x["peso"] + .02 for x in vivos])[0]
                previo = (a, *tema_de(a))
                repetir = rnd.randrange(3, 7) if rnd.random() < .03 else 0
                ms = rnd.randrange(1_000, 330_000)
            reloj += timedelta(milliseconds=ms + rnd.randrange(0, 120_000) + (rnd.random() < .05) * 3_000_000)
            fin_ = rnd.choice(["trackdone"] * 6 + ["fwdbtn", "fwdbtn", "endplay", "logout"])
            r = {"ts": reloj.strftime("%Y-%m-%dT%H:%M:%SZ"), "platform": rnd.choice(plataformas), "ms_played": ms,
                 "conn_country": "AR", "ip_addr": "0.0.0.0", "master_metadata_track_name": None, "master_metadata_album_artist_name": None,
                 "master_metadata_album_album_name": None, "spotify_track_uri": None, "episode_name": None, "episode_show_name": None,
                 "spotify_episode_uri": None, "reason_start": "clickrow", "reason_end": fin_, "shuffle": rnd.random() < .4,
                 "skipped": None, "offline": False, "incognito_mode": False}
            if previo:
                a, t, disco, uri = previo
                r.update(master_metadata_track_name=t, master_metadata_album_artist_name=a["nombre"], master_metadata_album_album_name=disco, spotify_track_uri=uri)
                cuenta = {"endTime": reloj.strftime("%Y-%m-%d %H:%M"), "artistName": a["nombre"], "trackName": t, "msPlayed": ms}
                destino = cuenta_m
            else:
                r.update(episode_name=ep, episode_show_name=show, spotify_episode_uri=f"spotify:episode:{show[-1]}{ep[-2:]}")
                cuenta = {"endTime": reloj.strftime("%Y-%m-%d %H:%M"), "podcastName": show, "episodeName": ep, "msPlayed": ms}
                destino = cuenta_p
            (video if rnd.random() < .06 else audio).append(r)
            if dia >= fin - timedelta(days=365):
                destino.append(cuenta)
        if rnd.random() < .01:                  # registro sin tema ni episodio: se descarta
            audio.append({"ts": reloj.strftime("%Y-%m-%dT%H:%M:%SZ"), "ms_played": 5000, "reason_end": "endplay"})

    def playlist(nombre, temas):
        return {"name": nombre, "lastModifiedDate": "2025-06-01", "items": [
            {"track": {"trackName": t, "artistName": a["nombre"], "albumName": disco, "trackUri": uri}, "episode": None,
             "addedDate": (fin - timedelta(days=rnd.randrange(30, 700))).isoformat()} for a, t, disco, uri in temas]}
    pls = [playlist(f"Playlist {p}", [(a, *tema_de(a)) for a in rnd.sample(artistas, 8) for _ in range(3)]) for p in range(7)]
    a = artistas[3]
    pls.append(playlist("Un solo disco", [(a, t, f"Disco {a['nombre'][-2:]}-0", f"spotify:track:x{j}") for j, t in enumerate(a["discos"][0])]))

    def zipear(nombre, archivos):
        ruta = carpeta / nombre
        with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
            for n, contenido in archivos.items():
                z.writestr(n, json.dumps(contenido))
        return ruta
    mitad = len(audio) // 2
    ext = {"Spotify Extended Streaming History/Streaming_History_Audio_2023-2024_0.json": audio[:mitad],
           "Spotify Extended Streaming History/Streaming_History_Audio_2024-2025_1.json": audio[mitad:]}
    vid = {"Spotify Extended Streaming History/Streaming_History_Video_2023-2025.json": video}
    acc = {"Spotify Account Data/StreamingHistory_music_0.json": cuenta_m, "Spotify Account Data/StreamingHistory_podcast_0.json": cuenta_p,
           "Spotify Account Data/Playlist1.json": {"playlists": pls}}
    e, s, c = zipear("extended.zip", {**ext, **vid}), zipear("sin_video.zip", ext), zipear("account.zip", acc)
    return {"Extended + Account data": [e, c], "solo Account data": [c], "Extended sin video": [s]}


# ---------- comparación ----------
JS = """(S0)=>{Object.assign(S,S0); const base=baseFilter(),rows=base.filter(inRange),sk=baseFilter(true).filter(inRange);
 const o={}; for(const p of PANELS) o[p.id]=buildSpec(p.id,rows,base,sk);
 o.kpis=kpis(rows,sk).replace(/<[^>]+>/g,'|').split(/\\|+/).filter(Boolean); o.n=ALL.length; o.drop=DROPPED;
 o.slope=o.slope&&o.slope.artists?{years:o.slope.years,a:o.slope.artists}:null;
 o.pls=[...S.pl.keys()]; return o;}"""
ok = mal = 0


def chk(nombre, a, b):
    """Compara dos listas; si difieren, muestra solo el nombre del chequeo y las posiciones (nunca los datos)."""
    global ok, mal
    a, b = list(a), list(b)
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    igual = len(a) == len(b) and all(abs(x - y) < 1e-6 if num(x) and num(y) else x == y for x, y in zip(a, b))
    ok += igual
    mal += not igual
    if not igual:
        print(f"  DIFIERE {nombre}: largo {len(a)} vs {len(b)}, posiciones {[i for i, (x, y) in enumerate(zip(a, b)) if x != y][:3]}")


def comparar(pg, archivos, sin_video_esperado):
    f = lambda s: s.dt.strftime("%d/%m/%Y") if len(s) else pd.Series([], dtype=object)   # tabla vacía: sin fechas
    h = cargar([(p.name, p.read_bytes()) for p in archivos])
    T = con_hora_local(h.df, ZONA)
    if sin_video_esperado is not None:
        chk("aviso sin video (HTML)", [pg.locator("#novideo").is_visible()], [sin_video_esperado])
        chk("aviso sin video (Streamlit)", [h.sin_video], [sin_video_esperado])
    INI, FIN = T["dia"].iloc[0], T["dia"].iloc[-1]
    medio = (INI + (FIN - INI) / 3).normalize()
    casos = [("horas", 30, None, INI, FIN, "", "mes", 10), ("plays", 0, "music", medio, FIN - pd.Timedelta(days=40), "", "semana", 25),
             ("horas", 60, None, medio, FIN, "1", "dia", 15), ("plays", 30, "music", INI, FIN, "", "anio", 50)]
    for met, ms, tipo, d0, d1, q, gran, n in casos:
        print(f"  filtros: {met}, ≥{ms} s, {tipo or 'todo'}, {gran}, top {n}{', búsqueda' if q else ''}")
        o = pg.evaluate(JS, {"metric": {"horas": "hours", "plays": "plays"}[met], "minsec": ms, "kind": tipo or "all",
                             "from": f"{d0:%Y-%m-%d}", "to": f"{d1:%Y-%m-%d}", "q": q,
                             "gran": {"mes": "month", "semana": "week", "dia": "day", "anio": "year"}[gran], "topn": n})
        sm = an.filtrar(T, tipo=tipo, texto=q)
        base = sm[sm.ms >= ms * 1000]
        df, sk = an.en_rango(base, d0, d1), an.en_rango(sm, d0, d1)
        chk("registros", [o["n"], o["drop"]], [len(T), h.omitidos])
        for pid, col in [("artistas", "artist"), ("temas", "tema"), ("albumes", "disco"), ("podcasts", "show")]:
            s = an.top(df, col, met, n)
            chk(pid, o[pid].get("y", []), s.values)
            if pid != "podcasts" or len(s):
                chk(pid + " nombres", o[pid].get("x", []), s.index)
        chk("mapa de calor", sum(o["heat"]["z"], []), an.dia_por_hora(df, met).values.ravel())
        chk("por hora", o["hora"]["y"], an.por_hora(df, met))
        chk("por día", o["dow"]["y"], an.por_dia_semana(df, met))
        s = an.en_el_tiempo(df, met, gran)
        chk("en el tiempo", o["tiempo"]["y"], s)
        chk("en el tiempo fechas", o["tiempo"]["x"], s.index.strftime("%Y-%m-%d"))
        s = an.canciones_por_artista(df, n)
        chk("canciones distintas", o["unicas"].get("y", []), s.values)
        chk("canciones distintas nombres", o["unicas"].get("x", []), s.index)
        chk("artistas nuevos", o["nuevos"]["y"], an.artistas_nuevos(base, d0, d1, INI)[0])
        chk("descubrimiento", o["descubre"]["y"], an.descubrimiento(df, base, met, d0, d1, INI)[0])
        chk("fidelidad", o["fidelidad"]["y"], an.fidelidad(df, met, n, d0, d1))
        g = lambda k, i: [r[i] for r in o[k].get("rows", [])]
        e = lambda k, i: [int(r[i].split()[0].replace(".", "")) for r in o[k].get("rows", [])]
        t = an.repetidos_en_un_dia(df, n); chk("repetidos en un día", e("repday", 3), t.veces); chk("repetidos fecha", g("repday", 2), f(t.dia))
        t = an.dias_seguidos(df, n); chk("días seguidos", e("rachas", 4), t.dias); chk("días seguidos fecha", g("rachas", 3), f(t.hasta))
        t = an.loops(df, an.en_rango(T[T.ms >= ms * 1000], d0, d1), n); chk("loops", e("loops", 3), t.veces); chk("loops fecha", g("loops", 2), f(t.dia))
        t = an.obsesiones(df, "artist", d1, n)
        chk("obsesiones", g("obsesiones", 1), t.nombre)
        chk("obsesiones período", g("obsesiones", 2), f(t.desde) + " – " + f(t.hasta))
        chk("obsesiones en curso", [bool(x) for x in g("obsesiones", 5)], t.en_curso)
        t = an.vida_util(df, n); chk("vida útil", g("vida", 1), t.artista); chk("vida útil fecha", g("vida", 2), f(t.primera))
        t = an.abandonados(df, n); chk("abandonados", g("abandonados", 1), t.artista); chk("abandonados plays", e("abandonados", 2), t.plays)
        rk = an.ranking_anual(df, met)
        if o["slope"] is None or rk is None:
            chk("ranking año a año", [o["slope"] is None], [rk is None])
        else:
            chk("ranking años", o["slope"]["years"], map(str, rk["puesto"].columns))
            A = {a["name"]: [x or 0 for x in a["r"]] for a in o["slope"]["a"]}
            chk("ranking año a año", [A == {k: list(v) for k, v in rk["puesto"].fillna(0).iterrows()}], [True])
        if len(h.playlists):
            orden = an.orden_playlists(T, h.playlists)
            eleg = list(orden[orden > 0].index[:5])
            chk("playlists elegidas", o["pls"], eleg)
            t = an.playlists_por_mes(df, h.playlists, eleg, met, d0, d1)
            for s in o["playlists"]["series"]:
                chk("playlists", s["y"], t[s["name"]])
        r = an.resumen(df, sk, d0, d1)
        K = o["kpis"]
        val = lambda etiqueta: K[K.index(etiqueta) + 1]
        chk("KPIs", [val("Minutos escuchados"), val("Reproducciones"), val("Artistas únicos"), val("Temas únicos"), val("Racha más larga"),
                     val("Día más intenso"), val("% de días con actividad")],
            [gr.entero(r["minutos"]), gr.entero(r["plays"]), gr.entero(r["artistas"]), gr.entero(r["temas"]), f"{r['racha']} días",
             f"{r['dia_top']:%d/%m/%Y}", f"{r['pct_dias']:.0f}%"])


def main():
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory() as tmp:
        if sys.argv[1:]:
            grupos = {"tus archivos": [Path(x) for x in sys.argv[1:]]}
            esperado = {"tus archivos": None}
        else:
            grupos = sinteticos(Path(tmp))
            esperado = {"Extended + Account data": False, "solo Account data": False, "Extended sin video": True}
        with sync_playwright() as p:
            nav = p.chromium.launch(executable_path=str(CHROME)) if CHROME.exists() else p.chromium.launch()
            for nombre, archivos in grupos.items():
                print(nombre)
                pg = nav.new_page(timezone_id=ZONA)
                errores = []
                pg.on("pageerror", lambda ex: errores.append(str(ex)))
                pg.goto((REPO / "docs" / "index.html").as_uri())
                pg.set_input_files("#file", [str(a) for a in archivos])
                pg.wait_for_selector("#app:not(.hidden)", timeout=120_000)
                if esperado[nombre] is None:
                    print("  aviso sin video:", "sí" if pg.locator("#novideo").is_visible() else "no")
                comparar(pg, archivos, esperado[nombre])
                chk("errores de JavaScript", errores, [])
                pg.close()
            nav.close()
    print(f"\nIguales: {ok}. Distintos: {mal}.")
    sys.exit(1 if mal else 0)


if __name__ == "__main__":
    main()
