"""What a person sees: the language follows the system, a wrong word gets a suggestion, `se` never
asks for anything (agents drive it), and colour and tables appear only on a terminal."""

import argparse
import io
import json
import sys
from pathlib import Path

import pytest
from se_fake import KEY, QUICK_PATIENCE, QUICK_RETRY, FakeApi, account, error, se
from superevolve import i18n
from superevolve.cli import MOVED, build_parser, main
from superevolve.output import Output, Table, plain_table

ZH = {"LC_ALL": "zh_CN.UTF-8"}


class Terminal(io.StringIO):
    """A stream a person reads: what se treats as a TTY."""

    def isatty(self) -> bool:
        return True


def test_the_language_follows_the_locale_and_codes_never_change(tmp_path):
    english = se(["logincd"], home=tmp_path, env={})
    chinese = se(["logincd"], home=tmp_path, env=ZH)
    # One label before the message, never "se: se ..." (the message names the command itself).
    assert english.err == 'Error: unknown command "logincd" for "se" (usage)\n  Did you mean se login?\n'
    assert chinese.err == "错误：se 没有 logincd 这个命令（usage）\n  你是想用 se login 吗？\n"
    assert english.code == chinese.code == 2
    as_json = [json.loads(se(["--json", "logincd"], home=tmp_path, env=env).err)["error"] for env in ({}, ZH)]
    assert [body["code"] for body in as_json] == ["usage", "usage"]
    assert [body["hint"] for body in as_json] == ["Did you mean se login?", "你是想用 se login 吗？"]


def test_lang_counts_unless_a_locale_is_set_on_purpose(tmp_path):
    assert "Did you mean" in se(["logincd"], home=tmp_path, env={"LANG": "en_US.UTF-8"}).err
    assert "你是想用" in se(["logincd"], home=tmp_path, env={"LANG": "zh_CN.UTF-8"}).err
    assert "Did you mean" in se(["logincd"], home=tmp_path, env={"LANG": "zh_CN.UTF-8", "LC_ALL": "C"}).err
    assert "你是想用" in se(["logincd"], home=tmp_path, env={"LANG": "en_US.UTF-8", "LC_MESSAGES": "zh_TW.UTF-8"}).err


def test_on_macos_the_system_language_wins_over_the_lang_the_terminal_sets(tmp_path, monkeypatch):
    monkeypatch.setattr(i18n.sys, "platform", "darwin")
    monkeypatch.setattr(i18n, "_macos_language", lambda: "zh-Hans-CN")
    assert "你是想用" in se(["logincd"], home=tmp_path, env={"LANG": "en_US.UTF-8"}).err
    assert "Did you mean" in se(["logincd"], home=tmp_path, env={"LANG": "en_US.UTF-8", "LC_ALL": "en_US.UTF-8"}).err
    monkeypatch.setattr(i18n, "_macos_language", lambda: "en-US")
    assert "Did you mean" in se(["logincd"], home=tmp_path, env={"LANG": "zh_CN.UTF-8"}).err


@pytest.mark.skipif(sys.platform != "darwin", reason="CoreFoundation is macOS's")
def test_macos_gives_its_preferred_language(monkeypatch):
    monkeypatch.undo()
    assert i18n._macos_language()


def test_help_speaks_the_language_too(tmp_path):
    english, chinese = se(["--help"], home=tmp_path, env={}), se(["--help"], home=tmp_path, env=ZH)
    assert english.out.startswith("Usage: se ") and "\nCommands:\n" in english.out and "\nOptions:\n" in english.out
    assert chinese.out.startswith("用法：se ") and "\n命令:\n" in chinese.out and "\n选项:\n" in chinese.out
    assert "sign in: in the browser, or with an API key; the key is checked and saved" in " ".join(english.out.split())
    assert "登录：在浏览器里登录，或用 API 密钥；密钥核对后保存" in chinese.out


