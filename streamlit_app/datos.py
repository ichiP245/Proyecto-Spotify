"""Lectura del .zip de Spotify: de los archivos subidos a un DataFrame limpio.

Del Extended se leen los archivos de audio y también los de video (Streaming_History_Video_*.json): ahí Spotify guarda
los podcasts que se reproducen como video y los videoclips. Cada registro trae el tema o el episodio, así que se
clasifica igual que el audio. Solo se leen las columnas de COLUMNAS. La IP y el nombre de usuario que trae el archivo se descartan al abrirlo.
"""
import io
import json
import re
import zipfile
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

MAX_JSON = 200_000_000  # los JSON reales de Spotify pesan pocos MB
COLUMNAS = [
    "ts", "ms_played", "platform", "reason_end", "shuffle",
    "master_metadata_track_name", "master_metadata_album_artist_name", "master_metadata_album_album_name",
    "episode_name", "episode_show_name", "spotify_track_uri", "spotify_episode_uri",
]


@dataclass
class Historial:
    df: pd.DataFrame                  # una fila por reproducción, ordenadas por fecha
    playlists: pd.DataFrame           # una fila por tema de cada playlist: playlist, nk, desde
    omitidos: int = 0                 # registros sin tema ni episodio
    playlists_album: int = 0          # playlists ocultas por ser un solo disco
    ignorados: list[str] = field(default_factory=list)
    solo_cuenta: bool = False         # True si el historial sale del "Account data"
    sin_video: bool = False           # True si hay Extended pero no vinieron sus archivos de video


def plataforma(p) -> str:
    s = p.lower() if isinstance(p, str) else ""
    if not s:
        return "Desconocida"
    for nombre, claves in [
        ("Web player", ("web_player", "web player")), ("Android", ("android",)), ("iOS", ("iphone", "ipad")),
        ("macOS", ("osx", "os x", "macos", "mac ")), ("Windows", ("windows",)), ("Linux", ("linux",)),
        ("Chromecast", ("cast",)), ("PlayStation", ("playstation", "ps4", "ps5")), ("TV", ("tv",)),
        ("Parlante", ("sonos", "alexa", "echo", "speaker")),
    ]:
        if any(c in s for c in claves) or (nombre == "iOS" and s.startswith("ios")):
            return nombre
    return "Otro"


def clave_tema(tema, artista) -> str:
    """Clave para cruzar el historial con las playlists (nombre + artista, sin mayúsculas)."""
    return f"{(tema or '').lower().strip()}|{(artista or '').lower().strip()}"


# ---------- lectura de archivos ----------
def _sirve(nombre: str) -> bool:
    base = nombre.rsplit("/", 1)[-1].lower()
    return (base.endswith(".json") and bool(re.search("streaminghistory|streaming_history|playlist", base))
            and "__MACOSX" not in nombre)


def _leer_jsons(archivos, ignorados: list[str]):
    """Genera (nombre, contenido) por cada JSON útil. Nada se ejecuta ni se escribe en disco."""
    def parsear(nombre, crudo):
        try:
            yield nombre, json.loads(crudo)
        except (ValueError, RecursionError):
            ignorados.append(f"{nombre} (no es un JSON válido)")

    for nombre, crudo in archivos:
        if nombre.lower().endswith(".zip"):
            try:
                with zipfile.ZipFile(io.BytesIO(crudo)) as z:
                    for info in z.infolist():
                        if not _sirve(info.filename):
                            continue
                        corto = info.filename.rsplit("/", 1)[-1]
                        if info.file_size > MAX_JSON:
                            ignorados.append(f"{corto} (demasiado grande)")
                            continue
                        yield from parsear(corto, z.read(info))
            except (zipfile.BadZipFile, zipfile.zlib.error, RuntimeError, NotImplementedError, EOFError):
                ignorados.append(f"{nombre} (no es un zip válido)")
        elif nombre.lower().endswith(".json"):
            if len(crudo) > MAX_JSON:
                ignorados.append(f"{nombre} (demasiado grande)")
            else:
                yield from parsear(nombre, crudo)
        else:
            ignorados.append(f"{nombre} (no es .zip ni .json)")


def _texto(s: pd.Series) -> pd.Series:
    """Textos vacíos o ausentes -> None."""
    s = s.astype(object)
    return s.where(s.notna() & (s != ""), None)


