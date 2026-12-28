from se_fake import FakeApi, dropped, error, se

workspace = "ws_" + "a" * 32
call = "tc_" + "b" * 32
records = {"call_id": call, "records": [{"title": "Sample"}], "content_hash": "digest", "observed_at": 1, "expires_at": 2}
done = {"call_id": call, "workspace_id": workspace, "state": "completed", "charged_micro_credits": 800,
        "error_code": None, "result": records}
search = "/v1/tools/bocha.search-web"


def test_search_returns_the_results_and_reads_never_buy_again(tmp_path):
    path = "/v1/tools/calls/" + call
    tool = {"name": "bocha.search-web", "description": "Search public pages", "title": "搜索公开网页", "category": "网页", "platform": "Web",
            "max_charge_micro_credits": 5000, "price_micro_credits": 800}
    api = FakeApi({
        "GET /v1/tools": {"workspace_id": workspace, "tools": [tool], "total": 1, "next_offset": None},
        "POST " + search: done,
        "GET " + path: done,
        "GET " + path + "/result": records,
    })

    def run(*args):
        return se(["--workspace", workspace, "tool", *args, "--json"], api=api, home=tmp_path)

    assert run("list").json()["tools"] == [tool]
    assert run("search", "company", "--purpose", "public research", "--request-id", "research-1").json() == done
    assert run("status", call).json()["charged_micro_credits"] == 800
    assert run("result", call).json() == records
    assert all(req.headers["x-workspace-id"] == workspace for req in api.sent)
    assert api.bodies("POST", search) == [{"input": {"query": "company"}, "purpose": "public research", "idempotency_key": "research-1"}]
    assert run("search", "holidays", "--site", "www.gov.cn", "--purpose", "public research").json() == done
    assert api.bodies("POST", search)[1]["input"] == {"query": "holidays", "include": "www.gov.cn"}
    assert run("read", "https://example.test", "--site", "example.test", "--purpose", "verify").code == 2
    assert run("quote", "company").code != 0
    assert run("execute", call).code != 0
    assert len(api.sent) == 5


def test_search_retry_from_a_new_process_keeps_the_key_but_no_search_text(tmp_path):
    api = FakeApi({"POST " + search: dropped})
    args = ["--workspace", workspace, "tool", "search", "public-info", "--purpose", "research", "--json"]
    assert se(args, api=api, home=tmp_path).code != 0
    key = api.bodies("POST", search)[0]["idempotency_key"]
    pending = tmp_path / ".cache" / "superevolve" / "pending"
    assert [p.read_text() for p in pending.iterdir()] == [key]
    api.routes["POST " + search] = done
    assert se(args, api=api, home=tmp_path).json() == done
    assert {body["idempotency_key"] for body in api.bodies("POST", search)} == {key}
    assert not list(pending.iterdir())


def test_find_authorized_tool_inspect_parameters_read_page_and_run_registered_script(tmp_path):
    name = "finance.daily"
    schema = {"type": "object", "properties": {"ticker": {"type": "string"}}, "required": ["ticker"]}
    tools = [{"name": item, "description": description, "title": "股票行情", "category": "金融", "platform": "", "max_charge_micro_credits": 1000,
              "price_micro_credits": 800} for item, description in [("feeds", "Query live data"), (name, "Stock data")]]
    api = FakeApi({
        "GET /v1/tools": {"workspace_id": workspace, "tools": [tools[1]], "total": 1, "next_offset": None},
        "GET /v1/tools/" + name: {**tools[1], "workspace_id": workspace, "input_schema": schema, "related": [], "tags": []},
        "GET /v1/tools/unknown": error(403, "forbidden"),
        "POST /v1/tools/web.fetch": done,
        "POST /v1/tools/" + name: done,
    })

    def run(*args, stdin=""):
        return se(["tool", *args, "--workspace", workspace, "--json"], home=tmp_path, api=api, stdin=stdin)

    assert run("list", "stock").json()["tools"] == [tools[1]]
    assert api.sent[0].url.params["q"] == "stock"
    assert run("show", name).json()["input_schema"] == schema
    assert api.sent[1].url.path == "/v1/tools/" + name
    assert run("show", "unknown").error()["code"] == "forbidden"
    assert run("read", "https://example.test/info", "--purpose", "verify").json() == done
    assert api.bodies("POST", "/v1/tools/web.fetch")[0]["input"] == {"url": "https://example.test/info"}
    assert run("call", name, "--input", "-", "--purpose", "report", stdin='{"ticker":"ABC"}').json() == done
    assert api.bodies("POST", "/v1/tools/" + name)[0]["input"] == {"ticker": "ABC"}
    for bad in ("[]", "oops", '"string"'):
        assert run("call", name, "--input", bad, "--purpose", "report").code == 2
    assert run("call", "../other", "--input", "{}", "--purpose", "invalid").code == 2
    assert len(api.sent) == 5
    assert all(request.headers["x-workspace-id"] == workspace for request in api.sent)


def test_recover_named_tool_by_request_id_without_another_post_or_secret(tmp_path):
    route = "/v1/tools/revenue"
    api = FakeApi({"POST " + route: dropped})
    args = ["--workspace", workspace, "tool", "call", "revenue", "--input", '{"quarter":4}', "--purpose", "forecast", "--json"]
    assert se(args, api=api, home=tmp_path).code == 5
    request_id = api.bodies("POST", route)[0]["idempotency_key"]
    recovery = "GET " + route + "/requests/" + request_id
    api.routes[recovery] = [done, error(403, "forbidden")]
    lookup = ["--workspace", workspace, "tool", "recover", "revenue", request_id, "--json"]
    assert se(lookup, api=api, home=tmp_path).json() == done
    assert se(lookup, api=api, home=tmp_path).code == 4
    assert len(api.bodies("POST", route)) == 1
    assert all(request.headers["x-workspace-id"] == workspace for request in api.sent)
