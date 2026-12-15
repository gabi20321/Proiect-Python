import json
import sqlite3
import time
from typing import List, Dict, Any, Set

from database import get_conn
from engine import recommend_for_user

#functiile care modifica intorc (ok, mesaj); create_playlist si generate_mix intorc (ok, mesaj, playlist_id)
#foreign_keys nu e activ pe conexiuni, deci piesele din playlist se sterg explicit

DUP_NAME = "Exista deja un playlist cu acest nume"
NOT_FOUND = "Playlistul nu exista"


def _clean_name(name) -> str:#validare nume playlist, intoarce "" daca e invalid
    name = (name or "").strip()
    return name if 1 <= len(name) <= 40 else ""


def _owns(conn, user_id, playlist_id) -> bool:#verificare ca playlistul apartine utilizatorului
    return conn.execute("SELECT 1 FROM playlists WHERE id = ? AND user_id = ?", (playlist_id, user_id)).fetchone() is not None


def _track_dict(r) -> Dict[str, Any]:#conversie rand in dictionar piesa ca in database.get_all_tracks
    d = dict(r)
    try:
        d["tags"] = json.loads(d.get("tags") or "[]")
    except Exception:
        d["tags"] = []
    return d


def create_playlist(user_id, name):#creare playlist nou
    if not (name := _clean_name(name)):
        return False, "Numele trebuie sa aiba intre 1 si 40 de caractere", None
    conn = get_conn()
    try:
        with conn:
            cur = conn.execute("INSERT INTO playlists (user_id, name) VALUES (?, ?)", (user_id, name))
        return True, f"Playlistul \"{name}\" a fost creat", cur.lastrowid
    except sqlite3.IntegrityError:
        return False, DUP_NAME, None
    finally:
        conn.close()


def rename_playlist(user_id, playlist_id, name):#redenumire playlist
    if not (name := _clean_name(name)):
        return False, "Numele trebuie sa aiba intre 1 si 40 de caractere"
    conn = get_conn()
    try:
        with conn:
            cur = conn.execute("UPDATE playlists SET name = ? WHERE id = ? AND user_id = ?", (name, playlist_id, user_id))
        return (True, "Playlist redenumit") if cur.rowcount else (False, NOT_FOUND)
    except sqlite3.IntegrityError:
        return False, DUP_NAME
    finally:
        conn.close()


def delete_playlist(user_id, playlist_id):#stergere playlist impreuna cu piesele lui
    conn = get_conn()
    try:
        with conn:
            if not _owns(conn, user_id, playlist_id):
                return False, NOT_FOUND
            conn.execute("DELETE FROM playlist_tracks WHERE playlist_id = ?", (playlist_id,))
            conn.execute("DELETE FROM playlists WHERE id = ?", (playlist_id,))
        return True, "Playlist sters"
    finally:
        conn.close()