def _extendido(registros: list[dict]) -> tuple[pd.DataFrame, int]:
    d = pd.DataFrame.from_records([[r.get(c) for c in COLUMNAS] for r in registros], columns=COLUMNAS)
    tema, episodio, show = (_texto(d[c]) for c in ("master_metadata_track_name", "episode_name", "episode_show_name"))
    out = pd.DataFrame({
        "t": pd.to_datetime(d["ts"], utc=True, errors="coerce"),
        "ms": pd.to_numeric(d["ms_played"], errors="coerce").fillna(0),
        "kind": np.where(episodio.notna() | show.notna(), "podcast", "music"),
        "artist": _texto(d["master_metadata_album_artist_name"]), "track": tema,
        "album": _texto(d["master_metadata_album_album_name"]), "show": show, "episode": episodio,
        "uri": _texto(d["spotify_track_uri"]).fillna(_texto(d["spotify_episode_uri"])),
        "plat": d["platform"].map(plataforma),
        # 'skipped' recién es confiable desde 2022; 'fwdbtn' (botón siguiente) sirve para todos los años
        "skip": d["reason_end"].eq("fwdbtn"),
        "shuffle": d["shuffle"].eq(True),
        "has_skip": d["reason_end"].notna(),
    })
    con_datos = tema.notna() | episodio.notna()
    return out[con_datos], int((~con_datos).sum())


def _cuenta(registros: list[dict]) -> tuple[pd.DataFrame, int]:
    """Account data: solo el último año, sin álbum, plataforma ni saltos. endTime viene en UTC."""
    cols = ["endTime", "msPlayed", "trackName", "artistName", "podcastName", "episodeName"]
    d = pd.DataFrame.from_records([[r.get(c) for c in cols] for r in registros], columns=cols)
    tema, show, episodio = (_texto(d[c]) for c in ("trackName", "podcastName", "episodeName"))
    es_podcast = tema.isna() & (show.notna() | episodio.notna())
    out = pd.DataFrame({
        "t": pd.to_datetime(d["endTime"], utc=True, errors="coerce"),
        "ms": pd.to_numeric(d["msPlayed"], errors="coerce").fillna(0),
        "kind": np.where(es_podcast, "podcast", "music"),
        "artist": _texto(d["artistName"]).where(~es_podcast, None), "track": tema,
        "album": None, "show": show.where(es_podcast, None), "episode": episodio.where(es_podcast, None),
        "uri": None, "plat": "Desconocida", "skip": False, "shuffle": False, "has_skip": False,
    })
    con_datos = tema.notna() | es_podcast
    return out[con_datos], int((~con_datos).sum())


def _playlists(objetos: list[dict]) -> tuple[pd.DataFrame, int]:
    filas, vistas, de_album = [], set(), 0
    for obj in objetos:
        for p in obj.get("playlists") or []:
            temas = [(i["track"], i.get("addedDate")) for i in p.get("items") or []
                     if (i.get("track") or {}).get("trackName")]
            nombre = p.get("name") or "(sin nombre)"
            # El archivo no dice quién creó cada playlist. Si todos los temas son del mismo disco,
            # es un álbum guardado como playlist y no una armada por la persona: queda afuera.
            if len(temas) > 1 and len({t.get("albumName") for t, _ in temas}) <= 1:
                de_album += 1
                continue
            if nombre in vistas:
                continue
            vistas.add(nombre)
            filas += [(nombre, clave_tema(t["trackName"], t.get("artistName")), agregado) for t, agregado in temas]
    df = pd.DataFrame(filas, columns=["playlist", "nk", "desde"]).drop_duplicates(["playlist", "nk"])
    df["desde"] = pd.to_datetime(df["desde"], errors="coerce").fillna(pd.Timestamp(1970, 1, 1))
    return df, de_album


def _armar(ext: list[dict], cuenta: list[dict], playlists: list[dict], ignorados: list[str], hay_video=True) -> Historial:
    df, omitidos = _extendido(ext) if ext else _cuenta(cuenta)
    df = df.dropna(subset=["t"])
    df = df.assign(_id=df["uri"].fillna(df["track"]).fillna(df["episode"])).drop_duplicates(["t", "_id", "ms"])
    df = df.drop(columns="_id").sort_values("t", kind="stable").reset_index(drop=True)
    artista = df["artist"].fillna("")
    df["tema"] = (df["track"] + " — " + artista).where(df["track"].notna(), None)
    df["disco"] = (df["album"] + " — " + artista).where(df["album"].notna(), None)
    df["nk"] = [clave_tema(t, a) if t else None for t, a in zip(df["track"], df["artist"])]
    df["busqueda"] = (artista + " " + df["track"].fillna("") + " " + df["show"].fillna("") + " "
                      + df["album"].fillna("") + " " + df["episode"].fillna("")).str.lower()
    pl, de_album = _playlists(playlists)
    return Historial(df, pl, omitidos, de_album, ignorados, solo_cuenta=not ext, sin_video=bool(ext) and not hay_video)


