"""Tests for the NBADataClient cache layer."""

import json
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

from data.ingest import NBADataClient


def test_cache_hit_returns_cached_data(tmp_path):
    """When cached data exists, don't call the API."""
    client = NBADataClient(data_dir=tmp_path)
    cache_path = tmp_path / "games" / "0022500001" / "box_score.json"
    cache_path.parent.mkdir(parents=True)
    cache_path.write_text(json.dumps({"cached": True}))
    result = client.get_box_score("0022500001")
    assert result == {"cached": True}


def test_cache_miss_calls_api(tmp_path):
    """When no cache exists, call the API and save result."""
    client = NBADataClient(data_dir=tmp_path)
    mock_data = {"GAME_ID": "0022500001", "stats": [1, 2, 3]}
    with patch.object(client, "_fetch_box_score", return_value=mock_data):
        result = client.get_box_score("0022500001")
    assert result == mock_data
    cache_path = tmp_path / "games" / "0022500001" / "box_score.json"
    assert cache_path.exists()
    assert json.loads(cache_path.read_text()) == mock_data


def test_get_shot_chart_returns_dataframe_shape(tmp_path):
    """Shot chart should return list of shot dicts with required keys."""
    client = NBADataClient(data_dir=tmp_path)
    mock_shots = [
        {"LOC_X": 10, "LOC_Y": 20, "SHOT_ZONE_BASIC": "Mid-Range",
         "SHOT_MADE_FLAG": 1, "SHOT_TYPE": "2PT Field Goal"}
    ]
    with patch.object(client, "_fetch_shot_chart", return_value=mock_shots):
        result = client.get_shot_chart("0022500001")
    assert len(result) == 1
    assert "LOC_X" in result[0]
    assert "SHOT_ZONE_BASIC" in result[0]


def test_cache_hit_does_not_call_fetch(tmp_path):
    """Verify _fetch_box_score is never called when cache exists."""
    client = NBADataClient(data_dir=tmp_path)
    cache_path = tmp_path / "games" / "0022500999" / "box_score.json"
    cache_path.parent.mkdir(parents=True)
    cache_path.write_text(json.dumps({"from": "cache"}))
    with patch.object(client, "_fetch_box_score") as mock_fetch:
        result = client.get_box_score("0022500999")
    mock_fetch.assert_not_called()
    assert result == {"from": "cache"}


def test_cache_write_creates_directories(tmp_path):
    """_write_cache must create parent directories automatically."""
    client = NBADataClient(data_dir=tmp_path)
    client._write_cache({"key": "value"}, "a", "b", "c", "file.json")
    expected = tmp_path / "a" / "b" / "c" / "file.json"
    assert expected.exists()
    assert json.loads(expected.read_text()) == {"key": "value"}


def test_read_cache_returns_none_for_missing_file(tmp_path):
    """_read_cache returns None when the file does not exist."""
    client = NBADataClient(data_dir=tmp_path)
    result = client._read_cache("does", "not", "exist.json")
    assert result is None


def test_play_by_play_cache_hit(tmp_path):
    """get_play_by_play returns cached data without calling the API."""
    client = NBADataClient(data_dir=tmp_path)
    actions = [{"actionType": "2pt", "period": 1}]
    cache_path = tmp_path / "games" / "0022500001" / "play_by_play.json"
    cache_path.parent.mkdir(parents=True)
    cache_path.write_text(json.dumps(actions))
    with patch.object(client, "_fetch_play_by_play") as mock_fetch:
        result = client.get_play_by_play("0022500001")
    mock_fetch.assert_not_called()
    assert result == actions


def test_play_by_play_cache_miss_saves_result(tmp_path):
    """get_play_by_play calls API and writes cache on miss."""
    client = NBADataClient(data_dir=tmp_path)
    actions = [{"actionType": "3pt", "period": 2}]
    with patch.object(client, "_fetch_play_by_play", return_value=actions):
        result = client.get_play_by_play("0022500002")
    assert result == actions
    cache_path = tmp_path / "games" / "0022500002" / "play_by_play.json"
    assert cache_path.exists()
    assert json.loads(cache_path.read_text()) == actions


def test_shot_chart_cache_written_after_api_call(tmp_path):
    """get_shot_chart writes the fetched data to cache."""
    client = NBADataClient(data_dir=tmp_path)
    shots = [{"LOC_X": 5, "LOC_Y": 15, "SHOT_ZONE_BASIC": "Restricted Area",
               "SHOT_MADE_FLAG": 0, "SHOT_TYPE": "2PT Field Goal"}]
    with patch.object(client, "_fetch_shot_chart", return_value=shots):
        client.get_shot_chart("0022500003")
    cache_path = tmp_path / "games" / "0022500003" / "shot_chart.json"
    assert cache_path.exists()
    assert json.loads(cache_path.read_text()) == shots


def test_fetch_with_retry_succeeds_on_first_attempt(tmp_path):
    """_fetch_with_retry returns immediately when fetch_fn succeeds."""
    client = NBADataClient(data_dir=tmp_path)
    called = []

    def good_fetch():
        called.append(1)
        return {"ok": True}

    result = client._fetch_with_retry(good_fetch)
    assert result == {"ok": True}
    assert len(called) == 1


def test_fetch_with_retry_raises_after_all_retries(tmp_path):
    """_fetch_with_retry raises RuntimeError after exhausting retries."""
    import pytest
    client = NBADataClient(data_dir=tmp_path, delay=0)

    def always_fails():
        raise ValueError("boom")

    with pytest.raises(RuntimeError, match="All 3 attempts failed"):
        client._fetch_with_retry(always_fails, retries=3)
