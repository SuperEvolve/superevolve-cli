"""se login in the browser (the OAuth device grant, RFC 8628), se logout, whoami and credits, as a
person or an agent drives them: nothing is ever asked, and no key or token is ever printed."""

import json
import platform
import socket

import httpx
from se_fake import API, KEY, FakeApi, Waits, account, error, se

from superevolve import __version__

CODE = {"device_code": "dev-secret-code", "user_code": "WDJB-MJHT", "verification_uri": "https://www.superevolve.ai/device",
        "verification_uri_complete": "https://www.superevolve.ai/device?user_code=WDJB-MJHT", "expires_in": 1800, "interval": 5}
ACCESS = "device-access-token-0123456789"
NEW_KEY = "se_personal_0123456789abcdef"
CREATED = {"key_id": "key_1", "key": NEW_KEY, "name": "se · host", "eval_splits": None, "models": True, "approves_versions": False,
           "cli_env": {"SE_API": "https://platform.superevolve.ai", "SE_EVAL_API": "https://eval.superevolve.ai",
                       "SE_AUTOBENCH_API": "https://www.superevolve.ai/autobench", "SE_MOLT_API": "https://www.superevolve.ai/molt"},
           "model_base_url": "https://platform.superevolve.ai/v1", "account": {"account_id": "acct_1", "name": "Acme"},
           "user": {"email": "ada@example.com"}}
# A browser to open the page in, wherever the tests run.
SCREEN = {"DISPLAY": ":0"}
# What the device page shows as the program asking to sign in.
USER_AGENT = f"se/{__version__} ({platform.system()} {platform.machine()})"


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
    # Every request names se, its version and this computer's system, not the HTTP library.
    assert {request.headers["user-agent"] for request in api.sent} == {USER_AGENT}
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
    assert ("Notice: the sign-in page is open in your browser. Check that it shows the code WDJB-MJHT, then approve.\n"
            "  https://www.superevolve.ai/device?user_code=WDJB-MJHT\n") in ran.err
    # Who approved the sign-in comes first, so a code someone else approved shows an unfamiliar email;
    # the account shows its name only: no type, slug or id.
    assert ran.out.startswith("✓ Signed in as ada@example.com (account Acme) at https://platform.superevolve.ai\n")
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
    assert body["user"] == {"email": "ada@example.com"}
    assert NEW_KEY not in ran.out + ran.err


def test_a_browser_that_does_not_open_leaves_the_link_to_open_by_hand(tmp_path):
    api = device_api({"access_token": ACCESS, "token_type": "Bearer", "expires_in": 600})
    waits = Waits(opens=False)
    ran = se(["login"], home=tmp_path, api=api, env=SCREEN, waits=waits)
    assert ran.code == 0, ran.err
    assert waits.opened == [CODE["verification_uri_complete"]]
    # The link to open carries the code; the code is shown too, to compare with the page.
    assert "open this page to sign in. Check that it shows the code WDJB-MJHT, then approve.\n  https://www.superevolve.ai/device?user_code=WDJB-MJHT\n" in ran.err
    assert "is open in your browser" not in ran.err
    over_ssh = se(["login"], home=tmp_path / "ssh", api=device_api({"access_token": ACCESS, "token_type": "Bearer", "expires_in": 600}),
                  env={"SSH_CONNECTION": "10.0.0.1 22 10.0.0.2 22", "LC_ALL": "zh_CN.UTF-8"})
    assert over_ssh.code == 0, over_ssh.err
    assert "提示：打开下面的页面授权。核对页面上的验证码是 WDJB-MJHT，然后点确认。\n  https://www.superevolve.ai/device?user_code=WDJB-MJHT\n" in over_ssh.err
    assert over_ssh.out.startswith("✓ 已登录为 ada@example.com（账户 Acme），站点 https://platform.superevolve.ai\n")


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


def test_a_sign_in_service_that_answers_out_of_contract_is_its_fault_and_nothing_is_opened(tmp_path):
    for broken in ({key: value for key, value in CODE.items() if key != "interval"}, {**CODE, "interval": 0}, {**CODE, "expires_in": 0},
                   {**CODE, "verification_uri_complete": "file:///etc/passwd"}):
        api = device_api()
        api.routes["POST /api/auth/device/code"] = broken
        waits = Waits()
        ran = se(["login", "--json"], home=tmp_path, api=api, env=SCREEN, waits=waits)
        assert (ran.code, ran.error()["code"], waits.opened, waits.slept) == (5, "invalid_response", [], []), broken