def test_argparse_own_mistakes_are_said_in_the_language(tmp_path):
    assert se(["eval", "run"], home=tmp_path, env={}).err.startswith("Error: missing BENCHMARK[@VERSION] (usage)\n  See se eval run --help\n")
    assert se(["eval", "run"], home=tmp_path, env=ZH).err.startswith("错误：缺少 BENCHMARK[@VERSION]（usage）\n  用法见 se eval run --help\n")
    assert se(["benchmark", "list", "--bogus"], home=tmp_path, env={}).err.startswith("Error: unknown arguments: --bogus (usage)")


def test_a_wrong_choice_names_the_closest_one(tmp_path):
    ran = se(["eval", "run", "bench", "--type", "agnet"], home=tmp_path, env={})
    assert ran.err.startswith("Error: -t/--type cannot be agnet; it is one of nop, oracle, agent (usage)\n  Did you mean agent?\n")


def test_an_earlier_name_of_a_command_leads_to_the_one_that_does_its_work(tmp_path):
    for argv, now in ((["dataset", "list"], "se benchmark"), (["run", "bench"], "se eval run"), (["skill", "install"], "se agent setup"),
                      (["benchmark", "author", "publish", "job_1"], "se benchmark push")):
        assert f"Did you mean {now}?" in se(argv, home=tmp_path, env={}).err
    # Each leads to a command there is, from a name there is not.
    for (prog, word), now in MOVED.items():
        choices = {"se": build_parser()}
        for path in (f"{prog} {word}", now):
            parser = choices["se"]
            words = path.split()[1:]
            for number, part in enumerate(words):
                found = next(dict(action.choices) for action in parser._actions if isinstance(action, argparse._SubParsersAction))
                if path == now:
                    assert part in found, now
                elif number == len(words) - 1:
                    assert part not in found, path
                parser = found.get(part, parser)


def test_login_refuses_a_key_with_spaces_before_asking_the_service(tmp_path):
    api = FakeApi({"GET /v1/accounts/current": account()})
    pasted = se(["login", "--key", "-"], home=tmp_path, api=api, env={}, stdin="export SE_KEY=se_abc\n")
    empty = se(["login", "--key", "-"], home=tmp_path, api=api, env={}, stdin="\n")
    assert (pasted.code, empty.code, api.sent) == (2, 2, [])
    assert "the API key has a space or a line break in it: give the key alone" in pasted.err
    assert "the API key is empty" in empty.err


def test_login_with_no_address_anywhere_signs_in_to_the_hosted_superevolve(tmp_path):
    api = FakeApi({"GET /v1/accounts/current": account()})
    ran = se(["login", "--key", "-"], home=tmp_path, api=api, env={}, stdin=f"{KEY}\n")
    assert ran.code == 0, ran.err
    assert api.sent[0].url.host == "platform.superevolve.ai"
    saved = json.loads((tmp_path / ".config" / "superevolve" / "config.json").read_text())
    assert saved == {"api": "https://platform.superevolve.ai", "key": KEY, "console": "https://www.superevolve.ai",
                     "services": {"eval": "https://eval.superevolve.ai", "autobench": "https://www.superevolve.ai/autobench",
                                  "molt": "https://www.superevolve.ai/molt", "sessions": "https://www.superevolve.ai/api/flame"}}
    assert ran.out.startswith("✓ Logged in to https://platform.superevolve.ai as Acme\n")
    api.routes["GET /v1/models/bridges"] = {"models": []}
    assert se(["bridge", "list", "--json"], home=tmp_path, api=api, env={}).code == 0
    assert str(api.sent[-1].url) == "https://eval.superevolve.ai/v1/models/bridges"


def test_login_never_sends_a_key_from_the_environment_to_a_host_nobody_named(tmp_path):
    api = FakeApi({"GET /v1/accounts/current": account()})
    ran = se(["login", "--json"], home=tmp_path, api=api, env={"SE_KEY": KEY})
    assert (ran.code, ran.error()["code"], api.sent) == (3, "not_configured", [])
    elsewhere = se(["login", "--key", "-", "--json"], home=tmp_path, api=api, env={"SE_EVAL_API": "https://eval.test"}, stdin=f"{KEY}\n")
    assert (elsewhere.code, api.sent) == (3, [])


