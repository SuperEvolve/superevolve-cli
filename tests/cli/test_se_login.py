"""se login in the browser (the OAuth device grant, RFC 8628), se logout, whoami and credits, as a
person or an agent drives them: nothing is ever asked, and no key or token is ever printed."""

import json
import socket

import httpx
from se_fake import API, KEY, FakeApi, Waits, account, error, se

CODE = {"device_code": "dev-secret-code", "user_code": "WDJB-MJHT", "verification_uri": "https://www.superevolve.ai/device",
        "verification_uri_complete": "https://www.superevolve.ai/device?user_code=WDJB-MJHT", "expires_in": 1800, "interval": 5}
ACCESS = "device-access-token-0123456789"
NEW_KEY = "se_personal_0123456789abcdef"
CREATED = {"key_id": "key_1", "key": NEW_KEY, "name": "se · host", "eval_splits": None, "models": True, "approves_versions": False,
           "cli_env": {"SE_API": "https://platform.superevolve.ai", "SE_EVAL_API": "https://eval.superevolve.ai",
                       "SE_AUTOBENCH_API": "https://www.superevolve.ai/autobench", "SE_MOLT_API": "https://www.superevolve.ai/molt"},
           "model_base_url": "https://platform.superevolve.ai/v1", "account": {"account_id": "acct_1", "name": "Acme"}}
# A browser to open the page in, wherever the tests run.
SCREEN = {"DISPLAY": ":0"}


def grant(name: str) -> httpx.Response:
    """A token endpoint's RFC 8628 error answer."""
    return httpx.Response(400, json={"error": name, "error_description": f"{name} happened"})


def device_api(*answers: httpx.Response | dict) -> FakeApi:
    return FakeApi({
        "POST /api/auth/device/code": CODE,
        "POST /api/auth/device/token": list(answers),
        "POST /v1/accounts/personal/api-keys": httpx.Response(201, json=CREATED),
        "GET /v1/accounts/current": account(),
    })


def config_of(tmp_path):
    return tmp_path / ".config" / "superevolve" / "config.json"


def test_login_without_a_key_signs_in_through_the_browser_and_saves_a_new_personal_key(tmp_path):
    api = device_api(grant("authorization_pending"), grant("slow_down"), {"access_token": ACCESS, "token_type": "Bearer", "expires_in": 600})
    waits = Waits()
    ran = se(["login"], home=tmp_path, api=api, env=SCREEN, waits=waits)
    assert ran.code == 0, ran.err
    # The code goes to the platform's sign-in service, and the page with the code filled in opens.
    assert api.bodies("POST", "/api/auth/device/code") == [{"client_id": "se-cli"}]
    assert api.sent[0].url.host == "platform.superevolve.ai" and "authorization" not in api.sent[0].headers
    assert waits.opened == [CODE["verification_uri_complete"]]
    # It polls at the interval asked for, and a slow_down adds 5 seconds for good.
    assert waits.slept == [5, 5, 10]
    assert api.bodies("POST", "/api/auth/device/token") == [
        {"grant_type": "urn:ietf:params:oauth:grant-type:device_code", "device_code": "dev-secret-code", "client_id": "se-cli"}] * 3
    # The sign-in creates one personal key for this computer; that key is what is saved and used.
    [create] = [request for request in api.sent if request.url.path == "/v1/accounts/personal/api-keys"]
    assert create.headers["authorization"] == f"Bearer {ACCESS}"
    assert json.loads(create.content) == {"name": f"se · {socket.gethostname()}"}
    assert api.sent[-1].headers["authorization"] == f"Bearer {NEW_KEY}"
    saved = json.loads(config_of(tmp_path).read_text())
    assert (saved["api"], saved["key"]) == ("https://platform.superevolve.ai", NEW_KEY)
    assert "To sign in, open https://www.superevolve.ai/device and enter the code WDJB-MJHT (opened in your browser)" in ran.err
    # A personal account shows its name only: no type, slug or id.
    assert ran.out.startswith("✓ Logged in to https://platform.superevolve.ai as Acme\n")
    assert all(secret not in ran.out + ran.err for secret in (ACCESS, NEW_KEY, "dev-secret-code"))


def test_login_as_json_gives_the_code_as_a_notice_and_the_whole_record(tmp_path):
    api = device_api({"access_token": ACCESS, "token_type": "Bearer", "expires_in": 600})
    ran = se(["login", "--json"], home=tmp_path, api=api, env={"SSH_CONNECTION": "10.0.0.1 22 10.0.0.2 22"})
    assert ran.code == 0, ran.err
    [notice] = ran.notices()
    assert (notice["code"], notice["user_code"], notice["verification_uri_complete"], notice["browser"]) == (
        "login_code", "WDJB-MJHT", CODE["verification_uri_complete"], "no_display")
    body = ran.json()
    assert (body["key_from"], body["account"]["slug"], body["device"]["browser"]) == ("device", "acme", "no_display")
    assert NEW_KEY not in ran.out + ran.err


