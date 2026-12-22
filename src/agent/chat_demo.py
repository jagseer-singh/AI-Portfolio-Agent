"""Interactive multi-turn CLI demo for ReActAgent.

Usage:
    python -m src.agent.chat_demo
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.agent.llm_client import LLMConfig
from src.agent.react_agent import ReActAgent


def main() -> None:
    try:
        config = LLMConfig()
    except ValueError as e:
        print(f"Error: {e}")
        return

    agent = ReActAgent(config=config)
    print("Portfolio ReAct Chat (type 'reset' to clear memory, 'quit' to exit)\n")

    while True:
        try:
            user_prompt = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if not user_prompt:
            continue
        if user_prompt.lower() in {"quit", "exit"}:
            break
        if user_prompt.lower() == "reset":
            agent.reset()
            print("  [memory cleared]\n")
            continue

        response = agent.ask(user_prompt)

        for step in response.steps:
            if step.tool_calls:
                calls = ", ".join(
                    f"{'OK' if tc.success else 'ERR'} {tc.tool_name}({tc.arguments})"
                    for tc in step.tool_calls
                )
                print(f"  [step {step.step}] {calls}")
            elif step.thought:
                print(f"  [step {step.step}] done")

        print(f"  [stop: {response.stop_reason} | turns in memory: {len(agent.memory.turns)}]")
        print(f"Assistant: {response.final_text}\n")


if __name__ == "__main__":
    main()
