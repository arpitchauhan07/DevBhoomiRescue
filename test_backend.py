import unittest
from app import app, MinHeap, init_db

class TestDevBhoomiBackend(unittest.TestCase):
    def setUp(self):
        init_db(force_reset=True)
        self.client = app.test_client()

    def test_01_min_heap_order(self):
        h = MinHeap()
        for x in [5, 1, 3, 2, 4]:
            h.push(x)
        out = [h.pop() for _ in range(5)]
        self.assertEqual(out, [1, 2, 3, 4, 5])

    def test_02_health(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)

    def test_03_places_count(self):
        r = self.client.get("/api/places")
        self.assertEqual(r.get_json()["count"], 28)

    def test_04_roads_count(self):
        r = self.client.get("/api/roads")
        self.assertEqual(r.get_json()["count"], 30)

    def test_05_dehradun_to_yamunotri_173km(self):
        r = self.client.post("/api/route", json={"from": "dehradun", "to": "yamunotri", "algorithm": "dijkstra"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["total_distance_km"], 173.0)

    def test_06_block_mussoorie_barkot_reroute_333km(self):
        self.client.post("/api/roads/update", json={"id": "e15", "blocked": True})
        r = self.client.post("/api/route", json={"from": "dehradun", "to": "yamunotri", "algorithm": "dijkstra"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["total_distance_km"], 333.0)

    def test_07_compare_dijkstra_astar(self):
        r = self.client.post("/api/compare", json={"from": "haridwar", "to": "gangotri"})
        self.assertEqual(r.status_code, 200)
        d = r.get_json()
        self.assertTrue(d["same_cost"])
        self.assertLessEqual(d["astar"]["nodes_explored"], d["dijkstra"]["nodes_explored"])

    def test_08_nearest_hospital_badrinath(self):
        r = self.client.get("/api/nearest?from=badrinath")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["hospitals"][0]["hospital"]["name"], "CHC Joshimath")

    def test_09_alerts_priority(self):
        self.client.post("/api/alerts", json={"place_id": "dehradun", "message": "Low alert", "severity": 2})
        self.client.post("/api/alerts", json={"place_id": "kedarnath", "message": "Critical landslide", "severity": 5})
        r = self.client.get("/api/alerts")
        alerts = r.get_json()["alerts"]
        self.assertEqual(alerts[0]["severity"], 5)

    def test_10_invalid_inputs(self):
        self.assertEqual(self.client.get("/api/places/unknown_place").status_code, 404)
        self.assertEqual(self.client.post("/api/roads/update", json={"id": "e1", "hazard": 5.0}).status_code, 400)

    def test_11_sample_weather_and_locate(self):
        r = self.client.post("/api/weather/refresh", json={"sample": {"rudraprayag": {"rain": 6, "snow": 0, "wind": 30}}})
        self.assertEqual(r.status_code, 200)
        roads = self.client.get("/api/roads").get_json()["roads"]
        e7 = next(x for x in roads if x["id"] == "e7")
        self.assertAlmostEqual(e7["effective_hazard"], 0.8375, places=3)
        loc = self.client.get("/api/locate?lat=30.3165&lon=78.0322").get_json()
        self.assertEqual(loc["nearest_place"]["id"], "dehradun")

if __name__ == "__main__":
    unittest.main()