def test_a_browser_that_does_not_open_leaves_the_link_to_open_by_hand(tmp_path):
    api = device_api({"access_token": ACCESS, "token_type": "Bearer", "expires_in": 600})
    waits = Waits(opens=False)
    ran = se(["login"], home=tmp_path, api=api, env=SCREEN, waits=waits)
    assert ran.code == 0, ran.err
    assert waits.opened == [CODE["verification_uri_complete"]]
    assert "enter the code WDJB-MJHT; waiting" in ran.err and "opened in your browser" not in ran.err


def test_a_denied_or_expired_sign_in_has_its_own_code_and_saves_nothing(tmp_path):
    for answer, code in ((grant("access_denied"), "login_denied"), (grant("expired_token"), "login_expired")):
        api = device_api(grant("authorization_pending"), answer)
        ran = se(["login", "--json"], home=tmp_path, api=api, env=SCREEN)
        assert (ran.code, ran.error()["code"]) == (3, code), ran.err
        assert not config_of(tmp_path).exists()
        assert not api.bodies("POST", "/v1/accounts/personal/api-keys")


def test_a_code_nobody_approves_expires_here_even_if_the_service_keeps_saying_pending(tmp_path):
    api = device_api(grant("authorization_pending"))
    api.routes["POST /api/auth/device/code"] = {**CODE, "expires_in": 12}
    waits = Waits()
    ran = se(["login", "--json"], home=tmp_path, api=api, env=SCREEN, waits=waits)
    assert (ran.code, ran.error()["code"]) == (3, "login_expired")
    assert sum(waits.slept) >= 12 and len(api.bodies("POST", "/api/auth/device/token")) == len(waits.slept)


def test_a_sign_in_service_that_answers_out_of_contract_is_its_fault(tmp_path):
    incomplete = device_api()
    incomplete.routes["POST /api/auth/device/code"] = {key: value for key, value in CODE.items() if key != "interval"}
    ran = se(["login", "--json"], home=tmp_path, api=incomplete, env=SCREEN)
    assert (ran.code, ran.error()["code"]) == (5, "invalid_response")
    # An error the grant does not define is not waited out.
    broken = device_api(httpx.Response(400, json={"error": "invalid_grant"}))
    ran = se(["login", "--json"], home=tmp_path, api=broken, env=SCREEN)
    assert ran.code == 4 and not config_of(tmp_path).exists()


def test_the_key_is_named_after_this_computer_within_the_platforms_64_characters(tmp_path, monkeypatch):
    monkeypatch.setattr("socket.gethostname", lambda: "build-runner-" + "x" * 80)
    api = device_api({"access_token": ACCESS, "token_type": "Bearer", "expires_in": 1800})
    assert se(["login"], home=tmp_path, api=api, env=SCREEN).code == 0
    [body] = api.bodies("POST", "/v1/accounts/personal/api-keys")
    assert body["name"] == ("se · build-runner-" + "x" * 80)[:64] and len(body["name"]) == 64


def test_a_used_sign_in_cannot_create_a_key(tmp_path):
    api = device_api({"access_token": ACCESS, "token_type": "Bearer", "expires_in": 600})
    api.routes["POST /v1/accounts/personal/api-keys"] = error(401, "unauthenticated")
    ran = se(["login", "--json"], home=tmp_path, api=api, env=SCREEN)
    assert (ran.code, ran.error()["code"]) == (3, "unauthenticated")
    assert not config_of(tmp_path).exists()


def test_login_with_se_key_at_a_named_site_checks_that_key_and_never_signs_in_in_the_browser(tmp_path):
    api = FakeApi({"GET /v1/accounts/current": account()})
    waits = Waits()
    ran = se(["login", "--json"], home=tmp_path, api=api, env={"SE_API": API, "SE_KEY": KEY, **SCREEN}, waits=waits)
    assert ran.code == 0, ran.err
    assert [request.url.path for request in api.sent] == ["/v1/accounts/current"] and waits.opened == []
    assert ran.json()["key_from"] == "SE_KEY"
    assert json.loads(config_of(tmp_path).read_text())["key"] == KEY


def test_login_hides_the_flags_for_a_site_of_ones_own(tmp_path):
    shown = se(["login", "--help"], home=tmp_path, env={}).out
    assert "--key" in shown and "--service" not in shown and "--console" not in shown


