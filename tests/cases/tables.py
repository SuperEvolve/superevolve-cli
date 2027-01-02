"""Every kind of benchmark a table has had to show, each as the smallest table that has what was once shown wrong.

The same cases go through `se` (test_table_cases.py), and, as `se` keeps them, through the service, its database and the
console's page (SuperMono, super-eval/api/src/db-tests/table-cases.json, written by scripts/table_cases.py). The texts are made up: none is
of a benchmark. `says` is what has to hold, `rows` what each of the four has to read."""
from __future__ import annotations

LONG = "A paragraph that is longer than what a list shows of an answer. " * 40
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="4" height="4"/>'
LATEX = "# Area\n\nThe area is $\\pi r^2$, so\n\n$$A = \\int_0^R 2\\pi r\\,dr$$\n\n| r | A |\n| --- | --- |\n| 1 | 3.14 |"


def scored(*marks: float | None, **more) -> dict:
    return {"score": sum(one or 0 for one in marks) / len(marks), "scores": [{"score": one, "reason": "met" if one == 100 else "not met"} for one in marks], **more}


CASES: dict[str, dict] = {
    "weighted-with-deductions": {
        "says": "A tutoring question has criteria that give points and ones that take them away, and no standard answer",
        "questions": [{"case": "q1", "task": "Explain why the sum is even.", "name": "Parity", "type": "Maths", "criteria": ["Says that two odd numbers make an even one (5 points)", "Must not be so: gives the answer away (3 points)"]}],
        "answers": {"before": [scored(100, 0, reply="Look at odd plus odd.")], "after": [scored(100, 100, reply="What do two odd numbers make?")]},
    },
    "every-check-passes": {
        "says": "A terminal task is scored by a program: all checks or nothing, and the logs are no answer",
        "questions": [{"case": "fix-build", "task": "Make the build pass.", "criteria": ["the build ends with 0", "the test file is unchanged"]}],
        "answers": {"before": [scored(100, 100, files={"patch.diff": "-a\n+b\n"})], "after": [{"score": 0, "scores": [{"score": 100, "reason": "met"}, {"score": 0, "reason": "the file was changed"}], "files": {"patch.diff": "-a\n+c\n"}}]},
    },
    "standard-of-several-files": {
        "says": "A science task has a standard answer of several files, a gate, points and a cap",
        "questions": [{"case": "lake", "task": "Estimate the volume of the lake.", "standard": {"files": {"report.md": "# Volume\n\n42 km3", "result.csv": "depth,volume\n10,42\n", "plot.svg": SVG}},
                       "criteria": ["Gate: result.csv is handed in", "The error is under 1% (15 points)", "Cap: at most 40 points without a derivation"]}],
        "answers": {"before": [scored(100, 70, 100, files={"report.md": "about 41", "result.csv": "depth,volume\n10,41\n"})], "after": [scored(0, 0, None, files={"report.md": "I do not know"})]},
    },
    "the-right-value": {
        "says": "A question with one right value has it as the standard answer, in words",
        "questions": [{"case": "year", "task": "In which year was the bridge opened?", "standard": {"reply": "1937"}, "criteria": ["Is 1937"]}],
        "answers": {"before": [scored(100, reply="1937")], "after": [scored(0, reply="1935")]},
    },
    "several-code-files": {
        "says": "A change to a repository is several files in directories",
        "questions": [{"case": "two-features", "task": "Add both features.", "standard": {"files": {"src/one.py": "a = 1\n", "src/two.py": "b = 2\n"}}, "criteria": ["feature one works", "feature two works"]}],
        "answers": {"before": [scored(100, 0, files={"src/one.py": "a = 1\n"})], "after": [scored(100, 100, files={"src/one.py": "a = 1\n", "src/two.py": "b = 2\n"})]},
    },
    "two-versions-of-names": {
        "says": "Two versions of a naming skill are compared by a person, with tags and descriptions and without criteria",
        "questions": [{"case": "invoice", "task": "Name the skill that checks invoices.", "type": "Naming"}, {"case": "leave", "task": "Name the skill that files leave.", "type": "Naming"}],
        "answers": {"before": [{"reply": "invoice-checker"}, {"reply": "leave-filer"}], "after": [{"reply": "check-invoices"}, {"reply": "file-leave"}]},
        "meta": {"before": {"description": "Checks invoices.", "tags": ["finance"]}, "after": {"description": "Checks that an invoice is right.", "tags": []}},
    },
    "a-recording-as-the-standard": {
        "says": "A standard answer can be a video, a recording or a picture",
        "questions": [{"case": "duel", "task": "Film a duel of ten seconds.", "standard": {"files": {"duel.mp4": b"\x00\x00\x00\x18ftypmp42" + bytes(64), "theme.mp3": b"ID3" + bytes(64), "still.png": b"\x89PNG\r\n\x1a\n" + bytes(64)}}, "criteria": ["Nobody bleeds"]}],
        "answers": {"before": [scored(100, files={"take1.mp4": b"\x00\x00\x00\x18ftypmp42" + bytes(32)})], "after": [{"files": {}}]},
    },
    "what-was-measured": {
        "says": "What was measured of an answer is part of it, with what it was before",
        "questions": [{"case": "orders", "task": "Make the query faster.", "standard": {"data": [{"name": "query time", "value": 2.5, "was": 42.1, "unit": "ms"}]}, "criteria": ["Is faster than the version in use"]}],
        "answers": {"before": [scored(60, files={"query.sql": "select 1;\n"}, data=[{"name": "query time", "value": 0.35, "was": 42.1, "unit": "ms"}, {"name": "rows read", "value": 12}])], "after": [{"reply": "No index helps.", "data": [{"name": "query time", "value": 42.1, "was": 42.1, "unit": "ms"}]}]},
    },
    "a-question-alone": {
        "says": "A question without an answer, a standard one or criteria can be kept and run",
        "questions": [{"case": "new", "task": "Write the first chapter."}],
        "answers": {"before": [{"files": {}}], "after": [{"files": {}}]},
    },
    "some-standards-missing": {
        "says": "One question without a standard answer does not borrow the one of another",
        "questions": [{"case": "has", "task": "One plus one?", "standard": {"reply": "2"}}, {"case": "lacks", "task": "Write a poem."}],
        "answers": {"before": [{"reply": "2"}, {"reply": "Snow on the sill."}], "after": [{"reply": "3"}, {"reply": "Rain at the door."}]},
    },
    "formulas-and-long-texts": {
        "says": "Formulas, tables and headings are kept as written, and a long answer is whole",
        "questions": [{"case": "area", "task": LATEX, "standard": {"reply": LATEX}, "criteria": ["Uses $\\pi$"]}],
        "answers": {"before": [scored(100, reply=LATEX)], "after": [scored(0, reply=LONG.strip())]},
    },
    "not-run-and-timed-out": {
        "says": "What was not run yet is not what ran and left nothing",
        "questions": [{"case": "slow", "task": "Sort the archive.", "criteria": ["It is sorted"]}],
        "answers": {"before": [{"files": {}, "score": 0, "scores": [{"score": 0, "reason": "timed out"}], "note": "Stopped after 15 minutes"}], "after": [{"files": {}}]},
    },
    "a-score-alone": {
        "says": "A run of which only the score was kept still shows it, and why there is no answer",
        "questions": [{"case": "old", "task": "Translate the page.", "criteria": ["Nothing is left out"]}],
        "answers": {"before": [{"files": {}, "score": 80.5, "scores": [{"score": 80.5, "reason": "a line is missing"}], "note": "Only the score was kept"}], "after": [scored(100, reply="The whole page.")]},
    },
}
