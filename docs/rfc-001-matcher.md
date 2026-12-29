# RFC-001: Explainable Resume-to-Job Matching

**Status:** Proposed · **Scale:** 50,000 candidates, 5,000 active jobs · **Target:** laptop-class CPU, no paid APIs

A bare "64% Match" earns no trust. Every score we return must show which skills counted, which are missing and how the number was built. The figures below are design targets, not measurements.

## 1. Two-stage architecture

```
Offline (on create/update):  text -> redact -> normalize skills -> inverted index + embedding
Online:  candidate_id -> Stage 1: recall 100 of 5,000 jobs -> Stage 2: re-rank and explain -> JSON
```

**Stage 1: recall (p95 < 25 ms).** Cheap and generous; it decides only what gets a closer look.
- An inverted index (`skill -> job_ids`) ranks jobs by skill overlap, weighting rare skills higher.
- A vector search compares the stored candidate embedding with 5,000 job embeddings (`all-MiniLM-L6-v2`, 384 dimensions). Exact NumPy search is enough at this size.
- The two lists are merged by reciprocal rank fusion and cut to 100. Embeddings are never computed during a request.

**Stage 2: re-rank (p95 < 125 ms).** Scores those 100 jobs with a transparent formula (section 3). No LLM is in the request path. A candidate with no skills gets recent jobs with `min_years_exp = 0`, marked as unscored, not a made-up percentage.

Employer search (best candidates for a job) uses the same two stages with the index reversed over 50,000 candidates.

## 2. Canonical skill taxonomy

Normalization: trim, collapse spaces, lowercase, then exact lookup in a versioned alias file.

| Raw input | Canonical |
|---|---|
| `Python`, `python `, `Python3` | `python` |
| `Node.js`, `NodeJS`, `Node` | `nodejs` |
| `JS`, `Javascript` | `javascript` |
| `TS`, `TypeScript` | `typescript` |
| `Vue3`, `Vue.js` | `vue` |
| `ReactJS`, `React.js` | `react` |
| `scikit-learn`, `sklearn`, `Scikit Learn` | `scikit-learn` |
| `Postgres`, `PostgreSQL` | `postgresql` |
| `K8s`, `Kubernetes` | `kubernetes` |
| `Amazon Web Services`, `AWS` | `aws` |
| `ML`, `Machine Learning` | `machine-learning` |

Unknown skills are kept as typed, logged for human review and never fuzzy-merged automatically (`java` must not become `javascript`).

**Mandatory vs nice-to-have.** `required_skills` are mandatory and `preferred_skills` are nice-to-have; a skill in both counts once, as required. For free-text postings, "must have" or "required" marks mandatory, while "plus", "bonus" or unclear wording marks preferred. Missing a mandatory skill lowers the score but does not hide the job.

## 3. Score and API contract

| Component | Points | Rule |
|---|---|---|
| Required skills | 60 | share matched |
| Preferred skills | 20 | share matched (full if none listed) |
| Semantic similarity | 10 | cosine, clipped to 0-1 |
| Experience | 10 | `min(years / min_years, 1)` (full if minimum is 0) |

`min_years_exp` is a new job field, defaulting to 0. Weights are starting values to tune on validation data. The score measures fit, **not** the probability of being shortlisted.

`GET /v1/candidates/{candidate_id}/matches?limit=10` returns (illustrative values):

```json
{
  "candidate_id": "C0002",
  "model_version": "hybrid-1.0.0",
  "taxonomy_version": "2027.01",
  "degraded": false,
  "matches": [
    {
      "job_id": "J014",
      "title": "Backend Engineer",
      "score": 67,
      "matched_required": ["python", "sql"],
      "missing_required": ["fastapi"],
      "matched_preferred": ["postgresql"],
      "missing_preferred": ["docker"],
      "score_breakdown": {
        "required_skills": 40.0,
        "preferred_skills": 10.0,
        "semantic_similarity": 7.2,
        "experience": 10.0
      },
      "upskilling_tip": "Learn FastAPI, a required skill for this role. A small REST API project would show it."
    }
  ]
}
```

`score` is the rounded sum of the breakdown. The tip is a template built from the first missing required skill, else the first missing preferred one, else `null`. An unknown candidate returns 404.

## 4. Leakage, fairness and fallback

**Chronological split** on `applied_at`: train January-April, validate May, test June. A random split lets the model learn from applications made after the ones it is tested on, and so overstates how well it will do on future applicants. Features use only information available at `applied_at`. In the current synthetic data this gives 466 / 317 / 417 rows. Real data would also need a decision date, so that unfinished applications are not counted as rejections. Synthetic data has no real market drift, so these results only test the pipeline.

We report Recall@100 for Stage 1 and NDCG@10 for the final ranking.

**Excluded from scoring:** name, gender, age, date of birth, graduation year, photo, city and city stereotypes, and university name. Resume text must be redacted before embedding; our synthetic resumes currently mention the city. Years of experience can act as a proxy for age, so it is capped at the job's minimum and extra years earn nothing. Excluded fields do not guarantee fairness: we will compare score and shortlist rates across cities as an audit, and add other groups only with consented audit data.

**Fallback.** If the embedding model fails to load or vectors are missing:
1. Stage 1 uses the inverted index only.
2. Stage 2 drops the semantic part and rescales the other 90 points to 100.
3. The response sets `degraded: true`, `model_version: "skills-only-1.0.0"` and `semantic_similarity: null`, and an alert is logged.

The service keeps answering, and never silently scores the missing part as zero.

## Open questions
- Should a missing mandatory skill cap the score?
- Who approves new taxonomy aliases?
