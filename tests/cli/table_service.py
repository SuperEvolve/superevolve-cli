"""The workspace's side of `se eval table`, for the tests."""
import json

import httpx


class Workspace:
    """The parts of tables as the service keeps them (GET, POST .../read, PATCH /v1/tables/{task}/entries)."""
    def __init__(self):
        self.kept, self.calls, self.status, self.between = {}, [], 200, None

    def __call__(self, request):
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
