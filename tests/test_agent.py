"""Feature 2 agent tests (R24 to R29, L3, L5, L6).

Every test uses the scripted FakeChatModel from tests.fakes. No test calls the
real model, the network or .env.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command
from pydantic import Field

from copilot.agent import TOOL_NAMES, build_agent
from copilot.store import Store
from tests.fakes import FakeChatModel

ROOT = Path(__file__).resolve().parents[1]
TODAY = "2026-12-21"


def make_store() -> Store:
    """A fresh store over the given data, with the store's today."""
    return Store(data_dir=str(ROOT / "data"), today=TODAY)


def make_fake(*replies: Any) -> FakeChatModel:
    """A scripted offline chat model."""
    return FakeChatModel(replies=list(replies))


def tool_call(name: str, call_id: str | None = None, **args: Any) -> AIMessage:
    """One scripted tool call."""
    return AIMessage(
        content="",
        tool_calls=[
            {"name": name, "args": args, "id": call_id or f"call_{name}", "type": "tool_call"}
        ],
    )


def thread(name: str = "chat-1") -> dict[str, Any]:
    """The LangGraph config for one chat."""
    return {"configurable": {"thread_id": name}}


def run(agent: Any, text: str, name: str = "chat-1") -> dict[str, Any]:
    """Send one message to the agent in a chat."""
    return agent.invoke({"messages": [HumanMessage(content=text)]}, config=thread(name))


def resume(agent: Any, decisions: list[dict[str, Any]], name: str = "chat-1") -> dict[str, Any]:
    """Answer a pending approval (batched mode) and continue the same run."""
    return agent.invoke(Command(resume={"decisions": decisions}), config=thread(name))


def tool_message(result: dict[str, Any]) -> ToolMessage:
    """The last tool result of a run."""
    messages = [message for message in result["messages"] if isinstance(message, ToolMessage)]
    assert messages, "the run has no tool message"
    return messages[-1]


def events(path: Path, name: str | None = None) -> list[dict[str, Any]]:
    """The log lines, optionally filtered to one event."""
    lines = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return [line for line in lines if name is None or line["event"] == name]


def run_chat(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    lines: list[str],
    fake: FakeChatModel | None = None,
    factory: Any = None,
) -> str:
    """Run the chat command with scripted input, a temporary data folder and a fake model."""
    from copilot import cli

    monkeypatch.chdir(tmp_path)
    shutil.copytree(ROOT / "data", tmp_path / "data", dirs_exist_ok=True)
    monkeypatch.setenv("STORE_TODAY", TODAY)
    model_factory = factory or (lambda: fake)
    monkeypatch.setattr(cli, "get_model", model_factory)
    answers = iter(lines)

    def scripted_input(prompt: str = "") -> str:
        print(prompt, end="")  # input() shows its prompt; the test should too
        try:
            return next(answers)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", scripted_input)
    cli.main(["chat"])
    return capsys.readouterr().out


@pytest.fixture(autouse=True)
def _logs_in_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test writes its log under tmp_path, never the app's logs folder."""
    monkeypatch.chdir(tmp_path)


class RecordingFake(FakeChatModel):
    """The fake model, also keeping the tools that were bound to it."""

    bound: list[Any] = Field(default_factory=list)

    def bind_tools(self, tools: Any, **kwargs: Any) -> RecordingFake:
        self.bound = list(tools)
        return self


class Recorder:
    """A stdout stand-in that keeps every write, to see if a reply was streamed."""

    def __init__(self) -> None:
        self.writes: list[str] = []

    def write(self, text: str) -> int:
        self.writes.append(text)
        return len(text)

    def flush(self) -> None:
        pass


# R24: the 5 tools


