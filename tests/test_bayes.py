from utils.bayes import shrink_rate

def test_shrink_rate_small_sample_pulls_toward_prior():
    result = shrink_rate(makes=2, attempts=5, alpha=73.2, beta=137.3)
    assert 0.34 < result < 0.40

def test_shrink_rate_large_sample_stays_near_observed():
    result = shrink_rate(makes=100, attempts=250, alpha=73.2, beta=137.3)
    assert 0.36 < result < 0.42

def test_shrink_rate_zero_attempts_returns_prior_mean():
    result = shrink_rate(makes=0, attempts=0, alpha=73.2, beta=137.3)
    assert abs(result - 73.2 / (73.2 + 137.3)) < 0.001
