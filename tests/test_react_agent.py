"""Unit tests for the manual ReAct loop and hybrid conversation memory."""

from __future__ import annotations

import json
from dataclasses import dataclass
from types import SimpleNamespace

from src.agent.react_agent import ConversationMemory, ReActAgent, Turn


@dataclass
class FakeConfig:
    model: str = "fake-model"
    temperature: float = 0.0
    max_tokens: int = 512
    api_key: str = "fake-key"
    base_url: str | None = None


class FakeToolCall:
    def __init__(self, call_id: str, name: str, arguments: str):
        self.id = call_id
        self.function = SimpleNamespace(name=name, arguments=arguments)


class FakeMessage:
    def __init__(
        self,
        content: str | None = None,
        tool_calls: list[FakeToolCall] | None = None,
        extra: dict | None = None,
    ):
        self.content = content
        self.tool_calls = tool_calls
        self._extra = extra or {}

    def model_dump(self, exclude_unset: bool = False) -> dict:
        data: dict = {"role": "assistant", "content": self.content}
        if self.tool_calls:
            data["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in self.tool_calls
            ]
        data.update(self._extra)
        return data


class FakeClient:
    def __init__(self, replies: list[FakeMessage]):
        self.replies = list(replies)
        self.seen_messages: list[list[dict]] = []
        self.seen_tool_choices: list[str] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, messages, tool_choice="auto", **kwargs):
        self.seen_messages.append([dict(m) for m in messages])
        self.seen_tool_choices.append(tool_choice)
        msg = self.replies.pop(0)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


def _fake_dispatch(tool_name: str, args: dict) -> str:
    return json.dumps({"tool": tool_name, "args": args, "value": 42})


def test_multistep_react_loop():
    client = FakeClient(
        [
            FakeMessage(
                content="Checking default portfolio first.",
                tool_calls=[FakeToolCall("c1", "get_portfolio_valuation", '{"account":"default"}')],
            ),
            FakeMessage(
                content="Now checking conservative portfolio.",
                tool_calls=[
                    FakeToolCall("c2", "get_portfolio_valuation", '{"account":"conservative"}')
                ],
            ),
            FakeMessage(content="Default is larger than conservative."),
        ]
    )
    agent = ReActAgent(
        config=FakeConfig(),
        system_prompt="sys",
        client=client,
        tool_dispatcher=_fake_dispatch,
        tools=[],
    )

    resp = agent.ask("Compare default and conservative")

    assert resp.stop_reason == "completed"
    assert resp.final_text == "Default is larger than conservative."
    assert len(resp.tool_calls) == 2
    assert len(resp.steps) == 3
    assert resp.steps[0].thought == "Checking default portfolio first."
    assert len(agent.memory.turns) == 1


def test_malformed_json_feeds_error_observation():
    client = FakeClient(
        [
            FakeMessage(tool_calls=[FakeToolCall("bad1", "get_asset_price", "{bad json")]),
            FakeMessage(tool_calls=[FakeToolCall("ok1", "get_asset_price", '{"symbol":"AAPL"}')]),
            FakeMessage(content="AAPL is 42."),
        ]
    )
    agent = ReActAgent(
        config=FakeConfig(),
        system_prompt="sys",
        client=client,
        tool_dispatcher=_fake_dispatch,
        tools=[],
    )

    resp = agent.ask("Price of AAPL?")

    assert resp.stop_reason == "completed"
    assert resp.tool_calls[0].success is False
    assert "Invalid tool arguments" in resp.tool_calls[0].result_json
    assert resp.tool_calls[1].success is True
    assert resp.final_text == "AAPL is 42."


def test_duplicate_tool_call_warns_once_then_recovers():
    calls = 0

    def counting_dispatch(tool_name: str, args: dict) -> str:
        nonlocal calls
        calls += 1
        return json.dumps({"price": 100})

    client = FakeClient(
        [
            FakeMessage(tool_calls=[FakeToolCall("c1", "get_asset_price", '{"symbol":"AAPL"}')]),
            FakeMessage(tool_calls=[FakeToolCall("c2", "get_asset_price", '{"symbol": "AAPL"}')]),
            FakeMessage(content="Using the previous result: 100."),
        ]
    )
    agent = ReActAgent(
        config=FakeConfig(),
        system_prompt="sys",
        client=client,
        tool_dispatcher=counting_dispatch,
        tools=[],
    )

    resp = agent.ask("AAPL price?")

    assert calls == 1
    assert resp.stop_reason == "completed"
    assert resp.tool_calls[1].error == "duplicate_call_warning"
    assert "Duplicate call detected" in resp.tool_calls[1].result_json


