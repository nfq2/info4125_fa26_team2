"""Streamlit view where a student compares their own answers with the dataset.

Answers stay in this browser session's state only. They are never written to disk,
sent anywhere, or added to the dataset, so every analysis still describes the source file.
"""
import streamlit as st

from src.analysis import (
    CATEGORIES, PROFILE_MATCHES, SELF_BURNOUT_OPTIONS, friendly,
    validate_profile, hours_band_bounds, percentile_rank, percentile_phrase, match_phrase, peer_group,
    personal_comparison, burnout_for_dependency, use_case_outcomes,
)
from src.charts import position_plot, self_burnout_plot, use_case_plot

DEFAULT_PROFILE = {
    "Major_Category": "STEM", "Year_of_Study": "Junior", "Primary_Use_Case": "Ideation",
    "Weekly_GenAI_Hours": 8.0, "Pre_Semester_GPA": 3.20, "Post_Semester_GPA": 3.30,
    "Perceived_AI_Dependency": 5, "Self_Burnout": None,
}
FORM_KEYS = ["me_major", "me_year", "me_use", "me_hours", "me_pre", "me_post", "me_dependency", "me_burnout", "me_match"]


def clear_profile():
    st.session_state.pop("my_profile", None)
    for key in FORM_KEYS:
        st.session_state.pop(key, None)


def _profile_form(start):
    """Collect answers in a form so the page reruns only when the visitor submits."""
    with st.form("profile_form"):
        left, right = st.columns(2)
        with left:
            st.markdown("**About you**")
            major = st.selectbox("Major", CATEGORIES["Major_Category"], key="me_major",
                                 index=CATEGORIES["Major_Category"].index(start["Major_Category"]))
            year = st.selectbox("Year of study", CATEGORIES["Year_of_Study"], key="me_year",
                                index=CATEGORIES["Year_of_Study"].index(start["Year_of_Study"]))
            use = st.selectbox("What do you use AI for most?", CATEGORIES["Primary_Use_Case"], key="me_use",
                               index=CATEGORIES["Primary_Use_Case"].index(start["Primary_Use_Case"]), format_func=friendly)
            hours = st.number_input("Hours per week you use AI for coursework", 0.0, 40.0,
                                    float(start["Weekly_GenAI_Hours"]), step=.5, format="%.1f", key="me_hours")
        with right:
            st.markdown("**Grades and wellbeing**")
            pre = st.number_input("GPA at the start of the semester", 0.0, 4.0, float(start["Pre_Semester_GPA"]),
                                  step=.01, format="%.2f", key="me_pre")
            post = st.number_input("GPA at the end of the semester (or your current estimate)", 0.0, 4.0,
                                   float(start["Post_Semester_GPA"]), step=.01, format="%.2f", key="me_post")
            dependency = st.slider("How dependent on AI do you feel for coursework? (1 = not at all, 10 = completely)",
                                   1, 10, int(start["Perceived_AI_Dependency"]), key="me_dependency")
            burnout = st.segmented_control("How burned out do you feel this semester? (optional)", SELF_BURNOUT_OPTIONS,
                                           default=start["Self_Burnout"], key="me_burnout")
        submitted = st.form_submit_button("Compare me", type="primary", icon=":material/person_search:")
    if not submitted:
        return None
    return {
        "Major_Category": major, "Year_of_Study": year, "Primary_Use_Case": use,
        "Weekly_GenAI_Hours": float(hours), "Pre_Semester_GPA": float(pre), "Post_Semester_GPA": float(post),
        "Perceived_AI_Dependency": int(dependency), "Self_Burnout": burnout,
    }