def test_R24a_five_tools_inputs_and_descriptions() -> None:
    """R24-a: exactly 5 tools, exact inputs, a clear description each."""
    fake = RecordingFake(replies=["hi"])
    run(build_agent(fake, make_store()), "hello")

    assert TOOL_NAMES == [
        "get_order",
        "find_products",
        "check_refund",
        "issue_refund",
        "create_ticket",
    ]
    tools = {tool.name: tool for tool in fake.bound}
    assert sorted(tools) == sorted(TOOL_NAMES)
    assert set(tools["get_order"].args) == {"order_id"}
    assert set(tools["find_products"].args) == {"query"}
    assert set(tools["check_refund"].args) == {"order_id", "sku", "reason"}
    assert set(tools["issue_refund"].args) == {"order_id", "sku", "reason"}
    assert set(tools["create_ticket"].args) == {"summary", "category", "priority", "order_id"}
    for tool in tools.values():
        assert tool.description and tool.description.strip()


def test_R24b_get_order_needs_no_approval() -> None:
    """R24-b: get_order runs and never pauses."""
    fake = make_fake(tool_call("get_order", order_id="QB-1001"), "done")
    result = run(build_agent(fake, make_store()), "where is QB-1001?")
    assert "__interrupt__" not in result
    assert "QB-1001" in tool_message(result).content


def test_R24c_find_products_needs_no_approval() -> None:
    """R24-c: find_products runs and never pauses."""
    fake = make_fake(tool_call("find_products", query="milk"), "done")
    result = run(build_agent(fake, make_store()), "do you have milk?")
    assert "__interrupt__" not in result
    assert "F-102" in tool_message(result).content


def test_R24d_check_refund_needs_no_approval() -> None:
    """R24-d: check_refund runs and never pauses."""
    fake = make_fake(
        tool_call("check_refund", order_id="QB-1001", sku="F-102", reason="damaged"), "done"
    )
    result = run(build_agent(fake, make_store()), "can I refund the milk?")
    assert "__interrupt__" not in result
    assert "520" in tool_message(result).content