def test_an_oauth_error_the_sign_in_does_not_wait_out_keeps_the_services_words(tmp_path):
    refused = device_api()
    refused.routes["POST /api/auth/device/code"] = httpx.Response(400, json={"error": "invalid_client", "error_description": "unknown client se-cli"})
    ran = se(["login", "--json"], home=tmp_path, api=refused, env=SCREEN)
    assert (ran.code, ran.error()["code"], ran.error()["oauth_error"]) == (3, "login_failed", "invalid_client")
    assert ran.error()["message"] == "the sign-in service refused the sign-in (invalid_client): unknown client se-cli"
    broken = device_api(grant("authorization_pending"), httpx.Response(400, json={"error": "invalid_grant"}))
    ran = se(["login", "--json"], home=tmp_path, api=broken, env=SCREEN)
    assert (ran.code, ran.error()["code"], ran.error()["message"]) == (3, "login_failed", "the sign-in service refused the sign-in (invalid_grant): invalid_grant")
    assert not config_of(tmp_path).exists()


def test_login_with_a_saved_key_checks_it_and_creates_no_other(tmp_path):
    config = config_of(tmp_path)
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({"api": API, "key": KEY}))
    api = device_api({"access_token": ACCESS, "token_type": "Bearer", "expires_in": 1800})
    waits = Waits()
    ran = se(["login", "--json"], home=tmp_path, api=api, env=SCREEN, waits=waits)
    assert ran.code == 0, ran.err
    assert [request.url.path for request in api.sent] == ["/v1/accounts/current"] and waits.opened == []
    assert (ran.json()["key_from"], json.loads(config.read_text())["key"]) == ("config", KEY)


def test_login_with_a_saved_key_the_service_no_longer_takes_signs_in_again_and_says_so(tmp_path):
    config = config_of(tmp_path)
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({"api": API, "key": KEY}))
    api = device_api({"access_token": ACCESS, "token_type": "Bearer", "expires_in": 1800})
    api.routes["GET /v1/accounts/current"] = [error(401, "invalid_api_key"), account()]
    ran = se(["login"], home=tmp_path, api=api, env=SCREEN)
    assert ran.code == 0, ran.err
    assert ran.out.startswith("The saved key was no longer accepted; signed in again with a new key\n"
                              "✓ Signed in as ada@example.com (account Acme) at https://api.test\n")
    assert json.loads(config.read_text())["key"] == NEW_KEY
    # Any other failure is not a reason to sign in again.
    config.write_text(json.dumps({"api": API, "key": KEY}))
    down = device_api()
    down.routes["GET /v1/accounts/current"] = error(503, "platform_unavailable")
    ran = se(["login", "--json"], home=tmp_path, api=down, env=SCREEN)
    assert (ran.code, ran.error()["code"]) == (5, "platform_unavailable") and not down.bodies("POST", "/api/auth/device/code")


def test_the_key_is_named_after_this_computer_within_the_platforms_64_characters(tmp_path, monkeypatch):
    monkeypatch.setattr("socket.gethostname", lambda: "build-runner-" + "x" * 80)
    api = device_api({"access_token": ACCESS, "token_type": "Bearer", "expires_in": 1800})
    assert se(["login"], home=tmp_path, api=api, env=SCREEN).code == 0
    [body] = api.bodies("POST", "/v1/accounts/personal/api-keys")
    assert body["name"] == ("se · build-runner-" + "x" * 80)[:64] and len(body["name"]) == 64


def test_a_created_key_without_the_person_who_approved_it_is_the_platforms_fault_and_nothing_is_saved(tmp_path):
    for user in (None, {}, {"email": ""}):
        api = device_api({"access_token": ACCESS, "token_type": "Bearer", "expires_in": 600})
        created = {name: value for name, value in CREATED.items() if name != "user"} | ({"user": user} if user is not None else {})
        api.routes["POST /v1/accounts/personal/api-keys"] = httpx.Response(201, json=created)
        ran = se(["login", "--json"], home=tmp_path, api=api, env=SCREEN)
        assert (ran.code, ran.error()["code"], ran.error()["fields"]) == (5, "invalid_response", ["key", "user.email"])
        assert not config_of(tmp_path).exists() and NEW_KEY not in ran.out + ran.err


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
    assert (again.code, again.json()["revoked"], again.json()["removed"], len(api.sent)) == (0, False, False, 1)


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


