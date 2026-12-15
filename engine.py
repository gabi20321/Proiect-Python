import hashlib
import numpy as np
from typing import List, Dict, Any, Tuple
from database import get_all_tracks, get_conn

#lista genuri principale pt codificare vectoriala
GENRE_LIST = [
    "Pop", "Rap/Hip-Hop", "Rock", "Dance", "R&B", "Alternative",
    "Electro", "Folk", "Reggae", "Jazz", "Classical", "Metal"
]


def _hash_bucket(text: str, buckets: int) -> int:#calculare index hash pt artist sau tag
    h = hashlib.md5(text.lower().strip().encode("utf-8")).hexdigest()
    return int(h[:8], 16) % buckets


def build_catalog_stats(all_tracks: List[Dict[str, Any]]) -> Dict[str, np.ndarray]:#valori sortate din catalog pt percentile
    #bpm, gain si an sunt reale doar la piesele imbogatite, rank-ul la toate
    enriched = [t for t in all_tracks if t.get("enriched")]
    stats = {k: np.sort([float(t.get(k) or 0) for t in enriched]) for k in ("bpm", "gain", "release_year")}
    stats["rank"] = np.sort([float(t.get("rank") or 0) for t in all_tracks])
    return stats


def build_track_vector(track: Dict[str, Any], stats: Dict[str, np.ndarray] = None) -> np.ndarray:#transformare piesa in vector normalizat de 32 dimensiuni
    vec = np.zeros(32, dtype=np.float32)
    real = bool(track.get("enriched"))

    #percentila in catalog pt bpm, gain, an si rank
    if stats:
        for i, key in enumerate(("bpm", "gain", "release_year", "rank")):
            vals = stats[key]
            if len(vals) and (real or key == "rank") and track.get(key) is not None:
                vec[i] = np.searchsorted(vals, float(track[key]), side="right") / len(vals)

    #codificare gen si taguri, doar daca nu sunt valori implicite
    if real:
        genre = track.get("genre")
        if genre in GENRE_LIST:
            vec[4 + GENRE_LIST.index(genre)] = 1.0

        for tag in track.get("tags", []):
            if tag in GENRE_LIST:
                vec[4 + GENRE_LIST.index(tag)] = 1.0
            else:
                vec[16 + _hash_bucket(str(tag), 8)] += 1.0

    #amprenta artistului
    vec[24 + _hash_bucket(track.get("artist") or "", 8)] = 1.0

    #normalizare l2 pe fiecare bloc, apoi pe tot vectorul
    for block in (slice(0, 4), slice(4, 16), slice(16, 24), slice(24, 32)):
        norm = np.linalg.norm(vec[block])
        if norm > 0:
            vec[block] /= norm
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec /= norm
    return vec


class TasteModel:
    def __init__(self, liked_tracks: List[Dict[str, Any]], disliked_tracks: List[Dict[str, Any]], stats: Dict[str, np.ndarray] = None):#construire profil utilizator din like si dislike
        self.liked_tracks = liked_tracks
        self.disliked_tracks = disliked_tracks

        self.liked_vecs = [build_track_vector(t, stats) for t in liked_tracks]
        self.disliked_vecs = [build_track_vector(t, stats) for t in disliked_tracks]

    def score_candidate(self, track: Dict[str, Any], cand_vec: np.ndarray) -> Tuple[float, str]:#calcul scor pt o piesa candidata
        if not self.liked_vecs:
            return 0.0, "Piesa populara din catalog"

        sims_pos = [float(np.dot(cand_vec, lv)) for lv in self.liked_vecs]
        best_idx = int(np.argmax(sims_pos))
        max_pos = sims_pos[best_idx]
        mean_pos = float(np.mean(sims_pos))
        base_score = 0.65 * max_pos + 0.35 * mean_pos

        #penalizare daca seamana prea mult cu o piesa exclusa
        max_neg = 0.0
        if self.disliked_vecs:
            max_neg = max(float(np.dot(cand_vec, dv)) for dv in self.disliked_vecs)

        final = base_score - 0.5 * max_neg

        #explicatie scurta pt recomandare
        trunc = 18
        art = track.get("artist", "")
        gen = track.get("genre")
        ref_track = self.liked_tracks[best_idx]
        ref_title = (ref_track.get("title") or "")[:trunc]
        if art == ref_track.get("artist"):
            reason = f"Acelasi artist cu '{ref_title}'"
        elif gen and gen == ref_track.get("genre"):
            reason = f"Vibe {gen} ca '{ref_title}'"
        else:
            reason = f"Similara cu '{ref_title}' ({(ref_track.get('artist') or '')[:trunc]})"

        return float(final), reason