def cargar(archivos: list[tuple[str, bytes]]) -> Historial:
    """archivos: lista de (nombre, contenido). Si hay Extended, se ignora el historial del Account data."""
    ext, cuenta, playlists, ignorados, hay_video = [], [], [], [], False
    for nombre, obj in _leer_jsons(archivos, ignorados):
        hay_video |= "video" in nombre.lower()
        if "playlist" in nombre.lower():
            if isinstance(obj, dict) and isinstance(obj.get("playlists"), list):
                playlists.append(obj)
        elif isinstance(obj, list) and obj and isinstance(obj[0], dict):
            registros = [r for r in obj if isinstance(r, dict)]
            if "ts" in obj[0]:
                ext += registros
            elif "endTime" in obj[0]:
                cuenta += registros
    if not ext and not cuenta:
        return Historial(pd.DataFrame(), pd.DataFrame(), ignorados=ignorados)
    return _armar(ext, cuenta, playlists, ignorados, hay_video)


def con_hora_local(df: pd.DataFrame, zona: str) -> pd.DataFrame:
    """Agrega las columnas de calendario en la zona horaria pedida."""
    local = df["t"].dt.tz_convert(zona).dt.tz_localize(None)
    dia = local.dt.normalize()
    return df.assign(dia=dia, mes=dia - pd.to_timedelta(dia.dt.day - 1, unit="D"), anio=local.dt.year,
                     hora=local.dt.hour, dow=local.dt.dayofweek)


# ---------- datos de ejemplo ----------
def ejemplo(n: int = 30_000) -> Historial:
    """Historial inventado, para probar la app sin subir nada."""
    rng = np.random.default_rng(7)
    artistas = ["Daft Punk", "Bonobo", "Fito Páez", "Soda Stereo", "Radiohead", "Tame Impala", "Charly García", "Dua Lipa",
                "Bad Bunny", "Four Tet", "Caribou", "Spinetta", "Röyksopp", "Kraftwerk", "Rosalía", "Jamie xx"]
    plats = ["Android OS 13", "web_player windows 10;chrome", "windows 10", "Google Chromecast"]
    inicio, dias = pd.Timestamp("2022-01-01", tz="UTC"), 1790
    ext = []
    for _ in range(n):
        hora = (18 + rng.random() * 6) if rng.random() < .6 else (8 + rng.random() * 10)
        t = inicio + pd.Timedelta(days=int(rng.random() ** .8 * dias), seconds=int(hora * 3600))
        fila = {"ts": t.isoformat(), "platform": plats[rng.integers(4)], "shuffle": bool(rng.random() < .5)}
        if rng.random() < .07:
            fila |= {"ms_played": int(rng.integers(600_000, 2_400_000)), "episode_name": f"Episodio {rng.integers(1, 41)}",
                     "episode_show_name": ["Charlas de datos", "Fútbol y números", "Historia pop"][rng.integers(3)],
                     "reason_end": "trackdone"}
        else:
            ai = int(rng.random() ** 1.7 * len(artistas))
            salto = rng.random() < .12 + ai * .02
            fila |= {"ms_played": int(rng.integers(0, 28_000) if salto else rng.integers(120_000, 300_000)),
                     "master_metadata_track_name": f"Tema {1 + int(rng.random() ** 1.5 * 12)}",
                     "master_metadata_album_artist_name": artistas[ai],
                     "master_metadata_album_album_name": f"Álbum {rng.integers(1, 4)}",
                     "reason_end": "fwdbtn" if salto else "trackdone"}
        ext.append(fila)
    nombres = ["Para correr", "Domingo tranqui", "Previa", "Estudiar", "Viaje"]
    pls = [{"name": nombre, "items": [
        {"track": {"trackName": f"Tema {t}", "artistName": a, "albumName": a}, "addedDate": "2022-01-01"}
        for j, a in enumerate(artistas) for t in range(1, 13) if (j * 3 + t) % 7 == i]} for i, nombre in enumerate(nombres)]
    return _armar(ext, [], [{"playlists": pls}], [])
