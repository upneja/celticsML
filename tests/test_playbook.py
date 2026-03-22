from analysis.playbook import (
    compute_shot_zone_distribution,
    compute_play_type_profile,
    compute_ato_tendencies,
    compute_quarter_opener_tendencies,
    compute_shannon_entropy,
    build_opponent_playbook,
)

def test_shot_zone_distribution_sums_to_one():
    shots = [
        {"SHOT_ZONE_BASIC": "Restricted Area", "SHOT_MADE_FLAG": 1},
        {"SHOT_ZONE_BASIC": "Restricted Area", "SHOT_MADE_FLAG": 0},
        {"SHOT_ZONE_BASIC": "Mid-Range", "SHOT_MADE_FLAG": 1},
        {"SHOT_ZONE_BASIC": "Above the Break 3", "SHOT_MADE_FLAG": 0},
        {"SHOT_ZONE_BASIC": "Above the Break 3", "SHOT_MADE_FLAG": 1},
    ]
    dist = compute_shot_zone_distribution(shots)
    total = sum(dist[zone]["frequency"] for zone in dist)
    assert abs(total - 1.0) < 0.001

def test_shot_zone_distribution_accuracy():
    shots = [
        {"SHOT_ZONE_BASIC": "Mid-Range", "SHOT_MADE_FLAG": 1},
        {"SHOT_ZONE_BASIC": "Mid-Range", "SHOT_MADE_FLAG": 0},
        {"SHOT_ZONE_BASIC": "Mid-Range", "SHOT_MADE_FLAG": 1},
    ]
    dist = compute_shot_zone_distribution(shots)
    assert dist["Mid-Range"]["frequency"] == 1.0
    assert abs(dist["Mid-Range"]["fg_pct"] - 0.667) < 0.01

def test_shannon_entropy_uniform():
    dist = {"a": 0.25, "b": 0.25, "c": 0.25, "d": 0.25}
    e = compute_shannon_entropy(dist)
    assert abs(e - 2.0) < 0.001  # log2(4) = 2

def test_shannon_entropy_certain():
    dist = {"a": 1.0}
    e = compute_shannon_entropy(dist)
    assert abs(e - 0.0) < 0.001

def test_ato_tendencies_identifies_post_timeout():
    pbp = [
        {"actionType": "timeout", "period": 4, "clock": "PT05M00.00S", "teamTricode": "NYK",
         "description": "Full Timeout", "shotResult": "", "personId": 0},
        {"actionType": "2pt", "period": 4, "clock": "PT04M45.00S", "teamTricode": "NYK",
         "description": "Driving Layup Shot", "shotResult": "Made", "personId": 12345,
         "playerName": "Brunson"},
    ]
    result = compute_ato_tendencies(pbp, "NYK")
    assert len(result) >= 1
    assert result[0]["shot_result"] == "Made"

def test_build_opponent_playbook_has_all_keys():
    synergy = [{"PLAY_TYPE": "Isolation", "POSS_PCT": 0.08, "PPP": 0.95, "EFG_PCT": 0.45, "POSS": 200}]
    shots = [{"SHOT_ZONE_BASIC": "Mid-Range", "SHOT_MADE_FLAG": 1}]
    pbp = []
    result = build_opponent_playbook(synergy, shots, pbp, "NYK")
    assert "play_types" in result
    assert "shot_zones" in result
    assert "play_type_entropy" in result
    assert "ato_tendencies" in result
    assert "quarter_openers" in result
    assert result["team"] == "NYK"
