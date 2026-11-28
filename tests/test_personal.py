"""Compare yourself: answers are compared with the dataset and never added to it."""
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.analysis import (
    DATA_PATH, load_data, prepare_data, validate_profile, hours_band_bounds, percentile_rank,
    peer_group, personal_comparison, burnout_for_dependency, use_case_outcomes,
)

ROOT = Path(__file__).resolve().parents[1]
PROFILE = {"Major_Category": "Arts", "Year_of_Study": "Senior", "Primary_Use_Case": "Ideation",
           "Weekly_GenAI_Hours": 12.0, "Pre_Semester_GPA": 3.0, "Post_Semester_GPA": 3.4,
           "Perceived_AI_Dependency": 9, "Self_Burnout": "High"}


@pytest.mark.parametrize("hours,band", [(0, (0, 5)), (4.99, (0, 5)), (5, (5, 10)), (39.5, (35, 40)), (40, (35, 40))])
def test_hours_band_edges(hours, band):
    assert hours_band_bounds(hours) == band


@pytest.mark.parametrize("hours", [-0.1, 40.1])
def test_hours_outside_range_rejected(hours):
    with pytest.raises(ValueError):
        hours_band_bounds(hours)


def test_percentile_counts_ties_as_half_and_empty_is_undefined():
    assert percentile_rank([1, 2, 3, 4], 3) == pytest.approx(62.5)
    assert percentile_rank([1, 2, 3], 10) == 100
    assert np.isnan(percentile_rank([], 1))


@pytest.mark.parametrize("field,value", [("Post_Semester_GPA", 4.2), ("Weekly_GenAI_Hours", float("nan")),
                                          ("Perceived_AI_Dependency", 0), ("Major_Category", "Law"),
                                          ("Self_Burnout", "Severe")])
def test_invalid_profile_rejected(field, value):
    with pytest.raises(ValueError):
        validate_profile({**PROFILE, field: value})


def test_peer_group_uses_hours_band_and_matches():
    data = prepare_data(load_data())
    peers = peer_group(data, PROFILE)
    assert peers.Weekly_GenAI_Hours.between(10, 15, inclusive="left").all()
    assert len(peers) == data.Weekly_GenAI_Hours.between(10, 15, inclusive="left").sum()
    matched = peer_group(data, PROFILE, ["Major", "Year of study"])
    assert set(matched.Major_Category) == {"Arts"} and set(matched.Year_of_Study) == {"Senior"}
    top = peer_group(data, {**PROFILE, "Weekly_GenAI_Hours": 40.0})
    assert top.Weekly_GenAI_Hours.max() == 40 and top.Weekly_GenAI_Hours.min() >= 35


def test_personal_comparison_and_empty_peers():
    data = prepare_data(load_data())
    table = personal_comparison(peer_group(data, PROFILE), PROFILE).set_index("Measure")
    assert table.loc["GPA change (points)", "You"] == pytest.approx(0.4)
    empty = personal_comparison(data.iloc[0:0], PROFILE)
    assert empty["Peer average"].isna().all() and empty["Your percentile among peers"].isna().all()


def test_burnout_for_dependency_sums_to_group():
    data = prepare_data(load_data())
    table = burnout_for_dependency(data, 9)
    assert table.Count.sum() == data.Perceived_AI_Dependency.eq(9).sum() == table["Group size"].iloc[0]
    assert table.Percent.sum() == pytest.approx(100)


def test_compare_yourself_view_never_changes_dataset():
    before = hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    app.radio(key="view_mode").set_value("Compare yourself").run()
    assert not app.exception
    app.selectbox(key="me_major").select("Arts").run()
    app.number_input(key="me_hours").set_value(32.0)
    app.number_input(key="me_pre").set_value(3.1)
    app.number_input(key="me_post").set_value(3.0)
    app.slider(key="me_dependency").set_value(9)
    app.button[0].click().run()  # form submit
    assert not app.exception
    labels = [m.label for m in app.metric]
    assert labels == ["Your AI use", "Your GPA change", "Your AI dependency", "Peers' skill retention"]
    assert app.metric[1].value == "-0.10"
    assert any("30–35 hours" in c.value for c in app.caption)
    # Narrow to same major; results stay valid.
    app.pills(key="me_match").set_value(["Major"]).run()
    assert not app.exception
    assert any("same major" in c.value for c in app.caption)
    # Answers persist across views, then clear.
    app.radio(key="view_mode").set_value("Explore a selection").run()
    assert app.metric[0].value == "50,000"
    app.radio(key="view_mode").set_value("Compare yourself").run()
    assert app.metric[1].value == "-0.10"
    app.button(key="clear_profile").click().run()
    assert not app.exception and len(app.metric) == 0
    assert hashlib.sha256(DATA_PATH.read_bytes()).hexdigest() == before


def test_use_case_outcomes_cover_peer_group_sorted_by_retention():
    data = prepare_data(load_data())
    peers = peer_group(data, PROFILE)
    table = use_case_outcomes(peers)
    assert table.n.sum() == len(peers)
    assert table.retention.is_monotonic_decreasing
    row = table.set_index("Primary_Use_Case").loc["Ideation"]
    ideation = peers[peers.Primary_Use_Case.eq("Ideation")]
    assert row.retention == pytest.approx(ideation.Skill_Retention_Score.mean())
    assert row.gpa_change == pytest.approx(ideation.GPA_Change.mean())


def _submitted_profile_app():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    app.radio(key="view_mode").set_value("Compare yourself").run()
    app.selectbox(key="me_use").select("Direct_Answer_Generation")
    app.button[0].click().run()
    return app


def test_use_case_section_ignores_use_case_match():
    app = _submitted_profile_app()
    assert not app.exception
    assert any("What students like you do differently" in m.value for m in app.markdown)
    assert any("above students who use it for direct answer generation like you" in c.value for c in app.caption)
    # Matching on use case still compares all five use cases.
    app.pills(key="me_match").set_value(["AI use case"]).run()
    assert not app.exception
    assert any("grouped by what they mainly use AI for" in c.value for c in app.caption)
    assert not any("Too few students" in i.value for i in app.info)

