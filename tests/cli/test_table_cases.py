"""Every case of tests/cases/tables.py, kept with `se` on one computer and read with `se` on another."""
import hashlib
import json
import os
import sys
from pathlib import Path

import httpx
import pytest
from se_fake import FakeApi, se
from table_service import Workspace

sys.path.insert(0, str(Path(__file__).parents[1] / "cases"))
from behaviours import KEPT
from tables import CASES

SIDES = ("before", "after")


def raw(content):
    return content if isinstance(content, bytes) else content.encode()


def files(value, place):
    """The cell with its files written down, by path as `se` takes them."""
    if "files" not in value:
        return value
    place.mkdir(parents=True, exist_ok=True)
    for name, content in value["files"].items():
        (place / name).parent.mkdir(parents=True, exist_ok=True)
        (place / name).write_bytes(raw(content))
    return {**value, "files": [{"path": str(place / name), "name": name} for name in value["files"]]}


def given(case, into):
    """The two files a person gives to `se table show`: the table, and what belongs to its cells."""
    rows, kept = [], []
    for at, one in enumerate(case["questions"]):
        (into / f"{at}.md").write_text(one["task"])
        cells = {side: case["answers"][side][at] for side in SIDES}
        rows.append({"original": one.get("name") or one["case"], **{side: cells[side].get("reply") or "\u2014" for side in SIDES}, **{side + "_meta": one_meta for side, one_meta in case.get("meta", {}).items()}})
        kept.append({**{key: value for key, value in one.items() if key != "standard"}, "task": str(into / f"{at}.md"),
                     **({"standard": files(one["standard"], into / f"{at}.standard")} if "standard" in one else {}),
                     **{side: files(cells[side], into / f"{at}.{side}") for side in SIDES if set(cells[side]) - {"reply"}}})
    runs = [{"id": f"run-{side}", "about": f"the {side} run", "make": {"prompt": "none", "model": f"model {side}", "harness": "agent"}} for side in SIDES]
    table = {"title": "Case", "columns": ["Task", "One", "Two"], "case_ids": [one["case"] for one in case["questions"]], "runs": runs, "rows": rows}
    return table, {"rows": kept}


def named(value):
    """Every file the entries of a table name, with its sha256."""
    if isinstance(value, dict):
        own = {(value["name"], value["sha256"])} if {"name", "sha256"} <= set(value) else set()
        return own.union(*map(named, value.values()))
    return set().union(*map(named, value)) if isinstance(value, list | tuple) else set()


def text(value):
    return value if value != "\u2014" else ""


def cell(shown, side):
    out = shown.get(side + "_output") or {}
    said = out.get("reply", shown.get(side, "")) if side != "standard" else out.get("reply", "")
    return {"text": text(said), "files": {one["name"]: one["size"] for one in out.get("files", [])}, "data": out.get("data", []), "score": out.get("score"), "scores": [one["score"] for one in out.get("scores", [])], "note": out.get("note") or "", "about": about(shown.get(side + "_meta"))}


def about(meta):
    return {"description": (meta or {}).get("description") or "", "tags": (meta or {}).get("tags") or []}


def expected(case):
    def of(value, **rest):
        return {"text": value.get("reply", ""), "files": {name: len(raw(content)) for name, content in value.get("files", {}).items()}, "data": value.get("data", []), "score": value.get("score"), "scores": [one["score"] for one in value.get("scores", [])], "note": value.get("note", ""), "about": about(None), **rest}
    return [{"task": one["task"], "criteria": one.get("criteria", []), "standard": of(one.get("standard", {})), **{side: of(case["answers"][side][at], about=about(case.get("meta", {}).get(side))) for side in SIDES}} for at, one in enumerate(case["questions"])]


@pytest.mark.leaves
@pytest.mark.parametrize("name", CASES)
def test_case(name, tmp_path, monkeypatch):
    case, service, real = CASES[name], Workspace(), httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **more: real(**{**more, "transport": httpx.MockTransport(lambda asked: service(asked) if asked.url.path.startswith("/v1/tables") else httpx.Response(404))}))
    monkeypatch.setattr("superevolve.panel.send", lambda *_args: False)  # Here and now: the service is in this process.
    monkeypatch.setattr("superevolve.panel.comparison_link", lambda *_args, **_more: "http://127.0.0.1:1234/console/panel.html")
    table, kept = given(case, tmp_path)
    for part, value in (("table", table), ("kept", kept)):
        (tmp_path / f"{part}.json").write_text(json.dumps(value))
        ran = se(["table", "show", str(tmp_path / f"{part}.json"), "--task", name, "--json"], home=tmp_path / "one", api=FakeApi())
        assert ran.code == 0, ran.err
    ran = se(["table", "show", name, "--json"], home=tmp_path / "two", api=FakeApi())
    assert ran.code == 0, ran.err
    rows = ran.json()["table"]["rows"]
    assert [{"task": one["task"], "criteria": one.get("criteria", []), **{side: cell(one, side) for side in ("standard", *SIDES)}} for one in rows] == expected(case)
    # Each file is in the workspace under its name, to the byte.
    every = [one.get("standard", {}) for one in case["questions"]] + [value for side in SIDES for value in case["answers"][side]]
    assert sorted(named(service.kept[name])) == sorted({(file, hashlib.sha256(raw(content)).hexdigest()) for one in every for file, content in one.get("files", {}).items()})
    assert all(hashlib.sha256(content).hexdigest() == sha for sha, content in service.files.items()) and {sha for _file, sha in named(service.kept[name])} == set(service.files)
    if into := os.environ.get("TABLE_CASES_OUT"):  # scripts/table_cases.py
        def whole(at, key, value):
            given = case["questions"][at].get("standard", {}) if key == "standard" else case["answers"][key][at]
            return {**value, "files": {file: hashlib.sha256(raw(content)).hexdigest() for file, content in given.get("files", {}).items()}}
        (Path(into) / f"{name}.json").write_text(json.dumps({"says": case["says"], "entries": [{"kind": kind, "key": key, "digest": digest, "value": value} for (kind, key), (digest, value) in service.kept[name].items()],
                                                             "rows": [{"case": one["case"], **{key: whole(at, key, value) if isinstance(value, dict) else value for key, value in row.items()}} for at, (one, row) in enumerate(zip(case["questions"], expected(case), strict=True))]}))


def test_what_once_went_wrong_still_has_its_test():
    there = "".join(one.read_text(encoding="utf-8") for one in Path(__file__).parent.glob("test_*.py"))
    assert [said for said, test in KEPT.items() if f"def {test}(" not in there] == []
