# resume-matcher-ai

Resume-to-job matcher built on fully synthetic data. Runs on a laptop CPU with
no API keys. Requires Python 3.10 to 3.13.

## Setup (3 steps)

1. Create and activate a virtual environment
   ```bash
   python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
   ```
2. Install
   ```bash
   pip install -r requirements.txt
   ```
3. Generate data and test
   ```bash
   python -m matcher.data_gen --seed 42
   pytest
   ```

## Sample output

`python -m matcher.data_gen --seed 42` prints:

```text
candidates: 300 rows -> data/synthetic/candidates.jsonl
jobs: 60 rows -> data/synthetic/jobs.jsonl
outcomes: 1200 rows -> data/synthetic/outcomes.jsonl
```

`pytest` ends with `8 passed`. On Windows the paths are printed with `\`.

## Data

| File (`data/synthetic/`) | Rows | Fields |
|---|---|---|
| `candidates.jsonl` | 300 | candidate_id, city, years_exp, raw_skills, resume_text |
| `jobs.jsonl` | 60 | job_id, title, required_skills, preferred_skills, created_at |
| `outcomes.jsonl` | 1,200 | candidate_id, job_id, applied_at, shortlisted |

- Timestamps fall between 2026-01-01 and 2026-06-30.
- Deliberate messiness: mixed casing, stray spaces, skill aliases, sparse
  fresh-graduate profiles.
- `shortlisted` is a noisy function of required and preferred skill overlap and
  years of experience. City is not an input.
- The data is artificial and says nothing about real hiring behaviour.