def get_user_playlists(user_id) -> List[Dict[str, Any]]:#lista playlisturi cu numar piese si coperta primei piese
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT p.id, p.name, p.created_at,
                   (SELECT COUNT(*) FROM playlist_tracks x WHERE x.playlist_id = p.id) AS track_count,
                   (SELECT t.cover_path FROM playlist_tracks x JOIN tracks t ON t.id = x.track_id
                     WHERE x.playlist_id = p.id ORDER BY x.position LIMIT 1) AS cover_path
            FROM playlists p WHERE p.user_id = ? ORDER BY p.id DESC
            """, (user_id,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def add_track(user_id, playlist_id, track_id):#adaugare piesa la finalul playlistului
    conn = get_conn()
    try:
        with conn:
            if not _owns(conn, user_id, playlist_id):
                return False, NOT_FOUND
            conn.execute(
                "INSERT INTO playlist_tracks (playlist_id, track_id, position) "
                "VALUES (?, ?, (SELECT COALESCE(MAX(position), 0) + 1 FROM playlist_tracks WHERE playlist_id = ?))",
                (playlist_id, str(track_id), playlist_id),
            )
        return True, "Piesa a fost adaugata in playlist"
    except sqlite3.IntegrityError:
        return False, "Piesa este deja in acest playlist"
    finally:
        conn.close()


def remove_track(user_id, playlist_id, track_id):#scoatere piesa si recompactare pozitii
    conn = get_conn()
    try:
        with conn:
            if not _owns(conn, user_id, playlist_id):
                return False, NOT_FOUND
            row = conn.execute("SELECT position FROM playlist_tracks WHERE playlist_id = ? AND track_id = ?",
                               (playlist_id, str(track_id))).fetchone()
            if not row:
                return False, "Piesa nu este in acest playlist"
            conn.execute("DELETE FROM playlist_tracks WHERE playlist_id = ? AND track_id = ?", (playlist_id, str(track_id)))
            conn.execute("UPDATE playlist_tracks SET position = position - 1 WHERE playlist_id = ? AND position > ?",
                         (playlist_id, row["position"]))
        return True, "Piesa a fost scoasa din playlist"
    finally:
        conn.close()


def move_track(user_id, playlist_id, track_id, direction):#mutare piesa sus/jos prin schimb cu vecinul
    conn = get_conn()
    try:
        with conn:
            if not _owns(conn, user_id, playlist_id):
                return False, NOT_FOUND
            row = conn.execute("SELECT position FROM playlist_tracks WHERE playlist_id = ? AND track_id = ?",
                               (playlist_id, str(track_id))).fetchone()
            if not row:
                return False, "Piesa selectata nu este in acest playlist"
            pos = row["position"]
            up = direction == "up"
            nb = conn.execute(
                "SELECT track_id, position FROM playlist_tracks WHERE playlist_id = ? AND position "
                + ("< ? ORDER BY position DESC" if up else "> ? ORDER BY position ASC") + " LIMIT 1",
                (playlist_id, pos),
            ).fetchone()
            if not nb:
                return False, "Piesa este deja prima" if up else "Piesa este deja ultima"
            conn.execute("UPDATE playlist_tracks SET position = ? WHERE playlist_id = ? AND track_id = ?", (nb["position"], playlist_id, str(track_id)))
            conn.execute("UPDATE playlist_tracks SET position = ? WHERE playlist_id = ? AND track_id = ?", (pos, playlist_id, nb["track_id"]))
        return True, "Piesa a fost mutata"
    finally:
        conn.close()


def get_playlist_tracks(user_id, playlist_id) -> List[Dict[str, Any]]:#piesele playlistului in ordinea pozitiei
    conn = get_conn()
    try:
        if not _owns(conn, user_id, playlist_id):
            return []
        rows = conn.execute(
            "SELECT t.* FROM playlist_tracks pt JOIN tracks t ON t.id = pt.track_id WHERE pt.playlist_id = ? ORDER BY pt.position",
            (playlist_id,),
        ).fetchall()
        return [_track_dict(r) for r in rows]
    finally:
        conn.close()


def get_playlists_containing(user_id, track_id) -> Set[int]:#id-urile playlisturilor utilizatorului care contin piesa
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT pt.playlist_id FROM playlist_tracks pt JOIN playlists p ON p.id = pt.playlist_id WHERE p.user_id = ? AND pt.track_id = ?",
            (user_id, str(track_id)),
        ).fetchall()
        return {r["playlist_id"] for r in rows}
    finally:
        conn.close()


def generate_mix(user_id):#creare playlist din primele 15 recomandari (ruleaza pe thread separat)
    recs = recommend_for_user(user_id, top_k=15)[:15]
    if not recs:
        return False, "Apreciaza cateva piese intai", None
    base = f"Mix pentru tine - {time.strftime('%d.%m.%Y')}"
    conn = get_conn()
    try:
        with conn:#totul intr-o singura tranzactie, fara playlist pe jumatate
            taken = {r["name"].lower() for r in conn.execute("SELECT name FROM playlists WHERE user_id = ?", (user_id,))}
            name, n = base, 2
            while name.lower() in taken:
                name, n = f"{base} ({n})", n + 1
            pid = conn.execute("INSERT INTO playlists (user_id, name) VALUES (?, ?)", (user_id, name)).lastrowid
            conn.executemany("INSERT INTO playlist_tracks (playlist_id, track_id, position) VALUES (?, ?, ?)",
                             [(pid, str(t["id"]), i) for i, t in enumerate(recs, 1)])
        return True, f"Playlistul \"{name}\" a fost creat", pid
    except sqlite3.IntegrityError:
        return False, "Nu s-a putut crea mixul, incearca din nou", None
    finally:
        conn.close()
