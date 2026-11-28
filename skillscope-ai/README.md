# SkillScope AI
*The Intelligence Behind Your Next Career Move.*

Job-market analytics: skill demand, salaries, co-occurrence, career gaps, job-description analysis and CSV upload. All numbers are computed from the dataset you load. With no dataset, the app shows nothing rather than invented results.

## Architecture
`app/` FastAPI (`main.py` REST, `data.py` ingestion + SQLite, `nlp.py` skill extraction, `analytics.py` calculations) · `frontend/` landing (`index.html`) + dashboard (`app.html`), Plotly · `scripts/fetch_dataset.py` · `tests/`.

## Install and run
```
pip install -r requirements.txt
python scripts/fetch_dataset.py     # optional, needs Kaggle credentials; or put any CSV at data/jobs.csv
uvicorn app.main:app --reload       # http://127.0.0.1:8000
pytest
```
Required CSV columns: a job title and a job description. Recognised optional: salary / salary_min+salary_max, location, industry, experience level, date. Open the dashboard → Data Upload to load your own file.

## Dataset
Intended source: Kaggle "LinkedIn Job Postings (2023-2024)" (`arshkon/linkedin-job-postings`), or any public postings dataset on Kaggle/Hugging Face. **Check the licence and terms on the dataset page before use or redistribution.** No data is bundled. The only synthetic rows are in `tests/`, labelled as fixtures.

## Methodology
Curated skill dictionary with word-boundary regex (case-sensitive for ambiguous `R`, `Go`) · rule-based title normalisation · skill share = postings mentioning skill / all postings · related skills ranked by Jaccard, lift reported · salary quartiles per group (min 3 postings) · career gap = target-role top-15 skills not in your list, with median-salary uplift only when ≥5 postings on each side · JD analyzer: extraction, requirement sentences, closest roles by skill-set Jaccard · TF-IDF + K-Means clustering with silhouette score · monthly trend only if dates exist.

## API
`GET /api/status, /overview, /roles, /skills/search?q=, /skills/compare?skills=a,b, /salary?title=&group=role|experience|location, /clusters?k=` · `POST /api/career {skills,target}, /analyze {text}, /upload (multipart CSV)`. Interactive docs at `/docs`.

## Limitations
Dictionary extraction misses skills outside the list and can mis-hit short tokens. Salary columns may mix hourly/annual units or currencies; clean them first. Title normalisation is rule-based. Job categories are normalised role labels, not a trained classifier. Postings are one source's sample, not the whole market. No screenshots or result tables are included yet.

## Future work
Trained title classifier, embeddings-based skill extraction, salary unit normalisation, ESCO/O*NET taxonomy, exports, auth.
