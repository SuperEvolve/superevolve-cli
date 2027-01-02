"""The workspace's side of `se table show`, for the tests."""
import hashlib
import json
import re

import httpx


class Workspace:
    """The parts of tables as the service keeps them (GET, POST .../read, PATCH /v1/tables/{task}/entries), and the files of their answers."""
    def __init__(self):
        self.kept, self.calls, self.status, self.between = {}, [], 200, None
        self.files, self.arrived, self.pieces, self.piece = {}, {}, [], None

    def __call__(self, request):
        if request.url.path == "/v1/tables/names":
            return httpx.Response(200, json={"tables": [{"task_id": task, "title": next(one["title"] for (kind, _), (_digest, one) in reversed(kept.items()) if kind == "page"), "updated_at": ""}
                                                        for task, kept in reversed(self.kept.items()) if any(kind == "page" for kind, _ in kept)]})
        if found := re.fullmatch(r"/v1/tables/[^/]+/files/(\w+)", request.url.path):
            return self.file(request, found[1])
        body = json.loads(request.content) if request.content else {}
        self.calls.append((request.method, [(one["kind"], one["key"]) for one in body.get("entries", [])]))
        if self.status != 200:
            return httpx.Response(self.status)
        task = request.url.path.split("/")[3]
        kept = self.kept.setdefault(task, {})
        if request.method == "GET":
            return httpx.Response(200, json={"entries": [{"kind": k, "key": n, "digest": d} for (k, n), (d, _) in kept.items()]})
        if request.method == "POST":
            return httpx.Response(200, json={"entries": [{"kind": o["kind"], "key": o["key"], "digest": kept[o["kind"], o["key"]][0], "value": kept[o["kind"], o["key"]][1]}
                                                         for o in body["entries"] if (o["kind"], o["key"]) in kept]})
        if self.between:
            self.between, then = None, self.between
            then(kept)
        changed = []
        for one in body["entries"]:
            name = one["kind"], one["key"]
            when = {"rating": "rated_at", "mark": "marked_at"}.get(name[0])
            if when and (name not in kept or one["value"][when] >= kept[name][1][when]):
                kept[name] = one["digest"], one["value"]
            elif when or kept.get(name, (None,))[0] != one["base"]:
                changed.append({"kind": name[0], "key": name[1]})
            elif one["value"] is None:
                del kept[name]
            else:
                kept[name] = one["digest"], one["value"]
        return httpx.Response(200, json={"changed": changed})

    def file(self, request, name):
        if self.status != 200:
            return httpx.Response(self.status)
        if name == "missing":
            return httpx.Response(200, json={"missing": [{"sha256": one, "received": len(self.arrived.get(one, b""))} for one in json.loads(request.content)["files"] if one not in self.files]})
        if request.method == "GET":
            return httpx.Response(200, content=self.files[name]) if name in self.files else httpx.Response(404)
        had, size, offset = self.arrived.get(name, b""), int(request.url.params["size"]), int(request.url.params["offset"])
        self.pieces.append((name, offset, len(request.content)))
        if offset == len(had):
            had += request.content[:self.piece]  # A line that breaks takes a part of it.
            self.arrived[name] = had
        if len(had) < size:
            return httpx.Response(200, json={"received": len(had), "stored": False})
        assert hashlib.sha256(had).hexdigest() == name
        self.files[name] = had
        return httpx.Response(200, json={"received": size, "stored": True})
