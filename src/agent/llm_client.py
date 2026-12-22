"""
LLM client with strict Pydantic JSON enforcement.

Wraps the OpenAI chat-completions API to:
  1. Present tool definitions derived from Pydantic schemas.
  2. Parse and validate tool calls against those schemas.
  3. Execute tools and return results back to the model.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv

from src.agent.react_agent import AgentResponse, ReActAgent, ReActStep, ToolCallResult

load_dotenv()

# --------------------------------------------------------------------------- #
#  Configuration
# --------------------------------------------------------------------------- #
@dataclass
class LLMConfig:
    model: str = os.getenv("MODEL_NAME", "gpt-4o-mini")
    temperature: float = float(os.getenv("TEMPERATURE", "0"))
    max_tokens: int = 4096
    api_key: Optional[str] = None
    base_url: Optional[str] = None

    def __post_init__(self):
        if not self.api_key:
            gemini_key = os.getenv("GEMINI_API_KEY")
            openai_key = os.getenv("OPENAI_API_KEY")
            if gemini_key:
                self.api_key = gemini_key
                if not self.base_url:
                    self.base_url = "https://generativelanguage.googleapis.com/v1beta/openai/"
            elif openai_key:
                self.api_key = openai_key
            else:
                raise ValueError(
                    "No API key found. Set GEMINI_API_KEY or OPENAI_API_KEY in your .env file."
                )


# --------------------------------------------------------------------------- #
#  Agent runner
# --------------------------------------------------------------------------- #
SYSTEM_PROMPT = """\
You are a portfolio management assistant. When the user asks about asset prices,
you MUST call the appropriate tool rather than guessing. Always use the tools
provided. Do NOT fabricate prices.

Available asset symbols include:
Equities: AAPL, MSFT, GOOGL, AMZN, TSLA, NVDA, META, JPM
Bonds:    TLT, BND, AGG
Gold:     GLD, XAUUSD
Crypto:   BTC-USD, ETH-USD, SOL-USD

Available mock portfolio accounts: default, conservative
Use get_holdings to inspect positions and get_portfolio_valuation to calculate
portfolio value, unrealized PnL, and allocation weights.

For follow-up questions about data already fetched in the previous turn, reuse
the prior tool output when appropriate. When the user asks for fresh, current,
or latest prices again, re-call the tool.
"""


def run_agent(
    user_prompt: str,
    config: LLMConfig | None = None,
    system_prompt: str = SYSTEM_PROMPT,
) -> AgentResponse:
    """Single-turn convenience wrapper around ReActAgent."""
    agent = ReActAgent(config=config or LLMConfig(), system_prompt=system_prompt)
    return agent.ask(user_prompt)