def test_logout_revokes_the_saved_key_then_removes_only_the_key(tmp_path):
    config = config_of(tmp_path)
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({"api": API, "key": KEY, "console": "https://console.test"}))
    api = FakeApi({"DELETE /v1/accounts/current/api-keys/self": httpx.Response(204)})
    ran = se(["logout"], home=tmp_path, api=api, env={})
    assert ran.code == 0, ran.err
    assert api.sent[0].headers["authorization"] == f"Bearer {KEY}"
    assert json.loads(config.read_text()) == {"api": API, "console": "https://console.test"}
    assert ran.out == f"Logged out: the key was revoked and removed from {config}\n"
    again = se(["logout", "--json"], home=tmp_path, api=api, env={})
    assert (again.code, again.json()) == (0, {"revoked": False, "removed": False}) and len(api.sent) == 1


def test_logout_of_a_key_the_service_no_longer_takes_still_removes_it_and_says_so(tmp_path):
    config = config_of(tmp_path)
    config.parent.mkdir(parents=True)
    # The platform answers a revoked or expired key with 401 invalid_api_key.
    for answer in (error(401, "invalid_api_key"), error(401, "unauthenticated")):
        config.write_text(json.dumps({"api": API, "key": KEY}))
        api = FakeApi({"DELETE /v1/accounts/current/api-keys/self": answer})
        ran = se(["logout", "--json"], home=tmp_path, api=api, env={})
        assert (ran.code, ran.json()["revoked"], ran.json()["removed"]) == (0, "already_invalid", True)
        assert "key" not in json.loads(config.read_text())
    config.write_text(json.dumps({"api": API, "key": KEY}))
    said = se(["logout"], home=tmp_path, api=FakeApi({"DELETE /v1/accounts/current/api-keys/self": error(401, "invalid_api_key")}), env={})
    assert said.out == f"Logged out: the service no longer accepted the key (it was already revoked or expired); removed it from {config}\n"


def test_logout_with_a_key_that_may_not_revoke_itself_keeps_it(tmp_path):
    # A member's or a sandbox's key, or a signed-in session: 403 forbidden.
    config = config_of(tmp_path)
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({"api": API, "key": KEY}))
    api = FakeApi({"DELETE /v1/accounts/current/api-keys/self": error(403, "forbidden", "only an account API key can revoke itself")})
    ran = se(["logout", "--json"], home=tmp_path, api=api, env={})
    assert (ran.code, ran.error()["code"]) == (4, "forbidden")
    assert json.loads(config.read_text())["key"] == KEY


def test_logout_that_cannot_reach_the_service_keeps_the_key(tmp_path):
    config = config_of(tmp_path)
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({"api": API, "key": KEY}))
    api = FakeApi({"DELETE /v1/accounts/current/api-keys/self": error(503, "platform_unavailable")})
    ran = se(["logout", "--json"], home=tmp_path, api=api, env={})
    assert (ran.code, ran.error()["code"]) == (5, "platform_unavailable")
    assert json.loads(config.read_text())["key"] == KEY


def test_logout_of_se_key_revokes_it_and_says_to_unset_it(tmp_path):
    api = FakeApi({"DELETE /v1/accounts/current/api-keys/self": httpx.Response(204)})
    ran = se(["logout"], home=tmp_path, api=api)
    assert (ran.code, ran.out) == (0, "The key in SE_KEY was revoked; unset SE_KEY on this computer\n")
    assert not config_of(tmp_path).exists()


def test_whoami_lines_its_values_up_in_either_language(tmp_path):
    api = FakeApi({"GET /v1/accounts/current": account()})
    env = {"SE_API": API, "SE_KEY": KEY, "SE_EVAL_API": "https://eval.test"}
    english = se(["whoami"], home=tmp_path, api=api, env=env).out.splitlines()
    assert english == ["Account  Acme", f"Address  {API} (from SE_API)", "  eval   https://eval.test", "Key      from SE_KEY"]
    chinese = se(["whoami"], home=tmp_path, api=api, env={**env, "LC_ALL": "zh_CN.UTF-8"}).out.splitlines()
    # 接入地址 is 8 columns wide on a terminal; every value starts at column 10.
    assert chinese == ["账户      Acme", f"接入地址  {API}（来自 SE_API）", "  eval    https://eval.test", "密钥      来自 SE_KEY"]


def test_credits_shows_the_balance_and_says_when_usage_ran_past_it(tmp_path):
    api = FakeApi({"GET /v1/credits/balance": [{"account_id": "acct_1", "available_micro_credits": 12_500_000},
                                               {"account_id": "acct_1", "available_micro_credits": -250_000}]})
    assert se(["credits"], home=tmp_path, api=api).out == "Available: 12.5 credits\n"
    assert se(["credits"], home=tmp_path, api=api).out == "Available: -0.25 credits\nUsage ran past the balance; the next top-up pays it back first\n"
    as_json = se(["credits", "--json"], home=tmp_path, api=FakeApi({"GET /v1/credits/balance": {"account_id": "acct_1", "available_micro_credits": 7}}))
    assert as_json.json() == {"account_id": "acct_1", "available_micro_credits": 7}
