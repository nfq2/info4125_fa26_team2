"""Interactive classroom planning grounded in descriptive group comparisons."""

import time

import streamlit as st

from src.analysis import CATEGORIES, YEAR_ORDER, filter_data, friendly, hours_summary
from src.charts import hours_plot


def strongest_retention_bands(data):
    """Return tied leaders only when at least two bands have 30 records each."""
    retention = hours_summary(data, "Skill_Retention_Score")
    eligible = retention.loc[retention.n.ge(30)]
    if len(eligible) < 2:
        return eligible.iloc[:0]
    leaders = eligible.loc[eligible["mean"].eq(eligible["mean"].max())].copy()
    gpa = hours_summary(data, "GPA_Change").set_index("Hours band")["mean"]
    leaders["gpa_change"] = leaders["Hours band"].map(gpa).astype(float)
    return leaders


def render_professors(data):
    st.header("AI in your classroom")
    st.write("Select who you teach and how students might use AI. Explore the matching records and a suggested weekly AI range based on skill retention.")
    major_col, year_col, task_col = st.columns(3)
    majors = major_col.multiselect(
        "Student majors", sorted(data.Major_Category.unique()),
        default=sorted(data.Major_Category.unique()), key="prof_majors", wrap=True,
    )
    years = year_col.multiselect(
        "Years of study", YEAR_ORDER, default=YEAR_ORDER, key="prof_years", wrap=True,
    )
    task = task_col.selectbox(
        "AI task", ["All tasks", *CATEGORIES["Primary_Use_Case"]],
        format_func=friendly, key="prof_task",
    )
    cohort = filter_data(data, {"Major_Category": majors, "Year_of_Study": years})
    selected = cohort if task == "All tasks" else cohort.loc[cohort.Primary_Use_Case.eq(task)]
    st.caption(f"{len(selected):,} matching records · These controls are independent of the exploration filters. Tasks describe each record's primary AI use, not a tested classroom activity.")
    if selected.empty:
        st.info("No records match this classroom selection. Choose at least one major and year, or try another task.")
        return
    if len(selected) < 30:
        st.warning("Fewer than 30 records match. Treat these small-group summaries cautiously.")

    count, gpa, retention = st.columns(3)
    count.metric("Matching records", f"{len(selected):,}")
    gpa.metric("Mean GPA change", f"{selected.GPA_Change.mean():+.3f}")
    retention.metric("Mean skill retention", f"{selected.Skill_Retention_Score.mean():.1f} / 100")

    st.subheader("How much AI use?")
    selection_key = (tuple(sorted(majors)), tuple(sorted(years)), task)
    if st.session_state.get("prof_calculated_selection") != selection_key:
        with st.spinner("Calculating recommended hours of AI use…"):
            started = time.monotonic()
            leaders = strongest_retention_bands(selected)
            # Keep the requested transition readable when local calculations are fast.
            time.sleep(max(0, 0.8 - (time.monotonic() - started)))
        st.session_state["prof_calculated_selection"] = selection_key
    else:
        leaders = strongest_retention_bands(selected)
    if leaders.empty:
        st.info("Not enough data to suggest an hour range for this selection. At least two hour bands must each contain 30 matching records. Broaden the majors, years, or task selection.")
    else:
        ranges = ", ".join(leaders["Hours band"].astype(str))
        st.success(f"Dataset-based range to consider: {ranges} hours/week")
        st.write("We suggest this weekly range because students in our dataset who match your selections had the highest average skill retention at these hours.")
        for _, band in leaders.iterrows():
            st.write(
                f"The {band['Hours band']} hour band has the highest observed mean skill retention "
                f"among eligible bands for your selection: **{band['mean']:.1f}/100**, "
                f"with **{band['gpa_change']:+.3f} mean GPA change** across **{int(band['n']):,} records**."
            )
        with st.expander("More about this suggestion"):
            st.write("We compare AI use in five-hour ranges and show all ranges tied for the highest average skill retention. At least two ranges must have 30 students each so there is something to compare. We chose this minimum to avoid very small groups; it does not guarantee a reliable result. Changing the chart below does not change how we choose the suggested hours.")
    st.caption("Use this observed range as a starting point for classroom discussion, not a proven ideal or maximum. Differences may be small or reflect other student characteristics. Hours measure total weekly AI use, not time spent on this particular task or course.")
    outcome = st.selectbox(
        "Compare hour bands by", ["Skill_Retention_Score", "GPA_Change"],
        format_func=friendly, key="prof_outcome",
    )
    st.plotly_chart(hours_plot(selected, outcome), width="stretch")
    st.caption("Matching records only. Five-hour bands are display choices, not safe-use thresholds. Group differences are unadjusted and do not establish that AI caused an outcome.")