def run_ials_numpy(user_id: int, all_tracks: List[Dict[str, Any]], factors: int = 8, iterations: int = 4) -> Dict[str, float]:#filtrare colaborativa ials in numpy
    conn = get_conn()
    try:
        rows = conn.execute("SELECT user_id, track_id, signal, rating FROM interactions").fetchall()
    finally:
        conn.close()

    if len(rows) < 4:
        return {}

    user_ids = sorted(list({r["user_id"] for r in rows} | {user_id}))
    track_ids = [t["id"] for t in all_tracks]
    u_map = {u: i for i, u in enumerate(user_ids)}
    t_map = {t: i for i, t in enumerate(track_ids)}

    m, n = len(user_ids), len(track_ids)
    if m < 2 or n < 2:
        return {}

    P = np.zeros((m, n), dtype=np.float32)
    C = np.ones((m, n), dtype=np.float32)
    alpha = 15.0
    reg = 0.1

    for r in rows:#construire matrice de preferinte si incredere
        uid, tid = r["user_id"], r["track_id"]
        if uid in u_map and tid in t_map:
            val = float(r["signal"] or 0)
            if r["rating"]:
                val += (float(r["rating"]) - 5.0) / 5.0
            if val > 0:
                P[u_map[uid], t_map[tid]] = 1.0
                C[u_map[uid], t_map[tid]] = 1.0 + alpha * val

    rng = np.random.default_rng(42)
    X = rng.normal(0, 0.1, size=(m, factors)).astype(np.float32)
    Y = rng.normal(0, 0.1, size=(n, factors)).astype(np.float32)
    I_f = np.eye(factors, dtype=np.float32) * reg

    for _ in range(iterations):#optimizare alternativa pt utilizatori si piese
        YtY = Y.T @ Y
        for u in range(m):
            Cu = np.diag(C[u] - 1.0)
            A = YtY + Y.T @ Cu @ Y + I_f
            b = Y.T @ (C[u] * P[u])
            X[u] = np.linalg.solve(A, b)

        XtX = X.T @ X
        for i in range(n):
            Ci = np.diag(C[:, i] - 1.0)
            A = XtX + X.T @ Ci @ X + I_f
            b = X.T @ (C[:, i] * P[:, i])
            Y[i] = np.linalg.solve(A, b)

    u_idx = u_map[user_id]
    preds = X[u_idx] @ Y.T
    return {track_ids[i]: float(preds[i]) for i in range(n)}


def recommend_for_user(user_id: int, top_k: int = 24, lambda_mmr: float = 0.78) -> List[Dict[str, Any]]:#generare lista finala de recomandari
    all_tracks = get_all_tracks()
    if not all_tracks:
        return []

    conn = get_conn()
    try:
        inter_rows = conn.execute(
            "SELECT track_id, signal, rating FROM interactions WHERE user_id = ?", (user_id,)
        ).fetchall()
    finally:
        conn.close()

    liked_ids = set()
    disliked_ids = set()
    for r in inter_rows:#separam piesele apreciate de cele excluse
        sig = r["signal"] or 0
        rat = r["rating"] or 0
        if sig == 1 or rat >= 7:
            liked_ids.add(r["track_id"])
        elif sig == -1 or (0 < rat <= 4):
            disliked_ids.add(r["track_id"])

    liked_tracks = [t for t in all_tracks if t["id"] in liked_ids]
    disliked_tracks = [t for t in all_tracks if t["id"] in disliked_ids]

    if not liked_tracks:
        return []

    stats = build_catalog_stats(all_tracks)
    taste = TasteModel(liked_tracks, disliked_tracks, stats)
    ials_scores = run_ials_numpy(user_id, all_tracks)
    n_events = len(liked_tracks) + len(disliked_tracks)
    cf_weight = n_events / (n_events + 20.0) if ials_scores else 0.0

    candidates = []
    cand_vecs = []

    for track in all_tracks:#calculam scorul combinat pt fiecare piesa neascultata
        tid = track["id"]
        if tid in liked_ids or tid in disliked_ids:
            continue

        vec = build_track_vector(track, stats)
        c_score, reason = taste.score_candidate(track, vec)
        cf_score = ials_scores.get(tid, 0.0)

        blended = (1.0 - cf_weight) * c_score + cf_weight * cf_score
        t_copy = track.copy()
        t_copy["raw_score"] = blended
        t_copy["reason"] = reason
        candidates.append(t_copy)
        cand_vecs.append(vec)

    if not candidates:
        return []

    #diversificare rezultate cu mmr ca sa nu domine un singur artist
    selected_indices: List[int] = []
    remaining = list(range(len(candidates)))

    while remaining and len(selected_indices) < top_k:
        best_idx = -1
        best_mmr = float("-inf")
        for idx in remaining:
            rel = candidates[idx]["raw_score"]
            if not selected_indices:
                div_penalty = 0.0
            else:
                max_sim = max(float(np.dot(cand_vecs[idx], cand_vecs[s])) for s in selected_indices)
                div_penalty = max_sim

            mmr_val = lambda_mmr * rel - (1.0 - lambda_mmr) * div_penalty
            if mmr_val > best_mmr:
                best_mmr = mmr_val
                best_idx = idx

        selected_indices.append(best_idx)
        remaining.remove(best_idx)

    final_recs = [candidates[i] for i in selected_indices]

    #scor de potrivire relativ la cea mai buna piesa selectata
    max_blended = max(r["raw_score"] for r in final_recs)
    for r in final_recs:
        r["match_score"] = int(round(100 * max(0.0, r["raw_score"]) / max_blended)) if max_blended > 0 else 0

    final_recs.sort(key=lambda x: x["match_score"], reverse=True)
    return final_recs