def test_logout_revokes_only_the_saved_key_at_the_saved_address(tmp_path):
    config = config_of(tmp_path)
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({"api": "https://platform.test", "key": "sk-saved"}))
    api = FakeApi({"DELETE /v1/accounts/current/api-keys/self": httpx.Response(204)})
    # SE_KEY and SE_API name another key and another site: logout revokes the saved key where it was saved.
    ran = se(["logout"], home=tmp_path, api=api, env={"SE_API": "https://elsewhere.test", "SE_KEY": "sk-env"})
    assert ran.code == 0, ran.err
    assert [(r.url.host, r.headers["authorization"]) for r in api.sent] == [("platform.test", "Bearer sk-saved")]
    assert json.loads(config.read_text()) == {"api": "https://platform.test"}
    assert ran.out.splitlines() == [f"Logged out: the key was revoked and removed from {config}",
                                    "SE_KEY is still set on this computer, and se uses that key until you unset it"]
    # A key only in SE_KEY is not se's to revoke.
    only_env = se(["logout", "--json"], home=tmp_path, api=api, env={"SE_API": API, "SE_KEY": KEY})
    assert (only_env.code, only_env.json()["revoked"], only_env.json()["se_key_set"], len(api.sent)) == (0, False, True, 1)


def test_whoami_lines_its_values_up_in_either_language(tmp_path):
    api = FakeApi({"GET /v1/accounts/current": account()})
    env = {"SE_API": API, "SE_KEY": KEY, "SE_EVAL_API": "https://eval.test"}
    english = se(["whoami"], home=tmp_path, api=api, env=env).out.splitlines()
    assert english == ["Account  Acme", f"Address  {API} (from SE_API)", "  eval   https://eval.test", "Key      from SE_KEY"]
    chinese = se(["whoami"], home=tmp_path, api=api, env={**env, "LC_ALL": "zh_CN.UTF-8"}).out.splitlines()
    # 接入地址 is 8 columns wide on a terminal; every value starts at column 10.
    assert chinese == ["账户      Acme", f"接入地址  {API}（来自 SE_API）", "  eval    https://eval.test", "密钥      来自 SE_KEY"]


def test_a_key_the_service_no_longer_takes_says_to_sign_in_again_in_either_language(tmp_path):
    revoked = FakeApi({"GET /v1/accounts/current": error(401, "invalid_api_key", "the API key is unknown, disabled or expired")})
    config_of(tmp_path).parent.mkdir(parents=True)
    config_of(tmp_path).write_text(json.dumps({"api": API, "key": KEY}))
    english = se(["whoami"], home=tmp_path, api=revoked, env={})
    assert english.code == 3
    assert english.err.splitlines()[0] == (
        "Error: the API key se sent no longer works (it was revoked, disabled or expired): run se login to sign in again; "
        "if SE_KEY is set, se sends that key instead, so set it to a working key or unset it (invalid_api_key)")
    chinese = se(["whoami"], home=tmp_path, api=revoked, env={"LC_ALL": "zh_CN.UTF-8"})
    assert chinese.code == 3
    assert chinese.err.splitlines()[0] == (
        "错误：se 使用的 API 密钥已失效（已被撤销、停用或过期）：运行 se login 重新登录；"
        "如果设置了 SE_KEY，se 用的是这个密钥，请换成有效的密钥或取消设置（invalid_api_key）")
    # An agent keeps the code, the request id and the exit code; the words are the same as a person's.
    as_json = se(["whoami", "--json"], home=tmp_path, api=revoked, env={})
    assert as_json.code == 3
    assert (as_json.error()["code"], as_json.error()["request_id"]) == ("invalid_api_key", "req_" + "0" * 32)
    assert "run se login" in as_json.error()["message"]


def test_credits_shows_the_balance_and_says_when_usage_ran_past_it(tmp_path):
    api = FakeApi({"GET /v1/credits/balance": [{"account_id": "acct_1", "available_micro_credits": 12_500_000},
                                               {"account_id": "acct_1", "available_micro_credits": -250_000}]})
    assert se(["credits"], home=tmp_path, api=api).out == "Available: 12.5 credits\n"
    assert se(["credits"], home=tmp_path, api=api).out == "Available: -0.25 credits\nUsage ran past the balance; the next top-up pays it back first\n"
    as_json = se(["credits", "--json"], home=tmp_path, api=FakeApi({"GET /v1/credits/balance": {"account_id": "acct_1", "available_micro_credits": 7}}))
    assert as_json.json() == {"account_id": "acct_1", "available_micro_credits": 7}


def test_auth_whoami_preserves_identity_and_refusal(tmp_path):
    for payload in (account(), httpx.Response(401, json={"error": "unauthorized"})):
        def invoke(prefix):
            return se([*prefix, "whoami", "--json"], home=tmp_path,
                      api=FakeApi({"GET /v1/accounts/current": payload}), env={"SE_KEY": KEY, "SE_API": API})
        primary = invoke([])
        alias = invoke(["auth"])
        assert (alias.code, alias.out, alias.err) == (primary.code, primary.out, primary.err)
        assert alias.code == (0 if isinstance(payload, dict) else 3)


