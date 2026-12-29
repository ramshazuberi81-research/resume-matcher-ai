import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from matcher.data_gen import ALIASES, END, START, generate

FILES = ("candidates.jsonl", "jobs.jsonl", "outcomes.jsonl")


def run_cli(out_dir, seed, hash_seed):
    """Run the generator in a fresh interpreter and return the file bytes."""
    env = {**os.environ, "PYTHONHASHSEED": hash_seed}
    subprocess.run(
        [sys.executable, "-m", "matcher.data_gen", "--seed", str(seed), "--out", str(out_dir)],
        check=True,
        env=env,
        capture_output=True,
    )
    return {name: (out_dir / name).read_bytes() for name in FILES}


@pytest.fixture(scope="module")
def data():
    return generate(42)


def test_same_seed_is_byte_identical(tmp_path):
    # Different hash seeds catch any accidental dependence on set ordering.
    first = run_cli(tmp_path / "a", 42, "1")
    second = run_cli(tmp_path / "b", 42, "2")
    assert first == second


def test_different_seed_changes_output():
    assert generate(42) != generate(43)


def test_row_counts_and_fields(data):
    expected = {
        "candidates": (300, {"candidate_id", "city", "years_exp", "raw_skills", "resume_text"}),
        "jobs": (60, {"job_id", "title", "required_skills", "preferred_skills", "created_at"}),
        "outcomes": (1200, {"candidate_id", "job_id", "applied_at", "shortlisted"}),
    }
    for name, (count, fields) in expected.items():
        assert len(data[name]) == count
        assert all(set(row) == fields for row in data[name])


def test_ids_and_references(data):
    candidates = {c["candidate_id"] for c in data["candidates"]}
    jobs = {j["job_id"] for j in data["jobs"]}
    pairs = {(o["candidate_id"], o["job_id"]) for o in data["outcomes"]}
    assert len(candidates) == 300
    assert len(jobs) == 60
    assert len(pairs) == 1200
    assert all(c in candidates and j in jobs for c, j in pairs)


def test_timestamps_span_six_months(data):
    created = {j["job_id"]: datetime.fromisoformat(j["created_at"]) for j in data["jobs"]}
    applied = [datetime.fromisoformat(o["applied_at"]) for o in data["outcomes"]]
    assert all(START <= t <= END for t in [*created.values(), *applied])
    assert {t.month for t in applied} == {1, 2, 3, 4, 5, 6}
    assert all(t >= created[o["job_id"]] for t, o in zip(applied, data["outcomes"]))


def test_labels_are_binary_and_both_present(data):
    assert {o["shortlisted"] for o in data["outcomes"]} == {0, 1}


def test_messiness_is_present(data):
    skills = [s for c in data["candidates"] for s in c["raw_skills"]]
    aliases = {a for group in ALIASES.values() for a in group}
    assert any(s != s.strip() for s in skills)
    assert {"Python", "python"} <= {s.strip() for s in skills}
    assert any(s.strip() in aliases for s in skills)
    assert any(c["years_exp"] == 0 and len(c["raw_skills"]) <= 2 for c in data["candidates"])


def test_committed_files_match_generator(tmp_path):
    committed = Path(__file__).resolve().parents[1] / "data" / "synthetic"
    fresh = run_cli(tmp_path, 42, "0")
    assert fresh == {name: (committed / name).read_bytes() for name in FILES}
