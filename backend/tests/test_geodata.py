from app.geodata import min_distance_km, parse_boundary_rows, parse_names, row_to_feature

ROW = ("\t('33.02.01.2001','Cirahab',-7.473138798061465,109.03072780330322,"
       "'[[[-7.48,109.04],[-7.49,109.04],[-7.49,109.03],[-7.48,109.03],[-7.48,109.04]]]'),\n")


def test_parse_cahyadsn_row_swaps_lat_lng():
    rows = parse_boundary_rows(ROW)
    assert rows[0][:2] == ("33.02.01.2001", "Cirahab")
    feature = row_to_feature(rows[0], kecamatan="Lumbir", kabupaten="Kabupaten Banyumas", area="banyumas")
    assert feature["properties"] == {
        "kode": "33.02.01.2001", "nama": "Cirahab", "kecamatan": "Lumbir",
        "kabupaten": "Kabupaten Banyumas", "area": "banyumas",
        "centroid": [-7.473138798061465, 109.03072780330322],
    }
    first = feature["geometry"]["coordinates"][0][0]  # Polygon -> ring -> first point
    assert first == [109.04, -7.48]  # [lng, lat]


def test_parse_names():
    sql = "('33.02.01','Lumbir'),\n('34.04.17','Cangkringan'),"
    assert parse_names(sql) == {"33.02.01": "Lumbir", "34.04.17": "Cangkringan"}


def test_merapi_filter_20km():
    near = row_to_feature(parse_boundary_rows(
        "('34.04.17.2004','Kepuharjo',-7.609,110.451,'[[[-7.60,110.45],[-7.61,110.45],[-7.61,110.46],[-7.60,110.45]]]'),")[0],
        kecamatan="Cangkringan", kabupaten="Kabupaten Sleman", area="merapi")
    far = row_to_feature(parse_boundary_rows(
        "('34.04.01.2001','Jauh',-7.77,110.44,'[[[-7.765,110.44],[-7.77,110.44],[-7.77,110.45],[-7.765,110.44]]]'),")[0],
        kecamatan="X", kabupaten="Kabupaten Sleman", area="merapi")
    assert min_distance_km(near["geometry"], -7.542, 110.442) < 20
    assert min_distance_km(far["geometry"], -7.542, 110.442) > 20  # ~25 km south


def test_multipolygon_row_depth_four():
    row = ("('33.08.08.2005','Adikarto',-7.6,110.2,"
           "'[[[[-7.60,110.20],[-7.61,110.20],[-7.61,110.21],[-7.60,110.20]]],"
           "[[[-7.62,110.22],[-7.63,110.22],[-7.63,110.23],[-7.62,110.22]]]]'),")
    feature = row_to_feature(parse_boundary_rows(row)[0], kecamatan="K", kabupaten="B", area="merapi")
    assert feature["geometry"]["type"] == "MultiPolygon"
    assert feature["geometry"]["coordinates"][1][0][0] == [110.22, -7.62]


def test_resolve_pairs_exact_and_skips_unknown():
    from app.geodata import resolve_pairs

    lookup = {("33.08", "dukun", "krinjing"): "33.08.07.2001", ("33.08", "mertoyudan", "deyangan"): "33.08.10.2002"}
    spec = {"sumber_url": "https://x", "pasangan": [
        {"asal": ["33.08", "Dukun", "Krinjing"], "penerima": [["33.08", "Mertoyudan", "Deyangan"], ["33.08", "Salam", "Nope"]]},
        {"asal": ["33.08", "Dukun", "Hilang"], "penerima": [["33.08", "Mertoyudan", "Deyangan"]]},
    ]}
    pairs, unresolved = resolve_pairs(spec, lookup)
    assert pairs == [{"kode_asal": "33.08.07.2001", "kode_penerima": "33.08.10.2002", "sumber_url": "https://x"}]
    assert ["33.08", "Salam", "Nope"] in unresolved and ["33.08", "Dukun", "Hilang"] in unresolved