def test_R24e_issue_refund_pauses_for_staff(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """R24-e: the pause shows order, item, reason and the store's amount."""
    fake = make_fake(
        tool_call("issue_refund", order_id="QB-1001", sku="F-102", reason="damaged"),
        "Refund done.",
    )
    out = run_chat(monkeypatch, tmp_path, capsys, ["refund my milk", "a", "exit"], fake)
    assert "QB-1001" in out
    assert "F-102" in out
    assert "damaged" in out
    assert "520" in out
    assert "Refund done." in out


def test_R24f_approved_refund_is_paid(tmp_path: Path) -> None:
    """R24-f: nothing is paid before approval; approval pays it."""
    store = make_store()
    fake = make_fake(
        tool_call("issue_refund", order_id="QB-1001", sku="F-102", reason="damaged"),
        "Refund done.",
    )
    agent = build_agent(fake, store, log_path=str(tmp_path / "l.jsonl"))

    result = run(agent, "refund it")
    assert "__interrupt__" in result
    assert store.list_refunds() == []

    resume(agent, [{"type": "approve"}])
    refunds = store.list_refunds()
    assert len(refunds) == 1
    assert refunds[0]["refund_id"] == "RF-0001"
    assert refunds[0]["amount"] == 520


def test_R24g_rejected_refund_is_not_paid(tmp_path: Path) -> None:
    """R24-g: a rejection pays nothing and the customer hears it politely."""
    store = make_store()
    fake = make_fake(
        tool_call("issue_refund", order_id="QB-1001", sku="F-102", reason="damaged"),
        "I'm sorry, that refund cannot be paid.",
    )
    agent = build_agent(fake, store, log_path=str(tmp_path / "l.jsonl"))

    run(agent, "refund it")
    result = resume(agent, [{"type": "reject", "message": "the milk was not damaged"}])
    assert store.list_refunds() == []
    assert "sorry" in str(result["messages"][-1].content).lower()


def test_R24h_create_ticket_needs_no_approval() -> None:
    """R24-h: create_ticket runs and never pauses."""
    fake = make_fake(
        tool_call(
            "create_ticket",
            summary="Refund not received",
            category="refund",
            priority="normal",
            order_id="QB-1001",
        ),
        "done",
    )
    result = run(build_agent(fake, make_store()), "make a ticket")
    assert "__interrupt__" not in result
    assert "T-0001" in tool_message(result).content


def test_R24i_unknown_order_is_ok_true(tmp_path: Path) -> None:
    """R24-i: an unknown order is a normal answer with ok true."""
    log = tmp_path / "l.jsonl"
    fake = make_fake(tool_call("get_order", order_id="QB-9999"), "Not found.")
    result = run(build_agent(fake, make_store(), log_path=str(log)), "check QB-9999")
    assert "not found" in tool_message(result).content.lower()
    assert events(log, "tool_call")[0]["ok"] is True


def test_R24j_rejected_refund_logs_only_approval(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """R24-j: a rejection writes no tool_call, pays nothing and uses no number."""
    fake = make_fake(
        tool_call("issue_refund", order_id="QB-1001", sku="F-102", reason="damaged"),
        "I'm sorry, that refund cannot be paid.",
    )
    run_chat(
        monkeypatch,
        tmp_path,
        capsys,
        ["refund it", "r", "the milk was not damaged", "exit"],
        fake,
    )
    log = tmp_path / "logs" / "copilot.jsonl"
    refund_calls = [line for line in events(log, "tool_call") if line.get("tool") == "issue_refund"]
    assert refund_calls == []
    assert len(events(log, "approval")) == 1

    # The rejected line used no number: the next approved refund is RF-0001.
    store = make_store()
    agent_log = str(tmp_path / "agent.jsonl")
    agent = build_agent(
        make_fake(
            tool_call("issue_refund", order_id="QB-1001", sku="F-102", reason="damaged"),
            "I'm sorry, that refund cannot be paid.",
        ),
        store,
        log_path=agent_log,
    )
    run(agent, "refund it")
    resume(agent, [{"type": "reject", "message": "the milk was not damaged"}])
    assert store.list_refunds() == []

    next_agent = build_agent(
        make_fake(
            tool_call("issue_refund", order_id="QB-1001", sku="F-102", reason="damaged"),
            "Refund done.",
        ),
        store,
        log_path=agent_log,
    )
    run(next_agent, "refund it", name="chat-2")
    resume(next_agent, [{"type": "approve"}], name="chat-2")
    assert store.list_refunds()[0]["refund_id"] == "RF-0001"


# R25: instructions and behaviour


def instructions(fake: FakeChatModel) -> str:
    """The system message the agent sent to the model."""
    run(build_agent(fake, make_store()), "hello")
    system = fake.calls[0][0]
    assert system.type == "system"
    return str(system.content)


def test_R25a_instructions_have_policies_and_today() -> None:
    """R25-a: the instructions contain the whole policies text and today's date."""
    text = instructions(make_fake("hi"))
    policies = (ROOT / "data" / "policies.md").read_text(encoding="utf-8").strip()
    assert policies in text
    assert TODAY in text


def test_R25b_instructions_say_never_invent_order_facts() -> None:
    """R25-b: the never-invent sentence is in the instructions."""
    assert "Use a tool for every order fact. Never invent an order fact." in instructions(make_fake("hi"))


def test_R25c_instructions_say_check_before_promising() -> None:
    """R25-c: the check-before-promising sentence is in the instructions."""
    assert "Check a refund before you promise it." in instructions(make_fake("hi"))


def test_R25d_instructions_say_customer_language() -> None:
    """R25-d: the customer-language sentence is in the instructions."""
    assert (
        "Reply in the customer's language: English, Urdu or Roman Urdu."
        in instructions(make_fake("hi"))
    )


def test_R25e_instructions_say_quickbasket_only() -> None:
    """R25-e: the QuickBasket-only sentence is in the instructions."""
    assert "Talk only about QuickBasket." in instructions(make_fake("hi"))


def test_R25f_instructions_say_create_a_ticket() -> None:
    """R25-f: the create-a-ticket sentence is in the instructions."""
    assert "Create a ticket when you cannot solve a problem." in instructions(make_fake("hi"))


# R26: memory


def test_R26a_second_message_sees_the_first() -> None:
    """R26-a: the second turn carries the first message and its reply."""
    fake = make_fake("Order QB-1001 is delivered.", "Its status is delivered.")
    agent = build_agent(fake, make_store())
    run(agent, "my order is QB-1001")
    run(agent, "what is its status?")
    second_call = [str(message.content) for message in fake.calls[1]]
    assert "my order is QB-1001" in second_call
    assert "Order QB-1001 is delivered." in second_call


def test_R26b_two_chats_share_nothing() -> None:
    """R26-b: chat B never sees chat A's messages."""
    fake = make_fake("first reply", "second reply")
    agent = build_agent(fake, make_store())
    run(agent, "my order is QB-1001", name="chat-1")
    run(agent, "hello", name="chat-2")
    second_call = " ".join(str(message.content) for message in fake.calls[1])
    assert "QB-1001" not in second_call


def test_R26c_new_starts_a_fresh_chat(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """R26-c: after `new`, the next chat has no memory of the old one."""
    fake = make_fake("first reply", "second reply")
    run_chat(
        monkeypatch,
        tmp_path,
        capsys,
        ["my order is QB-1001", "new", "hello", "exit"],
        fake,
    )
    after_new = " ".join(str(message.content) for message in fake.calls[1])
    assert "QB-1001" not in after_new


# R27: the terminal chat


def test_R27a_tool_steps_then_one_reply(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """R27-a: each tool is shown as it runs, and the reply prints once at the end."""
    fake = make_fake(
        tool_call("get_order", order_id="QB-1001"),
        tool_call("find_products", query="milk"),
        "final answer",
    )
    out = run_chat(monkeypatch, tmp_path, capsys, ["hello", "exit"], fake)
    assert out.index("[tool] get_order") < out.index("[tool] find_products")
    assert out.index("[tool] find_products") < out.index("final answer")
    assert out.count("final answer") == 1


def test_R27b_new_and_exit_commands(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """R27-b: new and exit are commands, not messages for the model."""
    fake = make_fake()
    run_chat(monkeypatch, tmp_path, capsys, ["new", "exit"], fake)
    assert fake.calls == []
    log = tmp_path / "logs" / "copilot.jsonl"
    assert not log.exists() or events(log, "message_in") == []


def test_R27d_reply_prints_whole_at_the_end(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """R27-d: the reply is one print, not one write per word."""
    reply = "This is the whole reply, printed only once at the end."
    fake = make_fake(reply)
    recorder = Recorder()
    monkeypatch.setattr("sys.stdout", recorder)
    run_chat(monkeypatch, tmp_path, capsys, ["hello", "exit"], fake)
    assert sum(1 for write in recorder.writes if reply in write) == 1


def test_R27e_terminal_edge_cases_do_not_crash(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """R27-e: empty line, Ctrl+C, Ctrl+D, capitals, a bad answer and two refunds."""
    from copilot import cli

    # An empty line is ignored and commands ignore capitals.
    fake = make_fake("hi")
    run_chat(monkeypatch, tmp_path, capsys, ["", "NEW", "hello", "Exit"], fake)
    assert len(fake.calls) == 1

    # Ctrl+C and Ctrl+D end the program cleanly.
    for stop_error in (KeyboardInterrupt, EOFError):

        def stop(prompt: str = "", error: type[BaseException] = stop_error) -> str:
            raise error

        monkeypatch.setattr("builtins.input", stop)
        cli.main(["chat"])
    capsys.readouterr()

    # A wrong answer at the approval prompt is asked again, and no decision is taken.
    shutil.rmtree(tmp_path / "logs", ignore_errors=True)
    fake = make_fake(
        tool_call("issue_refund", order_id="QB-1001", sku="F-102", reason="damaged"),
        "Refund done.",
    )
    out = run_chat(monkeypatch, tmp_path, capsys, ["refund it", "x", "a", "exit"], fake)
    assert out.lower().count("reject") >= 2
    paid = [line for line in events(tmp_path / "logs" / "copilot.jsonl", "tool_call") if line.get("tool") == "issue_refund"]
    assert len(paid) == 1

    # Two refunds in one turn: both are shown and each is decided.
    shutil.rmtree(tmp_path / "logs", ignore_errors=True)
    two_requests = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "issue_refund",
                "args": {"order_id": "QB-1001", "sku": "F-102", "reason": "damaged"},
                "id": "call_1",
                "type": "tool_call",
            },
            {
                "name": "issue_refund",
                "args": {"order_id": "QB-1001", "sku": "G-201", "reason": "damaged"},
                "id": "call_2",
                "type": "tool_call",
            },
        ],
    )
    fake = make_fake(two_requests, "Both done.")
    out = run_chat(monkeypatch, tmp_path, capsys, ["refund both", "a", "a", "exit"], fake)
    assert "F-102" in out
    assert "G-201" in out
    assert "Both done." in out
    paid = [line for line in events(tmp_path / "logs" / "copilot.jsonl", "tool_call") if line.get("tool") == "issue_refund"]
    assert len(paid) == 2


# R28: broken tools


def test_R28a_broken_tool_apologises_and_chat_continues(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """R28-a: the tool's error message asks for an apology and a ticket offer."""
    store = make_store()

    def boom(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("database down")

    monkeypatch.setattr(store, "get_order", boom)
    fake = make_fake(
        tool_call("get_order", order_id="QB-1001"),
        "I'm sorry, I cannot look that up. Shall I make a ticket?",
        "Here is your answer.",
    )
    agent = build_agent(fake, store)

    result = run(agent, "where is QB-1001?")
    text = str(tool_message(result).content).lower()
    assert "apolog" in text
    assert "ticket" in text
    assert "sorry" in str(result["messages"][-1].content).lower()

    result = run(agent, "hello again")
    assert result["messages"][-1].content == "Here is your answer."


def test_R28b_broken_tool_logs_error_and_does_not_crash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R28-b: a raised tool error becomes an error line, not a crash."""
    store = make_store()

    def boom(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("database down")

    monkeypatch.setattr(store, "get_order", boom)
    log = tmp_path / "l.jsonl"
    fake = make_fake(tool_call("get_order", order_id="QB-1001"), "sorry")
    run(build_agent(fake, store, log_path=str(log)), "where is QB-1001?")

    line = events(log, "error")[0]
    assert line["level"] == "ERROR"
    assert line["where"] == "get_order"
    assert "database down" in line["error"]


def test_R28c_model_error_shows_friendly_message(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """R28-c: a failed model call logs where=model and the chat continues."""
    fake = FakeChatModel(replies=[])
    out = run_chat(monkeypatch, tmp_path, capsys, ["hello", "exit"], fake)
    assert "Traceback" not in out
    line = events(tmp_path / "logs" / "copilot.jsonl", "error")[0]
    assert line["level"] == "ERROR"
    assert line["where"] == "model"


# R29: model and key from settings


def test_R29a_model_comes_from_settings(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """R29-a: the chat uses the model its factory gives, not a hard-coded one."""
    fake = make_fake("hi")
    called: list[bool] = []

    def factory() -> FakeChatModel:
        called.append(True)
        return fake

    run_chat(monkeypatch, tmp_path, capsys, ["hello", "exit"], factory=factory)
    assert called == [True]
    assert len(fake.calls) == 1


def test_R29b_no_model_name_or_api_key_in_code(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """R29-b: no model name and no API key are written in the code or the logs."""
    marker = "AIzaTESTKEY-not-real"
    monkeypatch.setenv("GOOGLE_API_KEY", marker)
    fake = make_fake("hi")
    run_chat(monkeypatch, tmp_path, capsys, ["hello", "exit"], fake)

    log_text = (tmp_path / "logs" / "copilot.jsonl").read_text(encoding="utf-8")
    assert marker not in log_text
    for source in (ROOT / "copilot").glob("*.py"):
        text = source.read_text(encoding="utf-8")
        assert marker not in text
        assert "gemini" not in text.lower()


def test_R29c_only_the_passed_model_and_no_shared_state() -> None:
    """R29-c: the passed model is used, and two copilots share no chats or store state."""
    fake = make_fake("first reply", "second reply")
    store_a = make_store()
    store_b = make_store()
    agent_a = build_agent(fake, store_a)
    agent_b = build_agent(fake, store_b)

    run(agent_a, "only in chat A", name="same-thread")
    run(agent_b, "only in chat B", name="same-thread")
    second_call = " ".join(str(message.content) for message in fake.calls[1])
    assert "only in chat A" not in second_call

    store_a.issue_refund("QB-1001", "F-102", "damaged")
    store_a.create_ticket("A ticket", "other", "low")
    assert store_b.list_refunds() == []
    assert store_b.list_tickets() == []


# L3: the events written by the agent


def test_L3a_message_in_has_text_and_chars(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """L3-a: message_in has the masked text and the original length."""
    original = "call me at 0300-1234567"
    run_chat(monkeypatch, tmp_path, capsys, [original, "exit"], make_fake("hi"))
    line = events(tmp_path / "logs" / "copilot.jsonl", "message_in")[0]
    assert line["level"] == "INFO"
    assert line["text"] == "call me at [PHONE]"
    assert line["chars"] == len(original)


def test_L3b_message_out_has_text(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """L3-b: message_out has the masked reply text."""
    fake = make_fake("reach me at 0300-1234567")
    run_chat(monkeypatch, tmp_path, capsys, ["hello", "exit"], fake)
    line = events(tmp_path / "logs" / "copilot.jsonl", "message_out")[0]
    assert line["level"] == "INFO"
    assert line["text"] == "reach me at [PHONE]"


def test_L3d_tool_call_is_logged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """L3-d: a tool run logs tool_call fields; a raised tool logs where."""
    log = tmp_path / "l.jsonl"
    fake = make_fake(tool_call("get_order", order_id="QB-1001"), "done")
    run(build_agent(fake, make_store(), log_path=str(log)), "where?")
    line = events(log, "tool_call")[0]
    assert line["level"] == "INFO"
    assert line["tool"] == "get_order"
    assert line["args"]["order_id"] == "QB-1001"

    store = make_store()

    def boom(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("timeout")

    monkeypatch.setattr(store, "get_order", boom)
    fake = make_fake(tool_call("get_order", order_id="QB-1001"), "sorry")
    run(build_agent(fake, store, log_path=str(log)), "where?")
    assert events(log, "error")[0]["where"] == "get_order"


def test_L3e_approval_is_logged(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """L3-e: an approval line has tool, decision and reason."""
    fake = make_fake(
        tool_call("issue_refund", order_id="QB-1001", sku="F-102", reason="damaged"),
        "done",
    )
    run_chat(monkeypatch, tmp_path, capsys, ["refund it", "a", "exit"], fake)
    line = events(tmp_path / "logs" / "copilot.jsonl", "approval")[0]
    assert line["level"] == "INFO"
    assert line["tool"] == "issue_refund"
    assert line["decision"] == "approve"
    assert line["reason"] == ""


def test_L3i_error_has_where_and_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """L3-i: an error line has where and error."""
    store = make_store()

    def boom(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("timeout")

    monkeypatch.setattr(store, "get_order", boom)
    log = tmp_path / "l.jsonl"
    fake = make_fake(tool_call("get_order", order_id="QB-1001"), "sorry")
    run(build_agent(fake, store, log_path=str(log)), "where?")

    line = events(log, "error")[0]
    assert line["level"] == "ERROR"
    assert line["where"] == "get_order"
    assert "timeout" in line["error"]


def test_L3j_levels_are_only_the_three(tmp_path: Path) -> None:
    """L3-j: every level written in a chat is INFO, WARNING or ERROR."""
    log = tmp_path / "l.jsonl"
    fake = make_fake(
        tool_call("issue_refund", order_id="QB-1001", sku="F-102", reason="damaged"),
        "done",
    )
    agent = build_agent(fake, make_store(), log_path=str(log))
    run(agent, "refund it")
    resume(agent, [{"type": "approve"}])

    lines = events(log)
    assert lines
    assert {line["level"] for line in lines} <= {"INFO", "WARNING", "ERROR"}


def test_L3k_one_message_in_and_out_across_approval(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """L3-k: one message gives one message_in and one message_out, even with a pause."""
    fake = make_fake(
        tool_call("issue_refund", order_id="QB-1001", sku="F-102", reason="damaged"),
        "done",
    )
    run_chat(monkeypatch, tmp_path, capsys, ["refund it", "a", "exit"], fake)
    log = tmp_path / "logs" / "copilot.jsonl"

    assert len(events(log, "message_in")) == 1
    assert len(events(log, "message_out")) == 1


# L5: tool call details


def test_L5a_tool_call_has_tool_args_ok_ms(tmp_path: Path) -> None:
    """L5-a: tool_call has the tool, masked args, ok and ms."""
    log = tmp_path / "l.jsonl"
    fake = make_fake(tool_call("get_order", order_id="QB-1001"), "done")
    run(build_agent(fake, make_store(), log_path=str(log)), "where?")
    line = events(log, "tool_call")[0]
    assert line["tool"] == "get_order"
    assert line["args"] == {"order_id": "QB-1001"}
    assert line["ok"] is True
    assert line["ms"] >= 0


def test_L5b_raised_error_has_ok_false(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """L5-b: a tool that raises is ok false."""
    store = make_store()

    def boom(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("timeout")

    monkeypatch.setattr(store, "get_order", boom)
    log = tmp_path / "l.jsonl"
    fake = make_fake(tool_call("get_order", order_id="QB-1001"), "sorry")
    run(build_agent(fake, store, log_path=str(log)), "where?")
    assert events(log, "tool_call")[0]["ok"] is False


def test_L5c_business_refusal_is_ok_true(tmp_path: Path) -> None:
    """L5-c: a business refusal (ok False from the store) is ok true in the log."""
    log = tmp_path / "l.jsonl"
    fake = make_fake(
        tool_call("create_ticket", summary="x", category="payment", priority="low"),
        "done",
    )
    result = run(build_agent(fake, make_store(), log_path=str(log)), "make a ticket")
    assert "error" in str(tool_message(result).content).lower()
    assert events(log, "tool_call")[0]["ok"] is True


# L6: staff decisions


def test_L6a_approve_logs_empty_reason(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """L6-a: an approval is logged with an empty reason."""
    fake = make_fake(
        tool_call("issue_refund", order_id="QB-1001", sku="F-102", reason="damaged"),
        "done",
    )
    run_chat(monkeypatch, tmp_path, capsys, ["refund it", "a", "exit"], fake)
    line = events(tmp_path / "logs" / "copilot.jsonl", "approval")[0]
    assert line["tool"] == "issue_refund"
    assert line["decision"] == "approve"
    assert line["reason"] == ""


def test_L6b_reject_logs_the_reason(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """L6-b: a rejection is logged with the staff's reason."""
    fake = make_fake(
        tool_call("issue_refund", order_id="QB-1001", sku="F-102", reason="damaged"),
        "I'm sorry, that refund cannot be paid.",
    )
    run_chat(
        monkeypatch,
        tmp_path,
        capsys,
        ["refund it", "r", "the milk was not damaged", "exit"],
        fake,
    )
    line = events(tmp_path / "logs" / "copilot.jsonl", "approval")[0]
    assert line["decision"] == "reject"
    assert line["reason"] == "the milk was not damaged"


def test_L6c_reject_without_reason_asks_again(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """L6-c: a rejection with no reason is asked again, then logged once."""
    fake = make_fake(
        tool_call("issue_refund", order_id="QB-1001", sku="F-102", reason="damaged"),
        "I'm sorry, that refund cannot be paid.",
    )
    run_chat(
        monkeypatch,
        tmp_path,
        capsys,
        ["refund it", "r", "", "the milk was not damaged", "exit"],
        fake,
    )
    lines = events(tmp_path / "logs" / "copilot.jsonl", "approval")
    assert len(lines) == 1
    assert lines[0]["reason"] == "the milk was not damaged"