SITE = "https://test.example.com"
SITE_ENV = {"SE_API": "https://test-platform.example.com", "SE_EVAL_API": "https://test-eval.example.com",
            "SE_AUTOBENCH_API": f"{SITE}/autobench", "SE_MOLT_API": f"{SITE}/molt"}
SITE_SERVICES = {"eval": SITE_ENV["SE_EVAL_API"], "autobench": SITE_ENV["SE_AUTOBENCH_API"], "molt": SITE_ENV["SE_MOLT_API"], "sessions": f"{SITE}/api/flame"}


def site_api() -> FakeApi:
    return FakeApi({
        "POST /api/auth/device/code": CODE,
        "POST /api/auth/device/token": {"access_token": ACCESS, "token_type": "Bearer", "expires_in": 600},
        "POST /api/platform/v1/accounts/personal/api-keys": httpx.Response(201, json={**CREATED, "cli_env": SITE_ENV}),
        "GET /v1/accounts/current": account(),
    })


def test_login_at_a_site_replaces_every_address_of_the_site_saved_before(tmp_path):
    config = config_of(tmp_path)
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({"api": API, "key": KEY, "services": {"eval": "https://eval.other"}, "console": "https://www.other"}))
    api, waits = site_api(), Waits()
    ran = se(["login", "--site", f"{SITE}/"], home=tmp_path, api=api, env=SCREEN, waits=waits)
    assert ran.code == 0, ran.err
    # The page opens on the site itself, where the person is signed in.
    assert waits.opened == [f"{SITE}/device?user_code=WDJB-MJHT"]
    assert [request.url.host for request in api.sent] == ["test.example.com"] * 3 + ["test-platform.example.com"]
    # The other site's key goes nowhere.
    assert all(KEY not in request.headers.get("authorization", "") for request in api.sent)
    assert json.loads(config.read_text()) == {"api": SITE_ENV["SE_API"], "key": NEW_KEY, "services": SITE_SERVICES, "console": SITE}


def test_login_again_at_the_same_site_keeps_a_key_that_works_and_replaces_one_that_does_not(tmp_path):
    config = config_of(tmp_path)
    config.parent.mkdir(parents=True)
    saved = {"api": SITE_ENV["SE_API"], "key": KEY, "services": SITE_SERVICES, "console": SITE}
    config.write_text(json.dumps(saved))
    api, waits = site_api(), Waits()
    ran = se(["login", "--site", SITE], home=tmp_path, api=api, env=SCREEN, waits=waits)
    assert ran.code == 0, ran.err
    assert (waits.opened, len(api.sent), json.loads(config.read_text())) == ([], 1, saved)
    api = site_api()
    api.routes["GET /v1/accounts/current"] = [error(401, "invalid_api_key"), account()]
    ran = se(["login", "--site", SITE], home=tmp_path, api=api, env=SCREEN)
    assert ran.code == 0, ran.err
    assert ran.out.startswith("The saved key was no longer accepted")
    assert json.loads(config.read_text()) == {**saved, "key": NEW_KEY}


def test_login_at_a_site_refuses_what_would_point_se_elsewhere(tmp_path):
    for args, env in ((["--key", KEY], {}), (["--api", API], {}), ([], {"SE_KEY": KEY}), ([], {"SE_API": API}), ([], {"SE_EVAL_API": API})):
        api = site_api()
        ran = se(["login", "--json", "--site", SITE, *args], home=tmp_path, api=api, env={**SCREEN, **env})
        assert (ran.code, ran.error()["code"], api.sent) == (2, "usage", []), ran.err
    ran = se(["login", "--json", "--site", f"{SITE}/console"], home=tmp_path, api=site_api(), env=SCREEN)
    assert (ran.code, ran.error()["code"]) == (2, "usage")


def test_a_site_that_does_not_say_its_addresses_saves_nothing(tmp_path):
    for env in (None, {"SE_API": SITE_ENV["SE_API"]}, {**SITE_ENV, "SE_EVAL_API": "file:///x"}):
        api = site_api()
        api.routes["POST /api/platform/v1/accounts/personal/api-keys"] = httpx.Response(201, json={**CREATED, "cli_env": env})
        ran = se(["login", "--json", "--site", SITE], home=tmp_path, api=api, env=SCREEN)
        assert (ran.code, ran.error()["code"]) == (5, "invalid_response"), ran.err
        assert not config_of(tmp_path).exists() and NEW_KEY not in ran.out + ran.err
