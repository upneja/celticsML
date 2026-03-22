from utils.garbage_time import is_garbage_time

def test_blowout_q4_is_garbage_time():
    assert is_garbage_time(period=4, seconds_remaining=600, margin=30, combined_starters=1)

def test_close_game_q4_not_garbage_time():
    assert not is_garbage_time(period=4, seconds_remaining=180, margin=5, combined_starters=4)

def test_q3_never_garbage_time():
    assert not is_garbage_time(period=3, seconds_remaining=300, margin=40, combined_starters=0)

def test_margin_threshold_boundary():
    assert is_garbage_time(period=4, seconds_remaining=480, margin=20, combined_starters=1)
    assert not is_garbage_time(period=4, seconds_remaining=480, margin=19, combined_starters=1)

def test_too_many_starters_not_garbage():
    assert not is_garbage_time(period=4, seconds_remaining=300, margin=30, combined_starters=3)
