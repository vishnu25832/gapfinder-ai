
import pytest

from diagnostic_engine import (
    classify_proficiency,
    recommend_difficulty,
)


@pytest.mark.parametrize(
    "accuracy, expected",
    [
        (0, "Beginner"),
        (39.99, "Beginner"),
        (40, "Developing"),
        (69.99, "Developing"),
        (70, "Proficient"),
        (84.99, "Proficient"),
        (85, "Strong"),
        (100, "Strong"),
    ],
)
def test_classify_proficiency(accuracy, expected):
    assert classify_proficiency(accuracy) == expected


@pytest.mark.parametrize(
    "accuracy, expected",
    [
        (0, "easy"),
        (39.99, "easy"),
        (40, "medium"),
        (69.99, "medium"),
        (70, "medium"),
        (84.99, "medium"),
        (85, "hard"),
        (100, "hard"),
    ],
)
def test_recommend_difficulty(accuracy, expected):
    assert recommend_difficulty(accuracy) == expected
