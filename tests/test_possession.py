from utils.possession import classify_play_type

def test_transition_short_possession():
    result = classify_play_type(possession_seconds=4.0, start_type="LiveBallTurnover",
        action_description="Driving Layup Shot", has_assist=True, is_offensive_rebound=False)
    assert result == "Transition"

def test_postup_from_description():
    result = classify_play_type(possession_seconds=12.0, start_type="FieldGoalMade",
        action_description="Turnaround Hook Shot", has_assist=False, is_offensive_rebound=False)
    assert result == "Post-up"

def test_putback_after_oreb():
    result = classify_play_type(possession_seconds=3.0, start_type="OffensiveRebound",
        action_description="Putback Layup Shot", has_assist=False, is_offensive_rebound=True)
    assert result == "Cut/Putback"

def test_isolation_long_possession_no_assist():
    result = classify_play_type(possession_seconds=15.0, start_type="FieldGoalMade",
        action_description="Step Back Jump Shot", has_assist=False, is_offensive_rebound=False)
    assert result == "Isolation"

def test_spotup_catch_and_shoot_with_assist():
    result = classify_play_type(possession_seconds=10.0, start_type="FieldGoalMade",
        action_description="3PT Jump Shot", has_assist=True, is_offensive_rebound=False)
    assert result == "Spot-up"

def test_unclassifiable_returns_other():
    result = classify_play_type(possession_seconds=10.0, start_type="FieldGoalMade",
        action_description="Driving Floating Jump Shot", has_assist=True, is_offensive_rebound=False)
    assert result == "Other"
