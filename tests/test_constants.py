from utils.constants import CELTICS_TEAM_ID, TEAM_IDS, TEAM_ID_TO_ABBREV

def test_celtics_team_id():
    assert CELTICS_TEAM_ID == 1610612738

def test_team_ids_count():
    assert len(TEAM_IDS) == 30

def test_reverse_lookup():
    assert TEAM_ID_TO_ABBREV[1610612738] == "BOS"
