"""Seeded synthetic candidates, jobs and application outcomes.

All randomness comes from one ``random.Random(seed)`` instance. Nothing reads
the clock or iterates over a set, so a given seed always writes the same bytes.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
from datetime import datetime, timedelta
from pathlib import Path

N_CANDIDATES = 300
N_JOBS = 60
N_OUTCOMES = 1200

START = datetime(2026, 1, 1)
END = datetime(2026, 6, 30, 23, 59, 59)

CITIES = ("Karachi", "Lahore", "Islamabad", "Rawalpindi", "Faisalabad", "Peshawar")

# Canonical skill -> other spellings seen in candidate profiles.
ALIASES = {
    "Python": ("Python3",),
    "Node.js": ("NodeJS", "Node"),
    "JavaScript": ("JS", "Javascript"),
    "TypeScript": ("TS",),
    "React": ("ReactJS", "React.js"),
    "PostgreSQL": ("Postgres",),
    "SQL": (),
    "Machine Learning": ("ML",),
    "scikit-learn": ("sklearn", "Scikit Learn"),
    "FastAPI": ("Fast API",),
    "Docker": (),
    "Kubernetes": ("K8s",),
    "AWS": ("Amazon Web Services",),
    "Git": (),
    "Java": (),
    "C++": ("CPP",),
    "Pandas": (),
    "Excel": ("MS Excel",),
}
SKILLS = tuple(ALIASES)

# Job title -> the skills that title usually draws from.
ROLES = {
    "Backend Engineer": ("Python", "Node.js", "FastAPI", "PostgreSQL", "SQL", "Docker", "Java", "Git"),
    "Frontend Engineer": ("JavaScript", "TypeScript", "React", "Node.js", "Git"),
    "Data Analyst": ("SQL", "Excel", "Python", "Pandas", "PostgreSQL"),
    "ML Engineer": ("Python", "Machine Learning", "scikit-learn", "Pandas", "Docker", "AWS"),
    "DevOps Engineer": ("Docker", "Kubernetes", "AWS", "Git", "Python"),
    "Software Engineer": ("Java", "C++", "Python", "SQL", "Git", "JavaScript"),
}


def _messy(rng: random.Random, skill: str) -> str:
    """Return a skill as a person might type it: alias, odd casing, stray space."""
    if ALIASES[skill] and rng.random() < 0.3:
        skill = rng.choice(ALIASES[skill])
    roll = rng.random()
    if roll < 0.15:
        skill = skill.lower()
    elif roll < 0.22:
        skill = skill.upper()
    roll = rng.random()
    if roll < 0.08:
        skill = skill + " "
    elif roll < 0.12:
        skill = " " + skill
    return skill


def _timestamp(rng: random.Random, start: datetime, end: datetime) -> datetime:
    return start + timedelta(seconds=rng.randint(0, int((end - start).total_seconds())))


def _candidates(rng: random.Random) -> tuple[list[dict], dict[str, list[str]]]:
    """Build candidates, plus their clean skills (used only to score outcomes)."""
    rows, clean = [], {}
    for i in range(1, N_CANDIDATES + 1):
        cid = f"C{i:04d}"
        city = rng.choice(CITIES)
        sparse = rng.random() < 0.18
        years = 0 if sparse else rng.randint(1, 12)
        role = rng.choice(tuple(ROLES))
        if sparse:
            skills = rng.sample(ROLES[role], rng.randint(0, 2))
        else:
            skills = rng.sample(ROLES[role], rng.randint(3, len(ROLES[role])))
            others = [s for s in SKILLS if s not in skills]
            skills += rng.sample(others, rng.randint(0, 2))
        raw = [_messy(rng, s) for s in skills]

        if sparse:
            text = "Fresh graduate looking for a first role."
            if raw:
                text += " Familiar with " + ", ".join(raw) + "."
        else:
            text = (
                f"{role} with {years} year{'s' if years != 1 else ''} of experience, "
                f"based in {city}. Skills: {', '.join(raw)}."
            )

        clean[cid] = skills
        rows.append(
            {"candidate_id": cid, "city": city, "years_exp": years,
             "raw_skills": raw, "resume_text": text}
        )
    return rows, clean


def _jobs(rng: random.Random) -> list[dict]:
    rows = []
    for i in range(1, N_JOBS + 1):
        title = rng.choice(tuple(ROLES))
        required = rng.sample(ROLES[title], 3)
        remaining = [s for s in SKILLS if s not in required]
        preferred = rng.sample(remaining, rng.randint(1, 3))
        # Jobs open in the first five months so applications have time to arrive.
        created = _timestamp(rng, START, datetime(2026, 5, 31, 23, 59, 59))
        rows.append(
            {"job_id": f"J{i:03d}", "title": title, "required_skills": required,
             "preferred_skills": preferred, "created_at": created.isoformat()}
        )
    return rows


def _outcomes(
    rng: random.Random,
    candidates: list[dict],
    clean: dict[str, list[str]],
    jobs: list[dict],
) -> list[dict]:
    pairs = [(c, j) for c in candidates for j in jobs]
    rows = []
    for cand, job in rng.sample(pairs, N_OUTCOMES):
        have = clean[cand["candidate_id"]]
        req = sum(s in have for s in job["required_skills"]) / len(job["required_skills"])
        pref = sum(s in have for s in job["preferred_skills"]) / len(job["preferred_skills"])
        score = -3.0 + 3.5 * req + 1.2 * pref + 0.12 * cand["years_exp"] + rng.gauss(0, 0.6)
        shortlisted = int(rng.random() < 1 / (1 + math.exp(-score)))
        applied = _timestamp(rng, datetime.fromisoformat(job["created_at"]), END)
        rows.append(
            {"candidate_id": cand["candidate_id"], "job_id": job["job_id"],
             "applied_at": applied.isoformat(), "shortlisted": shortlisted}
        )
    rows.sort(key=lambda r: (r["applied_at"], r["candidate_id"], r["job_id"]))
    return rows


def generate(seed: int = 42) -> dict[str, list[dict]]:
    """Return the three datasets for a seed."""
    rng = random.Random(seed)
    candidates, clean = _candidates(rng)
    jobs = _jobs(rng)
    outcomes = _outcomes(rng, candidates, clean, jobs)
    return {"candidates": candidates, "jobs": jobs, "outcomes": outcomes}


def write(data: dict[str, list[dict]], out_dir: Path) -> None:
    """Write each dataset as UTF-8 JSONL with LF line endings on every OS."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, rows in data.items():
        with open(out_dir / f"{name}.jsonl", "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row) + "\n")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=Path(os.getenv("DATA_DIR", "data/synthetic")))
    args = parser.parse_args(argv)

    data = generate(args.seed)
    write(data, args.out)
    for name, rows in data.items():
        print(f"{name}: {len(rows)} rows -> {args.out / (name + '.jsonl')}")


if __name__ == "__main__":
    main()
