"""Manual ReAct loop with hybrid multi-turn memory and safety guards."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from src.tools.mock_data import dispatch_tool_call
from src.tools.schemas import get_tool_definitions


@dataclass
class ToolCallResult:
    """Record of a single tool call and its outcome."""

    tool_name: str
    arguments: dict
    result_json: str
    success: bool
    error: Optional[str] = None


@dataclass
class ReActStep:
    """Record of one Reason -> Act -> Observe iteration."""

    step: int
    thought: str
    tool_calls: list[ToolCallResult] = field(default_factory=list)


@dataclass
class AgentResponse:
    """Full response from one agent turn (may involve multiple steps)."""

    final_text: str
    tool_calls: list[ToolCallResult] = field(default_factory=list)
    raw_messages: list[dict] = field(default_factory=list)
    steps: list[ReActStep] = field(default_factory=list)
    stop_reason: str = "completed"


@dataclass
class Turn:
    """Atomic conversation turn so tool-call pairing is never broken."""

    user_prompt: str
    messages: list[dict]
    final_text: str

    def compact_messages(self) -> list[dict]:
        return [
            {"role": "user", "content": self.user_prompt},
            {"role": "assistant", "content": self.final_text},
        ]


class ConversationMemory:
    """Hybrid memory: full recent turns, compacted older turns."""

    def __init__(
        self,
        system_prompt: str,
        max_turns: int = 10,
        full_recent_turns: int = 2,
    ):
        self.system_prompt = system_prompt
        self.max_turns = max(1, max_turns)
        self.full_recent_turns = max(0, full_recent_turns)
        self.turns: list[Turn] = []

    def add_turn(self, turn: Turn) -> None:
        self.turns.append(turn)
        if len(self.turns) > self.max_turns:
            self.turns = self.turns[-self.max_turns :]

    def build_messages(self, next_user_prompt: str | None = None) -> list[dict]:
        messages: list[dict] = [{"role": "system", "content": self.system_prompt}]
        compact_cutoff = max(0, len(self.turns) - self.full_recent_turns)
        for idx, turn in enumerate(self.turns):
            if idx < compact_cutoff:
                messages.extend(turn.compact_messages())
            else:
                messages.extend(turn.messages)
        if next_user_prompt is not None:
            messages.append({"role": "user", "content": next_user_prompt})
        return messages

    def clear(self) -> None:
        self.turns.clear()


def _canonical_args(args: dict) -> str:
    return json.dumps(args, sort_keys=True, separators=(",", ":"))


class ReActAgent:
    """Stateful manual ReAct agent with retry, duplicate guard, and memory."""

    def __init__(
        self,
        config: Any = None,
        system_prompt: str | None = None,
        max_steps: int = 10,
        max_turns: int = 10,
        full_recent_turns: int = 2,
        client: Any = None,
        tool_dispatcher: Callable[[str, dict], str] = dispatch_tool_call,
        tools: list[dict] | None = None,
    ):
        if config is None or system_prompt is None:
            from src.agent.llm_client import LLMConfig, SYSTEM_PROMPT

            config = config or LLMConfig()
            system_prompt = SYSTEM_PROMPT if system_prompt is None else system_prompt

        self.config = config
        self.max_steps = max_steps
        self.tool_dispatcher = tool_dispatcher
        self.tools = tools if tools is not None else get_tool_definitions()
        self.memory = ConversationMemory(
            system_prompt=system_prompt,
            max_turns=max_turns,
            full_recent_turns=full_recent_turns,
        )

        if client is not None:
            self.client = client
        else:
            from openai import OpenAI

            self.client = OpenAI(api_key=config.api_key, base_url=config.base_url)

    def reset(self) -> None:
        self.memory.clear()

    def _call_llm(self, messages: list[dict], tool_choice: str = "auto") -> Any:
        for attempt in range(4):
            try:
                return self.client.chat.completions.create(
                    model=self.config.model,
                    temperature=self.config.temperature,
                    max_tokens=self.config.max_tokens,
                    messages=messages,
                    tools=self.tools,
                    tool_choice=tool_choice,
                )
            except Exception as e:
                err_str = str(e)
                if ("429" in err_str or "rate" in err_str.lower()) and attempt < 3:
                    time.sleep(12 * (attempt + 1))
                else:
                    raise

    def _synthesize_on_cap(self, messages: list[dict]) -> str:
        fallback = "[Agent exceeded maximum tool-call rounds]"
        try:
            response = self._call_llm(
                messages + [
                    {
                        "role": "user",
                        "content": "You reached the tool-call limit. Summarize what you know so far without calling any more tools.",
                    }
                ],
                tool_choice="none",
            )
            text = response.choices[0].message.content or ""
            return text.strip() or fallback
        except Exception:
            return fallback

    def ask(self, user_prompt: str) -> AgentResponse:
        base_messages = self.memory.build_messages(next_user_prompt=user_prompt)
        turn_messages: list[dict] = [{"role": "user", "content": user_prompt}]
        working_messages = list(base_messages)

        tool_call_log: list[ToolCallResult] = []
        steps: list[ReActStep] = []
        seen_calls: dict[tuple[str, str], int] = {}

        for step_num in range(1, self.max_steps + 1):
            response = self._call_llm(working_messages)
            msg = response.choices[0].message
            thought = (msg.content or "").strip()

            if not msg.tool_calls:
                final_text = msg.content or ""
                final_msg = {"role": "assistant", "content": final_text}
                turn_messages.append(final_msg)
                working_messages.append(final_msg)
                steps.append(ReActStep(step=step_num, thought=thought))
                self.memory.add_turn(
                    Turn(user_prompt=user_prompt, messages=turn_messages, final_text=final_text)
                )
                return AgentResponse(
                    final_text=final_text,
                    tool_calls=tool_call_log,
                    raw_messages=working_messages,
                    steps=steps,
                    stop_reason="completed",
                )

            assistant_dict = msg.model_dump(exclude_unset=True)
            turn_messages.append(assistant_dict)
            working_messages.append(assistant_dict)

            step_results: list[ToolCallResult] = []
            for tc in msg.tool_calls:
                tool_name = tc.function.name
                try:
                    args = json.loads(tc.function.arguments)
                    if not isinstance(args, dict):
                        raise ValueError("Tool arguments must be a JSON object.")
                except Exception as e:
                    result = ToolCallResult(
                        tool_name=tool_name,
                        arguments={},
                        result_json=json.dumps({"error": f"Invalid tool arguments: {e}"}),
                        success=False,
                        error=str(e),
                    )
                else:
                    call_key = (tool_name, _canonical_args(args))
                    count = seen_calls.get(call_key, 0) + 1
                    seen_calls[call_key] = count

                    if count == 2:
                        warning = (
                            f"Duplicate call detected: {tool_name} was already called with "
                            "these exact arguments in this turn. Use the previous result or "
                            "try a different tool/arguments. Repeating again will stop this turn."
                        )
                        result = ToolCallResult(
                            tool_name=tool_name,
                            arguments=args,
                            result_json=json.dumps({"warning": warning}),
                            success=False,
                            error="duplicate_call_warning",
                        )
                    elif count >= 3:
                        stop_text = (
                            f"[Agent stopped: repeated identical call to {tool_name} after warning]"
                        )
                        result = ToolCallResult(
                            tool_name=tool_name,
                            arguments=args,
                            result_json=json.dumps({"error": stop_text}),
                            success=False,
                            error="repeated_tool_call",
                        )
                        tool_call_log.append(result)
                        step_results.append(result)
                        steps.append(
                            ReActStep(step=step_num, thought=thought, tool_calls=step_results)
                        )
                        # Store a compact turn so no unmatched tool_calls enter memory.
                        compact_turn = Turn(
                            user_prompt=user_prompt,
                            messages=[
                                {"role": "user", "content": user_prompt},
                                {"role": "assistant", "content": stop_text},
                            ],
                            final_text=stop_text,
                        )
                        self.memory.add_turn(compact_turn)
                        return AgentResponse(
                            final_text=stop_text,
                            tool_calls=tool_call_log,
                            raw_messages=base_messages[:-1] + compact_turn.messages,
                            steps=steps,
                            stop_reason="repeated_tool_call",
                        )
                    else:
                        try:
                            result_json = self.tool_dispatcher(tool_name, args)
                            result = ToolCallResult(
                                tool_name=tool_name,
                                arguments=args,
                                result_json=result_json,
                                success=True,
                            )
                        except Exception as e:
                            result = ToolCallResult(
                                tool_name=tool_name,
                                arguments=args,
                                result_json=json.dumps({"error": str(e)}),
                                success=False,
                                error=str(e),
                            )

                tool_call_log.append(result)
                step_results.append(result)
                tool_msg = {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result.result_json,
                }
                turn_messages.append(tool_msg)
                working_messages.append(tool_msg)

            steps.append(ReActStep(step=step_num, thought=thought, tool_calls=step_results))

        final_text = self._synthesize_on_cap(working_messages)
        final_msg = {"role": "assistant", "content": final_text}
        turn_messages.append(final_msg)
        working_messages.append(final_msg)
        self.memory.add_turn(
            Turn(user_prompt=user_prompt, messages=turn_messages, final_text=final_text)
        )
        return AgentResponse(
            final_text=final_text,
            tool_calls=tool_call_log,
            raw_messages=working_messages,
            steps=steps,
            stop_reason="max_steps",
        )
