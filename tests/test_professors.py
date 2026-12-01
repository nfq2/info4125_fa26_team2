import pandas as pd

from src.professors import strongest_retention_bands


def records(bands):
    return pd.DataFrame([
        {"Weekly_GenAI_Hours": hours, "Skill_Retention_Score": score, "GPA_Change": 0.2}
        for hours, score, count in bands
        for _ in range(count)
    ])


def test_suggestion_excludes_small_bands_and_reports_supporting_results():
    result = strongest_retention_bands(records([(2, 70, 30), (7, 80, 40), (12, 100, 29)]))
    assert result["Hours band"].tolist() == ["5–<10"]
    assert result.iloc[0]["n"] == 40
    assert result.iloc[0]["mean"] == 80
    assert abs(result.iloc[0].gpa_change - 0.2) < 1e-10


def test_suggestion_requires_comparison_and_preserves_ties():
    assert strongest_retention_bands(records([(2, 70, 30), (7, 80, 29)])).empty
    result = strongest_retention_bands(records([(2, 80, 30), (7, 80, 30)]))
    assert result["Hours band"].tolist() == ["0–<5", "5–<10"]