def test_each_subcommand_has_one_options_section(tmp_path):
    for argv in (["runtimes", "--help"], ["eval", "run", "--help"], ["benchmark", "push", "--help"]):
        for env in ({}, ZH):
            shown = se(argv, home=tmp_path, env=env).out
            assert shown.count("\nOptions:\n") + shown.count("\n选项:\n") == 1, (argv, env, shown)


def test_login_never_asks_even_at_a_terminal(tmp_path, monkeypatch):
    def asked(prompt: str, stream: io.TextIOBase) -> str:
        raise AssertionError("se asked for the key")

    monkeypatch.setattr("getpass.getpass", asked)
    api = FakeApi({"GET /v1/accounts/current": account()})
    stdin = Terminal(f"{KEY}\n")
    code = main(["login", "--key", "-", "--api", "https://api.test"], environ={}, home=tmp_path, cwd=tmp_path, stdin=stdin,
                stdout=io.StringIO(), stderr=Terminal(), transport=api.transport(), poll=0.001, retry=QUICK_RETRY, patience=QUICK_PATIENCE)
    assert code == 0 and api.sent[0].headers["authorization"] == f"Bearer {KEY}"


def test_a_service_message_about_the_bearer_format_is_shown_whole(tmp_path):
    api = FakeApi({"GET /v1/accounts/current": error(401, "unauthenticated", 'the Authorization header must be "Bearer <API key>"')})
    ran = se(["whoami"], home=tmp_path, api=api, env={"SE_API": "https://api.test", "SE_KEY": KEY})
    assert 'must be "Bearer <API key>"' in ran.err
    leaked = FakeApi({"GET /v1/accounts/current": error(401, "unauthenticated", "Bearer se_0123456789abcdef was refused")})
    assert "Bearer *** was refused" in se(["whoami"], home=tmp_path, api=leaked, env={"SE_API": "https://api.test", "SE_KEY": KEY}).err


def test_a_table_pads_by_the_width_a_terminal_gives_each_character():
    table = Table(headers=["Benchmark", "train", "Description"], rows=[["csv-orders", "4", "CSV 订单对账"], ["inkos", "12", ""]], right=frozenset({1}))
    assert plain_table(table) == ["Benchmark   train  Description", "csv-orders      4  CSV 订单对账", "inkos          12"]


def test_colour_and_drawn_tables_only_on_a_terminal():
    piped, terminal = io.StringIO(), Terminal()
    for stream in (piped, terminal):
        out = Output(stream, stream, json_mode=False, quiet=False)
        out.table(Table(headers=["Benchmark", "train"], rows=[["inkos", "4"]], right=frozenset({1}), notes=["* held out"]))
        from superevolve.errors import CliError
        out.error(CliError("usage", "unknown command", 2, extra={"hint": "Did you mean se login?"}))
    assert "\x1b[" not in piped.getvalue() and piped.getvalue().startswith("Benchmark  train\ninkos          4\n* held out\nError: unknown command (usage)\n")
    assert "\x1b[" in terminal.getvalue() and "Error: " in terminal.getvalue() and "Did you mean se login?" in terminal.getvalue()


def test_a_download_draws_a_bar_only_on_a_terminal():
    piped, terminal = io.StringIO(), Terminal()
    for stream in (piped, terminal):
        with Output(stream, stream, json_mode=False, quiet=False).download("Downloading se 9.9.9…") as told:
            if told is not None:
                told(5, 10)
    assert piped.getvalue() == "Downloading se 9.9.9…\n"
    assert "\x1b[" in terminal.getvalue() and "5/10 bytes" in terminal.getvalue()


def test_the_catalog_is_in_step_with_the_source():
    import subprocess

    ran = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[2] / "scripts" / "catalog.py"), "--check"], capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
