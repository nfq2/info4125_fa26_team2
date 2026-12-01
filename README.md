# AI & Student Learning Dashboard

A Streamlit dashboard for exploring how students' AI usage relates to GPA changes, skill retention, and wellbeing. Filter the dataset, compare student groups, and view interactive charts to explore patterns in student learning. In **Compare yourself**, students enter their own AI use, GPA, dependency, and burnout to see where they fall among peers; nothing they enter is saved or added to the dataset.

## Deployed Dashboard

**For professors** provides independent major, year, and AI task selectors, matching outcome summaries, and hour-band comparisons. A dataset-based range highlights the highest mean skill retention among bands with at least 30 matching records, requiring at least two eligible bands and showing exact ties. This descriptive suggestion does not establish an ideal AI-hours limit or prove that a task improves learning.

https://nfq2-info4125-fa26-team2-app-thrnlp.streamlit.app/

## Setup

From the project folder, use Python 3.12 and run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
```

On Windows, activate the environment with `.venv\Scripts\activate` instead.

## Launch

```bash
streamlit run app.py
```

Open http://localhost:8501 in your browser.

## Data source

[Impact of AI on Students — Kaggle](https://www.kaggle.com/datasets/laveshjadon/ai-impact-on-students)
