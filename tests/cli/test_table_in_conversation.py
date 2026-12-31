"""A table made in a conversation in the cloud is opened in the console: no page of that computer opens for anybody."""

from types import SimpleNamespace

from superevolve.config import Settings
from superevolve.output import Result
from superevolve.side_panel import open_comparison


def linked(tmp_path, data, **environ):
    environ = {"SE_SESSION_ID": "sess_1", **environ}
    settings = Settings(tmp_path / "config.json", {}, api="https://eval.test", console="https://console.test/", key="se_key")
    context = SimpleNamespace(environ=environ, settings=settings, home=tmp_path)
    result = Result(data=data)
    open_comparison(context, result, "")
    return result.data.get("url")


def test_the_link_is_of_the_console_and_names_the_table(tmp_path):
    assert linked(tmp_path, {"task_id": "opening"}, SE_WORKSPACE_ID="ws_1") == "https://console.test/console/flame/sess_1?panel=table&table=opening&workspace_id=ws_1"


def test_a_table_the_workspace_does_not_have_gets_no_link(tmp_path):
    assert linked(tmp_path, {"task_id": "opening", "workspace_reached": False}) is None