def render_personal(data):
    st.subheader("Compare yourself")
    st.write("Enter your own numbers to see where you fall among the students in this dataset.")
    st.info("Nothing you enter is saved or added to the dataset. Your answers are used only for this "
            "comparison and are cleared when you close the page.", icon=":material/lock:")

    submitted = _profile_form(st.session_state.get("my_profile") or DEFAULT_PROFILE)
    if submitted is not None:
        try:
            st.session_state["my_profile"] = validate_profile(submitted)
        except ValueError as exc:
            st.error(str(exc))
    profile = st.session_state.get("my_profile")
    if profile is None:
        st.caption("Fill in the form and select **Compare me** to see your results.")
        return

    st.divider()
    match = st.pills("Also match me with students who share my", list(PROFILE_MATCHES),
                     selection_mode="multi", default=[], key="me_match")
    peers = peer_group(data, profile, match)
    low, high = hours_band_bounds(profile["Weekly_GenAI_Hours"])
    who = "student who uses" if len(peers) == 1 else "students who use"
    st.caption(f"Your peers: {len(peers):,} {who} AI {low}–{high} hours a week{match_phrase(match)}.")

    hours = profile["Weekly_GenAI_Hours"]
    change = profile["Post_Semester_GPA"] - profile["Pre_Semester_GPA"]
    dependency = profile["Perceived_AI_Dependency"]
    hours_pct = percentile_rank(data.Weekly_GenAI_Hours, hours)

    if 0 < len(peers) < 30:
        st.warning("Fewer than 30 peers match. Comparisons with such a small group can be unstable.")
    # A 2x2 grid keeps each card's value and comparison readable on laptop screens.
    metrics = st.columns(2)
    hours_rank = percentile_phrase(hours_pct, "students")
    metrics[0].metric("Your AI use", f"{hours:g} h / week", hours_rank[0].upper() + hours_rank[1:],
                      delta_color="off", delta_arrow="off")
    if peers.empty:
        st.info("No students in the dataset match all of these choices. Remove a match above to widen your peer group.")
        return
    metrics += st.columns(2)
    metrics[1].metric("Your GPA change", f"{change:+.2f}", f"{change - peers.GPA_Change.mean():+.2f} vs peers",
                      help="End-of-semester GPA minus start-of-semester GPA.")
    metrics[2].metric("Your AI dependency", f"{dependency} / 10",
                      f"{dependency - peers.Perceived_AI_Dependency.mean():+.1f} vs peers", delta_color="inverse")
    metrics[3].metric("Peers' skill retention", f"{peers.Skill_Retention_Score.mean():.1f} / 100",
                      f"{peers.Skill_Retention_Score.mean() - data.Skill_Retention_Score.mean():+.1f} vs all students",
                      help="Average retention score of your peers. The dataset's retention test is not available to take here.")

    left, right = st.columns(2)
    with left:
        st.markdown("**Where your GPA change falls among your peers**")
        st.plotly_chart(position_plot(peers, "GPA_Change", change), width="stretch")
        gpa_rank = percentile_phrase(percentile_rank(peers.GPA_Change, change), "your peers", "higher", "lower")
        st.caption(f"Your GPA change is {gpa_rank}.")
        if profile["Pre_Semester_GPA"] >= 3.9:
            st.caption("Starting near 4.0 leaves little room for GPA to rise, so a small change is expected.")
    with right:
        table = burnout_for_dependency(data, dependency)
        size = int(table["Group size"].iloc[0])
        st.markdown(f"**Burnout among students who rate their dependency {dependency} / 10**")
        if size == 0:
            st.info("No students in the dataset gave this dependency rating.")
        else:
            st.plotly_chart(self_burnout_plot(table, profile["Self_Burnout"]), width="stretch")
            high_share = table.set_index("Burnout category").loc["High", "Percent"]
            note = f"{high_share:.0f}% of these {size:,} students are in the High burnout category."
            if profile["Self_Burnout"] and profile["Self_Burnout"] != "High":
                same = table.set_index("Burnout category").loc[profile["Self_Burnout"], "Percent"]
                note += f" {same:.0f}% are in the {profile['Self_Burnout']} category you chose (outlined)."
            elif profile["Self_Burnout"] == "High":
                note = note[:-1] + ", the category you chose (outlined)."
            st.caption(note)

    _use_case_section(data, profile, match)

    with st.expander("Your numbers beside your peers"):
        st.dataframe(personal_comparison(peers, profile), hide_index=True, width="stretch", column_config={
            "You": st.column_config.NumberColumn(format="%.2f"),
            "Peer average": st.column_config.NumberColumn(format="%.2f"),
            "Your percentile among peers": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f%%"),
        })
    st.caption("These comparisons describe this dataset, whose collection methods are undocumented. They do not "
               "predict your grades or diagnose burnout. A difference from your peers does not mean AI caused it.")
    st.button("Clear my answers", on_click=clear_profile, icon=":material/delete:", key="clear_profile")


def _use_case_section(data, profile, match):
    """How outcomes differ by main AI use among students like the visitor."""
    # Matching on use case would leave one use case, so compare across all of them.
    others = [m for m in match if m != "AI use case"]
    table = use_case_outcomes(peer_group(data, profile, others))
    st.markdown("**What students like you do differently**")
    low, high = hours_band_bounds(profile["Weekly_GenAI_Hours"])
    st.caption(f"Students who also use AI {low}–{high} hours a week"
               + match_phrase(others)
               + ", grouped by what they mainly use AI for. Your use case is highlighted.")
    if table.empty or table.n.sum() < 30:
        st.info("Too few students match to compare use cases. Remove a match above to widen the group.")
        return
    st.plotly_chart(use_case_plot(table, profile["Primary_Use_Case"]), width="stretch")
    best = table.iloc[0]
    mine = table.loc[table.Primary_Use_Case.eq(profile["Primary_Use_Case"])]
    if mine.empty:
        st.caption("No students in this group share your main use case.")
    elif mine.Primary_Use_Case.iloc[0] == best.Primary_Use_Case:
        st.caption(f"Students who mainly use AI for {friendly(best.Primary_Use_Case).lower()}, like you, "
                   f"have the highest average retention in this group ({best.retention:.1f}).")
    else:
        gap = best.retention - mine.retention.iloc[0]
        st.caption(f"Students who mainly use AI for {friendly(best.Primary_Use_Case).lower()} average "
                   f"{best.retention:.1f}, which is {gap:.1f} points above students who use it for "
                   f"{friendly(profile['Primary_Use_Case']).lower()} like you.")
    if table.n.min() < 30:
        st.warning("Some use cases have fewer than 30 students here. Their averages can be unstable.")
    st.caption("This is a pattern in the data, not proof that changing how you use AI would change your results.")
