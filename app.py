import os
import math
import sqlite3
import html
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
import requests

app = Flask(__name__, static_folder="frontend")

DB_PATH = os.environ.get("DB_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "devbhoomi.db"))

# ==========================================
# Custom Min Heap (No heapq used)
# ==========================================
class MinHeap:
    def __init__(self):
        self.data = []

    def push(self, item):
        self.data.append(item)
        self._sift_up(len(self.data) - 1)

    def pop(self):
        if not self.data:
            raise IndexError("pop from empty MinHeap")
        self._swap(0, len(self.data) - 1)
        item = self.data.pop()
        if self.data:
            self._sift_down(0)
        return item

    def peek(self):
        return self.data[0] if self.data else None

    def __len__(self):
        return len(self.data)

    def _sift_up(self, idx):
        while idx > 0:
            parent = (idx - 1) // 2
            if self.data[idx] < self.data[parent]:
                self._swap(idx, parent)
                idx = parent
            else:
                break

    def _sift_down(self, idx):
        n = len(self.data)
        while True:
            smallest = idx
            left = 2 * idx + 1
            right = 2 * idx + 2
            if left < n and self.data[left] < self.data[smallest]:
                smallest = left
            if right < n and self.data[right] < self.data[smallest]:
                smallest = right
            if smallest != idx:
                self._swap(idx, smallest)
                idx = smallest
            else:
                break

    def _swap(self, i, j):
        self.data[i], self.data[j] = self.data[j], self.data[i]


# ==========================================
# Seed Data: 28 Places & 30 Roads
# ==========================================
SEED_NODES = [
    # 3 Cities
    ("haridwar", "Haridwar", "city", 29.9457, 78.1642, 314),
    ("rishikesh", "Rishikesh", "city", 30.0869, 78.2676, 372),
    ("dehradun", "Dehradun", "city", 30.3165, 78.0322, 640),
    # 11 Towns
    ("mussoorie", "Mussoorie", "town", 30.4598, 78.0644, 2005),
    ("new_tehri", "New Tehri", "town", 30.3782, 78.4803, 1750),
    ("barkot", "Barkot", "town", 30.8087, 78.2030, 1220),
    ("uttarkashi", "Uttarkashi", "town", 30.7268, 78.4354, 1158),
    ("devprayag", "Devprayag", "town", 30.1460, 78.5993, 830),
    ("srinagar", "Srinagar", "town", 30.2224, 78.7834, 560),
    ("rudraprayag", "Rudraprayag", "town", 30.2844, 78.9811, 895),
    ("guptkashi", "Guptkashi", "town", 30.5229, 79.0777, 1319),
    ("karnaprayag", "Karnaprayag", "town", 30.2602, 79.2183, 1451),
    ("gopeshwar", "Gopeshwar", "town", 30.4087, 79.3210, 1550),
    ("joshimath", "Joshimath", "town", 30.5506, 79.5660, 1875),
    # 4 Villages
    ("janki_chatti", "Janki Chatti", "village", 30.9850, 78.4500, 2650),
    ("harsil", "Harsil", "village", 31.0383, 78.7429, 2620),
    ("sonprayag", "Sonprayag", "village", 30.6311, 79.0001, 1829),
    ("gaurikund", "Gaurikund", "village", 30.6529, 79.0260, 1982),
    # 4 Pilgrimage sites
    ("yamunotri", "Yamunotri", "pilgrimage", 31.0140, 78.4600, 3293),
    ("gangotri", "Gangotri", "pilgrimage", 30.9947, 78.9398, 3100),
    ("kedarnath", "Kedarnath", "pilgrimage", 30.7346, 79.0669, 3583),
    ("badrinath", "Badrinath", "pilgrimage", 30.7433, 79.4938, 3133),
    # 6 Hospitals
    ("hosp_dehradun", "Doon Hospital", "hospital", 30.3205, 78.0400, 645),
    ("hosp_rishikesh", "AIIMS Rishikesh", "hospital", 30.0810, 78.2850, 365),
    ("hosp_uttarkashi", "District Hospital Uttarkashi", "hospital", 30.7290, 78.4410, 1160),
    ("hosp_srinagar", "Base Hospital Srinagar", "hospital", 30.2250, 78.7890, 565),
    ("hosp_rudraprayag", "District Hospital Rudraprayag", "hospital", 30.2880, 78.9850, 900),
    ("hosp_joshimath", "CHC Joshimath", "hospital", 30.5540, 79.5690, 1880),
]

# 30 Roads: 13 NH, 9 SH, 2 Trek paths, 6 Hospital links (Total ~1158 km)
# (id, u, v, distance_km, time_min, traffic, hazard, accessibility, road_type, blocked)
SEED_EDGES = [
    # 13 National Highways (NH)
    ("e1", "haridwar", "rishikesh", 25.0, 45.0, 0.45, 0.10, 0.10, "NH", 0),
    ("e2", "haridwar", "dehradun", 54.0, 80.0, 0.40, 0.12, 0.10, "NH", 0),
    ("e3", "rishikesh", "dehradun", 45.0, 70.0, 0.35, 0.15, 0.12, "NH", 0),
    ("e4", "rishikesh", "devprayag", 74.0, 130.0, 0.30, 0.35, 0.25, "NH", 0),
    ("e5", "devprayag", "srinagar", 35.0, 65.0, 0.25, 0.38, 0.25, "NH", 0),
    ("e6", "srinagar", "rudraprayag", 34.0, 60.0, 0.30, 0.42, 0.28, "NH", 0),
    ("e7", "rudraprayag", "karnaprayag", 32.0, 60.0, 0.25, 0.50, 0.30, "NH", 0),
    ("e8", "karnaprayag", "gopeshwar", 40.0, 85.0, 0.20, 0.48, 0.35, "NH", 0),
    ("e9", "gopeshwar", "joshimath", 58.0, 120.0, 0.22, 0.62, 0.45, "NH", 0),
    ("e10", "joshimath", "badrinath", 44.0, 110.0, 0.35, 0.78, 0.60, "NH", 0),
    ("e11", "rudraprayag", "guptkashi", 45.0, 100.0, 0.30, 0.45, 0.38, "NH", 0),
    ("e12", "uttarkashi", "harsil", 75.0, 160.0, 0.18, 0.55, 0.48, "NH", 0),
    ("e13", "harsil", "gangotri", 25.0, 60.0, 0.25, 0.65, 0.55, "NH", 0),
    # 9 State Highways (SH)
    ("e14", "dehradun", "mussoorie", 34.0, 75.0, 0.55, 0.30, 0.25, "SH", 0),
    ("e15", "mussoorie", "barkot", 88.0, 180.0, 0.20, 0.42, 0.40, "SH", 0),
    ("e16", "barkot", "janki_chatti", 45.0, 105.0, 0.25, 0.52, 0.48, "SH", 0),
    ("e17", "dehradun", "new_tehri", 104.0, 210.0, 0.25, 0.32, 0.30, "SH", 0),
    ("e18", "rishikesh", "new_tehri", 76.0, 150.0, 0.28, 0.36, 0.32, "SH", 0),
    ("e19", "new_tehri", "uttarkashi", 98.0, 200.0, 0.20, 0.44, 0.38, "SH", 0),
    ("e20", "uttarkashi", "barkot", 80.0, 165.0, 0.18, 0.46, 0.42, "SH", 0),
    ("e21", "guptkashi", "sonprayag", 30.0, 75.0, 0.40, 0.58, 0.50, "SH", 0),
    ("e22", "sonprayag", "gaurikund", 5.0, 20.0, 0.60, 0.68, 0.65, "SH", 0),
    # 2 Trek Paths
    ("e23", "janki_chatti", "yamunotri", 6.0, 150.0, 0.30, 0.72, 0.85, "trek", 0),
    ("e24", "gaurikund", "kedarnath", 16.0, 360.0, 0.45, 0.82, 0.90, "trek", 0),
    # 6 Hospital Links
    ("e25", "dehradun", "hosp_dehradun", 2.0, 8.0, 0.30, 0.05, 0.05, "hospital_link", 0),
    ("e26", "rishikesh", "hosp_rishikesh", 3.0, 10.0, 0.25, 0.05, 0.05, "hospital_link", 0),
    ("e27", "uttarkashi", "hosp_uttarkashi", 1.5, 6.0, 0.15, 0.08, 0.08, "hospital_link", 0),
    ("e28", "srinagar", "hosp_srinagar", 2.0, 7.0, 0.20, 0.08, 0.08, "hospital_link", 0),
    ("e29", "rudraprayag", "hosp_rudraprayag", 1.5, 6.0, 0.15, 0.10, 0.10, "hospital_link", 0),
    ("e30", "joshimath", "hosp_joshimath", 1.0, 5.0, 0.10, 0.12, 0.12, "hospital_link", 0),
]

# In-memory weather cache: node_id -> {"rain": float, "snow": float, "wind": float, "score": float}
WEATHER_STATE = {
    "active": False,
    "updated_at": None,
    "nodes": {}
}

# ==========================================
# Database Helpers
# ==========================================
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db(force_reset=False):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS nodes (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('city','town','village','pilgrimage','hospital')),
            lat REAL NOT NULL,
            lon REAL NOT NULL,
            elevation REAL NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS edges (
            id TEXT PRIMARY KEY,
            u TEXT NOT NULL,
            v TEXT NOT NULL,
            distance REAL NOT NULL CHECK(distance > 0),
            time REAL NOT NULL CHECK(time > 0),
            traffic REAL NOT NULL CHECK(traffic >= 0 AND traffic <= 1),
            hazard REAL NOT NULL CHECK(hazard >= 0 AND hazard <= 1),
            accessibility REAL NOT NULL CHECK(accessibility >= 0 AND accessibility <= 1),
            road_type TEXT NOT NULL,
            blocked INTEGER NOT NULL DEFAULT 0 CHECK(blocked IN (0, 1)),
            FOREIGN KEY(u) REFERENCES nodes(id),
            FOREIGN KEY(v) REFERENCES nodes(id)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            place_id TEXT NOT NULL,
            message TEXT NOT NULL,
            severity INTEGER NOT NULL CHECK(severity >= 1 AND severity <= 5),
            created_at TEXT NOT NULL,
            FOREIGN KEY(place_id) REFERENCES nodes(id)
        )
    """)

    if force_reset:
        cur.execute("DELETE FROM alerts")
        cur.execute("DELETE FROM edges")
        cur.execute("DELETE FROM nodes")

    cur.execute("SELECT COUNT(*) FROM nodes")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO nodes (id, name, type, lat, lon, elevation) VALUES (?, ?, ?, ?, ?, ?)",
            SEED_NODES
        )
        cur.executemany(
            "INSERT INTO edges (id, u, v, distance, time, traffic, hazard, accessibility, road_type, blocked) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            SEED_EDGES
        )
        cur.execute(
            "INSERT INTO alerts (place_id, message, severity, created_at) VALUES (?, ?, ?, ?)",
            ("joshimath", "Minor rockfall reported near Helang; drive cautiously.", 3, datetime.utcnow().isoformat() + "Z")
        )
    conn.commit()
    conn.close()

init_db()

# ==========================================
# Graph & Algorithm Engine
# ==========================================
def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))

def load_graph():
    conn = get_db()
    nodes_rows = conn.execute("SELECT * FROM nodes").fetchall()
    edges_rows = conn.execute("SELECT * FROM edges").fetchall()
    conn.close()

    nodes = {r["id"]: dict(r) for r in nodes_rows}
    name_to_id = {r["name"].lower(): r["id"] for r in nodes_rows}
    adj = {nid: [] for nid in nodes}
    edges = []

    max_dist = max((r["distance"] for r in edges_rows), default=1.0)
    max_time = max((r["time"] for r in edges_rows), default=1.0)

    for r in edges_rows:
        e = dict(r)
        # Apply live weather adjustment
        w_u = WEATHER_STATE["nodes"].get(e["u"], {}).get("score", 0.0) if WEATHER_STATE["active"] else 0.0
        w_v = WEATHER_STATE["nodes"].get(e["v"], {}).get("score", 0.0) if WEATHER_STATE["active"] else 0.0
        weather_extra = 0.5 * max(w_u, w_v)
        e["weather_extra"] = round(weather_extra, 4)
        e["effective_hazard"] = round(min(1.0, e["hazard"] + weather_extra), 4)
        edges.append(e)
        adj[e["u"]].append((e["v"], e))
        adj[e["v"]].append((e["u"], e))

    return nodes, name_to_id, adj, edges, max_dist, max_time

def resolve_node(identifier, nodes, name_to_id):
    if not identifier or not isinstance(identifier, str):
        return None
    key = identifier.strip()
    if key in nodes:
        return key
    low = key.lower()
    if low in nodes:
        return low
    if low in name_to_id:
        return name_to_id[low]
    return None

def edge_cost(edge, weights, max_dist, max_time):
    d_norm = edge["distance"] / max_dist
    t_norm = edge["time"] / max_time
    h_eff = edge["effective_hazard"]
    c_val = edge["traffic"]
    a_val = edge["accessibility"]
    return (
        weights["distance"] * d_norm
        + weights["time"] * t_norm
        + weights["hazard"] * h_eff
        + weights["traffic"] * c_val
        + weights["accessibility"] * a_val
    )

def find_route(start_id, end_id, algorithm="dijkstra", weights=None):
    if weights is None:
        weights = {"distance": 0.30, "time": 0.25, "hazard": 0.25, "traffic": 0.10, "accessibility": 0.10}
    nodes, _, adj, _, max_dist, max_time = load_graph()

    heap = MinHeap()
    heap.push((0.0, 0.0, start_id))
    g_score = {start_id: 0.0}
    parent = {start_id: None}
    parent_edge = {start_id: None}
    visited = set()
    explored_count = 0

    end_node = nodes[end_id]

    while len(heap) > 0:
        f_curr, g_curr, u = heap.pop()
        if u in visited:
            continue
        visited.add(u)
        explored_count += 1

        if u == end_id:
            break

        for v, edge in adj[u]:
            if edge["blocked"]:
                continue
            if v in visited:
                continue
            cost = edge_cost(edge, weights, max_dist, max_time)
            tentative_g = g_curr + cost
            if tentative_g < g_score.get(v, float("inf")):
                g_score[v] = tentative_g
                parent[v] = u
                parent_edge[v] = edge
                if algorithm == "astar":
                    # Admissible heuristic: straight-line distance scaled by distance weight / max_dist
                    straight_km = haversine_km(nodes[v]["lat"], nodes[v]["lon"], end_node["lat"], end_node["lon"])
                    h = weights["distance"] * (straight_km / max_dist)
                    f_val = tentative_g + h
                else:
                    f_val = tentative_g
                heap.push((f_val, tentative_g, v))

    if end_id not in parent:
        return None

    path_ids = []
    path_edges = []
    curr = end_id
    while curr is not None:
        path_ids.append(curr)
        if parent_edge[curr] is not None:
            path_edges.append(parent_edge[curr])
        curr = parent[curr]
    path_ids.reverse()
    path_edges.reverse()

    total_dist = round(sum(e["distance"] for e in path_edges), 2)
    total_time = round(sum(e["time"] for e in path_edges), 1)
    total_cost = round(g_score[end_id], 4)

    return {
        "algorithm": algorithm,
        "path": [nodes[nid] for nid in path_ids],
        "path_ids": path_ids,
        "edges": path_edges,
        "total_distance_km": total_dist,
        "total_time_min": total_time,
        "total_cost": total_cost,
        "nodes_explored": explored_count,
    }

def find_nearest_hospitals(start_id, limit=2):
    nodes, _, adj, _, max_dist, max_time = load_graph()
    # Step 1: BFS to discover reachable hospitals & hop counts
    from collections import deque
    q = deque([(start_id, 0)])
    visited = {start_id}
    found = []

    while q:
        u, hops = q.popleft()
        if nodes[u]["type"] == "hospital":
            found.append((u, hops))
        for v, edge in adj[u]:
            if edge["blocked"]:
                continue
            if v not in visited:
                visited.add(v)
                q.append((v, hops + 1))

    # Step 2: Rank by Dijkstra real road cost
    results = []
    for hosp_id, hops in found:
        route = find_route(start_id, hosp_id, algorithm="dijkstra")
        if route:
            results.append({
                "hospital": nodes[hosp_id],
                "hops": hops,
                "distance_km": route["total_distance_km"],
                "time_min": route["total_time_min"],
                "cost": route["total_cost"],
                "path_ids": route["path_ids"],
                "path": route["path"],
            })
    results.sort(key=lambda x: x["cost"])
    return results[:limit]

# ==========================================
# Weather Score Calculation
# ==========================================
def compute_weather_score(rain_mm, snow_cm, wind_kmh):
    # Calibrated so 6mm rain + 30km/h wind => ~0.675 score => +0.3375 hazard (0.5 -> 0.8375)
    score = (rain_mm / 16.0) + (snow_cm / 5.0) + (wind_kmh / 100.0)
    return round(min(1.0, max(0.0, score)), 4)

def apply_weather_data(weather_map):
    WEATHER_STATE["active"] = True
    WEATHER_STATE["updated_at"] = datetime.utcnow().isoformat() + "Z"
    WEATHER_STATE["nodes"] = weather_map

# ==========================================
# 17 REST API Endpoints
# ==========================================

# 1. GET /
@app.route("/", methods=["GET"])
def index():
    return send_from_directory(app.static_folder, "index.html")

# 2. GET /api/health
@app.route("/api/health", methods=["GET"])
def api_health():
    return jsonify({"status": "ok", "service": "DevBhoomiRescue", "weather_active": WEATHER_STATE["active"]})

# 3. GET /api/places
@app.route("/api/places", methods=["GET"])
def api_places():
    ptype = request.args.get("type")
    nodes, _, _, _, _, _ = load_graph()
    res = list(nodes.values())
    if ptype:
        if ptype not in ("city", "town", "village", "pilgrimage", "hospital"):
            return jsonify({"error": "Invalid place type"}), 400
        res = [n for n in res if n["type"] == ptype]
    return jsonify({"count": len(res), "places": res})

# 4. GET /api/places/<identifier>
@app.route("/api/places/<identifier>", methods=["GET"])
def api_place_detail(identifier):
    nodes, name_to_id, _, _, _, _ = load_graph()
    nid = resolve_node(identifier, nodes, name_to_id)
    if not nid:
        return jsonify({"error": f"Place '{identifier}' not found"}), 404
    return jsonify(nodes[nid])

# 5. POST /api/route
@app.route("/api/route", methods=["POST"])
def api_route():
    data = request.get_json(silent=True) or {}
    nodes, name_to_id, _, _, _, _ = load_graph()
    src = resolve_node(data.get("from"), nodes, name_to_id)
    dst = resolve_node(data.get("to"), nodes, name_to_id)
    if not src or not dst:
        return jsonify({"error": "Unknown 'from' or 'to' place"}), 404
    algo = data.get("algorithm", "dijkstra").lower()
    if algo not in ("dijkstra", "astar"):
        return jsonify({"error": "Algorithm must be 'dijkstra' or 'astar'"}), 400

    weights = data.get("weights") or {"distance": 0.30, "time": 0.25, "hazard": 0.25, "traffic": 0.10, "accessibility": 0.10}
    for k in ("distance", "time", "hazard", "traffic", "accessibility"):
        val = weights.get(k)
        if not isinstance(val, (int, float)) or val < 0:
            return jsonify({"error": f"Invalid weight for '{k}'"}), 400

    result = find_route(src, dst, algorithm=algo, weights=weights)
    if not result:
        return jsonify({"error": "No open route available between these places"}), 404
    return jsonify(result)

# 6. POST /api/compare
@app.route("/api/compare", methods=["POST"])
def api_compare():
    data = request.get_json(silent=True) or {}
    nodes, name_to_id, _, _, _, _ = load_graph()
    src = resolve_node(data.get("from"), nodes, name_to_id)
    dst = resolve_node(data.get("to"), nodes, name_to_id)
    if not src or not dst:
        return jsonify({"error": "Unknown 'from' or 'to' place"}), 404
    weights = data.get("weights") or {"distance": 0.30, "time": 0.25, "hazard": 0.25, "traffic": 0.10, "accessibility": 0.10}
    d_res = find_route(src, dst, "dijkstra", weights)
    a_res = find_route(src, dst, "astar", weights)
    if not d_res or not a_res:
        return jsonify({"error": "No open route available"}), 404
    return jsonify({
        "dijkstra": d_res,
        "astar": a_res,
        "same_cost": abs(d_res["total_cost"] - a_res["total_cost"]) < 1e-6,
        "nodes_saved_by_astar": d_res["nodes_explored"] - a_res["nodes_explored"],
    })

# 7. GET /api/nearest
@app.route("/api/nearest", methods=["GET"])
def api_nearest():
    place = request.args.get("from") or request.args.get("place")
    limit = request.args.get("limit", 2, type=int)
    if not place:
        return jsonify({"error": "Missing 'from' query parameter"}), 400
    nodes, name_to_id, _, _, _, _ = load_graph()
    nid = resolve_node(place, nodes, name_to_id)
    if not nid:
        return jsonify({"error": f"Place '{place}' not found"}), 404
    hospitals = find_nearest_hospitals(nid, limit=max(1, min(6, limit)))
    return jsonify({"from": nodes[nid], "hospitals": hospitals})

# 8. GET /api/roads
@app.route("/api/roads", methods=["GET"])
def api_roads():
    _, _, _, edges, _, _ = load_graph()
    return jsonify({"count": len(edges), "roads": edges})

# 9. POST /api/roads/update
@app.route("/api/roads/update", methods=["POST"])
def api_roads_update():
    data = request.get_json(silent=True) or {}
    road_id = data.get("id")
    if not road_id:
        return jsonify({"error": "Missing road 'id'"}), 400

    conn = get_db()
    row = conn.execute("SELECT * FROM edges WHERE id = ?", (road_id,)).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": f"Road '{road_id}' not found"}), 404

    hazard = data.get("hazard", row["hazard"])
    traffic = data.get("traffic", row["traffic"])
    blocked = data.get("blocked", row["blocked"])

    if not isinstance(hazard, (int, float)) or not (0 <= hazard <= 1):
        conn.close()
        return jsonify({"error": "hazard must be between 0 and 1"}), 400
    if not isinstance(traffic, (int, float)) or not (0 <= traffic <= 1):
        conn.close()
        return jsonify({"error": "traffic must be between 0 and 1"}), 400
    if blocked not in (0, 1, True, False):
        conn.close()
        return jsonify({"error": "blocked must be boolean or 0/1"}), 400

    conn.execute(
        "UPDATE edges SET hazard = ?, traffic = ?, blocked = ? WHERE id = ?",
        (float(hazard), float(traffic), int(bool(blocked)), road_id)
    )
    conn.commit()
    updated = dict(conn.execute("SELECT * FROM edges WHERE id = ?", (road_id,)).fetchone())
    conn.close()
    return jsonify({"message": "Road updated", "road": updated})

# 10. POST /api/alerts
@app.route("/api/alerts", methods=["POST"])
def api_alerts_add():
    data = request.get_json(silent=True) or {}
    nodes, name_to_id, _, _, _, _ = load_graph()
    pid = resolve_node(data.get("place_id") or data.get("place"), nodes, name_to_id)
    if not pid:
        return jsonify({"error": "Unknown place"}), 404
    msg = (data.get("message") or "").strip()
    if not msg:
        return jsonify({"error": "Alert message is required"}), 400
    sev = data.get("severity")
    if not isinstance(sev, int) or not (1 <= sev <= 5):
        return jsonify({"error": "Severity must be an integer between 1 and 5"}), 400

    safe_msg = html.escape(msg)
    created = datetime.utcnow().isoformat() + "Z"
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO alerts (place_id, message, severity, created_at) VALUES (?, ?, ?, ?)",
        (pid, safe_msg, sev, created)
    )
    alert_id = cur.lastrowid
    conn.commit()
    conn.close()
    return jsonify({"id": alert_id, "place_id": pid, "place_name": nodes[pid]["name"], "message": safe_msg, "severity": sev, "created_at": created}), 201

# 11. GET /api/alerts (Priority Queue via custom MinHeap)
@app.route("/api/alerts", methods=["GET"])
def api_alerts_list():
    nodes, _, _, _, _, _ = load_graph()
    conn = get_db()
    rows = conn.execute("SELECT * FROM alerts").fetchall()
    conn.close()

    pq = MinHeap()
    for r in rows:
        # Negate severity so highest severity (5) pops first
        pq.push((-r["severity"], -r["id"], dict(r)))

    ordered = []
    while len(pq) > 0:
        _, _, item = pq.pop()
        item["place_name"] = nodes.get(item["place_id"], {}).get("name", item["place_id"])
        ordered.append(item)
    return jsonify({"count": len(ordered), "alerts": ordered})

# 12. POST /api/weather/refresh
@app.route("/api/weather/refresh", methods=["POST"])
def api_weather_refresh():
    data = request.get_json(silent=True) or {}
    nodes, _, _, _, _, _ = load_graph()

    # Optional sample data for testing/offline demos
    if "sample" in data and isinstance(data["sample"], dict):
        wmap = {}
        for nid in nodes:
            s = data["sample"].get(nid, {"rain": 0.0, "snow": 0.0, "wind": 0.0})
            rain = float(s.get("rain", 0.0))
            snow = float(s.get("snow", 0.0))
            wind = float(s.get("wind", 0.0))
            wmap[nid] = {"rain": rain, "snow": snow, "wind": wind, "score": compute_weather_score(rain, snow, wind)}
        apply_weather_data(wmap)
        return jsonify({"status": "sample_applied", "updated_at": WEATHER_STATE["updated_at"], "nodes": wmap})

    node_list = list(nodes.values())
    lats = ",".join(str(n["lat"]) for n in node_list)
    lons = ",".join(str(n["lon"]) for n in node_list)
    url = f"https://api.open-meteo.com/v1/forecast?latitude={lats}&longitude={lons}&current=rain,snowfall,wind_speed_10m"

    try:
        resp = requests.get(url, timeout=8)
        resp.raise_for_status()
        payload = resp.json()
        if not isinstance(payload, list):
            payload = [payload]
        wmap = {}
        for node, item in zip(node_list, payload):
            curr = item.get("current", {})
            rain = float(curr.get("rain", 0.0) or 0.0)
            snow = float(curr.get("snowfall", 0.0) or 0.0)
            wind = float(curr.get("wind_speed_10m", 0.0) or 0.0)
            wmap[node["id"]] = {"rain": rain, "snow": snow, "wind": wind, "score": compute_weather_score(rain, snow, wind)}
        apply_weather_data(wmap)
        return jsonify({"status": "live_applied", "updated_at": WEATHER_STATE["updated_at"], "nodes": wmap})
    except Exception as exc:
        return jsonify({"error": "Weather service unreachable. Roads keep normal hazard.", "details": str(exc)}), 503

# 13. GET /api/weather
@app.route("/api/weather", methods=["GET"])
def api_weather():
    return jsonify(WEATHER_STATE)

# 14. POST /api/weather/clear
@app.route("/api/weather/clear", methods=["POST"])
def api_weather_clear():
    WEATHER_STATE["active"] = False
    WEATHER_STATE["updated_at"] = None
    WEATHER_STATE["nodes"] = {}
    return jsonify({"status": "cleared"})

# 15. GET /api/locate
@app.route("/api/locate", methods=["GET"])
def api_locate():
    lat = request.args.get("lat", type=float)
    lon = request.args.get("lon", type=float)
    if lat is None or lon is None or not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
        return jsonify({"error": "Valid 'lat' and 'lon' parameters are required"}), 400
    nodes, _, _, _, _, _ = load_graph()
    best_node = None
    best_dist = float("inf")
    for n in nodes.values():
        d = haversine_km(lat, lon, n["lat"], n["lon"])
        if d < best_dist:
            best_dist = d
            best_node = n
    return jsonify({"nearest_place": best_node, "distance_km": round(best_dist, 2)})

# 16. GET /api/stats
@app.route("/api/stats", methods=["GET"])
def api_stats():
    nodes, _, _, edges, _, _ = load_graph()
    blocked = sum(1 for e in edges if e["blocked"])
    total_len = round(sum(e["distance"] for e in edges), 1)
    return jsonify({
        "places_count": len(nodes),
        "roads_count": len(edges),
        "blocked_roads": blocked,
        "total_length_km": total_len,
        "weather_active": WEATHER_STATE["active"]
    })

# 17. POST /api/reset
@app.route("/api/reset", methods=["POST"])
def api_reset():
    init_db(force_reset=True)
    WEATHER_STATE["active"] = False
    WEATHER_STATE["updated_at"] = None
    WEATHER_STATE["nodes"] = {}
    return jsonify({"status": "reset_complete"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)