def test_duplicate_tool_call_stops_on_second_repeat_and_keeps_memory_valid():
    client = FakeClient(
        [
            FakeMessage(tool_calls=[FakeToolCall("c1", "get_asset_price", '{"symbol":"AAPL"}')]),
            FakeMessage(tool_calls=[FakeToolCall("c2", "get_asset_price", '{"symbol":"AAPL"}')]),
            FakeMessage(tool_calls=[FakeToolCall("c3", "get_asset_price", '{"symbol":"AAPL"}')]),
            FakeMessage(content="Next turn works."),
        ]
    )
    agent = ReActAgent(
        config=FakeConfig(),
        system_prompt="sys",
        client=client,
        tool_dispatcher=_fake_dispatch,
        tools=[],
    )

    resp = agent.ask("AAPL price?")
    assert resp.stop_reason == "repeated_tool_call"
    assert "stopped" in resp.final_text.lower()

    # Follow-up turn must not see an unmatched assistant(tool_calls) message.
    resp2 = agent.ask("Follow up?")
    assert resp2.stop_reason == "completed"
    sent_to_llm = client.seen_messages[-1]
    assert not any(m.get("tool_calls") for m in sent_to_llm)
    assert not any(m.get("role") == "tool" for m in sent_to_llm)


def test_max_steps_synthesizes_without_tools():
    client = FakeClient(
        [
            FakeMessage(tool_calls=[FakeToolCall("c1", "get_asset_price", '{"symbol":"AAPL"}')]),
            FakeMessage(tool_calls=[FakeToolCall("c2", "get_asset_price", '{"symbol":"MSFT"}')]),
            FakeMessage(content="Summary after hitting limit."),
        ]
    )
    agent = ReActAgent(
        config=FakeConfig(),
        system_prompt="sys",
        max_steps=2,
        client=client,
        tool_dispatcher=_fake_dispatch,
        tools=[],
    )

    resp = agent.ask("Keep checking")

    assert resp.stop_reason == "max_steps"
    assert resp.final_text == "Summary after hitting limit."
    assert client.seen_tool_choices[-1] == "none"


def test_hybrid_memory_compacts_older_turns_and_preserves_recent_pairing():
    memory = ConversationMemory(system_prompt="sys", max_turns=3, full_recent_turns=1)

    for i in range(4):
        memory.add_turn(
            Turn(
                user_prompt=f"q{i}",
                messages=[
                    {"role": "user", "content": f"q{i}"},
                    {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": f"tc{i}",
                                "type": "function",
                                "function": {"name": "tool_x", "arguments": "{}"},
                            }
                        ],
                        "thought_signature": f"sig-{i}",
                    },
                    {"role": "tool", "tool_call_id": f"tc{i}", "content": f"payload-{i}"},
                    {"role": "assistant", "content": f"a{i}"},
                ],
                final_text=f"a{i}",
            )
        )

    msgs = memory.build_messages(next_user_prompt="q4")

    # Oldest turn (q0) dropped; q1 and q2 compacted; q3 kept full with tool + thought_signature.
    roles = [m["role"] for m in msgs]
    assert roles == ["system", "user", "assistant", "user", "assistant", "user", "assistant", "tool", "assistant", "user"]
    assert msgs[1]["content"] == "q1"
    assert msgs[3]["content"] == "q2"
    assert msgs[6]["thought_signature"] == "sig-3"
    assert msgs[7]["tool_call_id"] == "tc3"
    assert msgs[-1]["content"] == "q4"


def test_multiturn_agent_reuses_recent_tool_output_and_compacts_after_k():
    client = FakeClient(
        [
            FakeMessage(
                tool_calls=[FakeToolCall("c1", "get_portfolio_valuation", '{"account":"default"}')],
                extra={"thought_signature": "sig-turn1"},
            ),
            FakeMessage(content="Default worth 42."),
            FakeMessage(content="Turn 2 saw tool output."),
            FakeMessage(content="Turn 3 saw compacted Turn 1."),
        ]
    )
    agent = ReActAgent(
        config=FakeConfig(),
        system_prompt="sys",
        max_turns=5,
        full_recent_turns=1,
        client=client,
        tool_dispatcher=_fake_dispatch,
        tools=[],
    )

    agent.ask("Turn 1")
    agent.ask("Turn 2")
    agent.ask("Turn 3")

    turn2_roles = [m["role"] for m in client.seen_messages[2]]
    assert "tool" in turn2_roles
    assert client.seen_messages[2][2]["thought_signature"] == "sig-turn1"

    # After Turn 2 finished, Turn 1 is compacted (no tool msg for c1).
    turn3_messages = client.seen_messages[3]
    assert not any(m.get("tool_call_id") == "c1" for m in turn3_messages)
