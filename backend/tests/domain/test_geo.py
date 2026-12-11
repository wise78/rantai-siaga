import json

from app.domain.geo import GM_ORDER, DesaIndex, load_profiles, merge_samples


def square(kode, x0, y0, size=0.01):
    ring = [[x0, y0], [x0 + size, y0], [x0 + size, y0 + size], [x0, y0 + size], [x0, y0]]
    return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]},
            "properties": {"kode": kode, "nama": kode, "kecamatan": "K", "kabupaten": "B",
                           "area": "banyumas", "centroid": [y0 + size / 2, x0 + size / 2]}}


def write(tmp_path, features):
    path = tmp_path / "d.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
    return path


def test_containing_point_returns_kode(tmp_path):
    idx = DesaIndex.load([write(tmp_path, [square("A", 109.0, -7.4), square("B", 109.01, -7.4)])])
    assert idx.containing(-7.395, 109.005) == "A"
    assert idx.containing(-7.395, 109.015) == "B"
    assert idx.containing(-7.0, 110.0) is None
    assert idx.get("A")["nama"] == "A"


def test_neighbors_symmetric(tmp_path):
    idx = DesaIndex.load([write(tmp_path, [square("A", 109.0, -7.4), square("B", 109.01, -7.4),
                                            square("C", 109.05, -7.4)])])
    assert idx.neighbors("A") == ["B"]
    assert idx.neighbors("B") == ["A"]
    assert idx.neighbors("C") == []


def test_profile_merge_takes_max_indga_and_max_gm():
    samples = [
        {"volcano": {"namobj": "MERAPI", "indga": 2}, "ground_movement": {"unsur": "Rendah"},
         "earthquake": {"kelas": "Kawasan Rawan Bencana Gempabumi Rendah"}},
        {"volcano": {"namobj": "MERAPI", "indga": 3}, "ground_movement": {"unsur": "Tinggi"},
         "earthquake": {"kelas": "Kawasan Rawan Bencana Gempabumi Menengah"}},
        {"volcano": None, "ground_movement": None, "earthquake": None},
    ]
    merged = merge_samples(samples)
    assert merged["krb"] == {"MERAPI": 3}
    assert merged["krb_by_sample"] == [{"MERAPI": 2}, {"MERAPI": 3}, {}]
    assert merged["gm_max"] == "Tinggi"
    assert merged["eq_class"] == "Kawasan Rawan Bencana Gempabumi Menengah"
    assert GM_ORDER.index("Menengah") < GM_ORDER.index("Tinggi")


def test_load_profiles(tmp_path):
    path = tmp_path / "p.json"
    path.write_text(json.dumps({"A": {"krb": {}, "gm_max": None}}), encoding="utf-8")
    assert load_profiles(path)["A"]["gm_max"] is None


def test_sample_points_inside_polygon_and_deterministic():
    from shapely.geometry import Point, shape

    from app.domain.geo import sample_points

    feature = square("33.02.01.2001", 109.0, -7.4, size=0.02)
    pts = sample_points(feature["geometry"], "33.02.01.2001", volcano=(-7.242, 109.208), interior=3)
    assert len(pts) == 5
    geom = shape(feature["geometry"])
    assert all(geom.covers(Point(lng, lat)) for lat, lng in pts)
    assert pts == sample_points(feature["geometry"], "33.02.01.2001", volcano=(-7.242, 109.208), interior=3)
    # second point is the vertex nearest the volcano (NE corner), pulled slightly inwards
    lat, lng = pts[1]
    assert abs(lat - (-7.38)) < 0.001 and abs(lng - 109.02) < 0.001
