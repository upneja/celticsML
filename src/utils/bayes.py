"""Empirical Bayes shrinkage for small-sample basketball statistics."""

from utils.constants import BAYES_PRIORS


def shrink_rate(makes: int, attempts: int, alpha: float, beta: float) -> float:
    """Beta-binomial shrinkage estimate."""
    return (makes + alpha) / (attempts + alpha + beta)


def shrink_3pt(makes: int, attempts: int) -> float:
    p = BAYES_PRIORS["3P%"]
    return shrink_rate(makes, attempts, p["alpha"], p["beta"])


def shrink_2pt(makes: int, attempts: int) -> float:
    p = BAYES_PRIORS["2P%"]
    return shrink_rate(makes, attempts, p["alpha"], p["beta"])


def shrink_ft(makes: int, attempts: int) -> float:
    p = BAYES_PRIORS["FT%"]
    return shrink_rate(makes, attempts, p["alpha"], p["beta"])
