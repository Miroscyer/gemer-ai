"""LLM Client — unified interface for Claude API (primary) and OpenAI (fallback)."""

import time
import asyncio
from typing import Optional, AsyncIterator
from dataclasses import dataclass

import anthropic
from openai import AsyncOpenAI
from loguru import logger

from src.core.config import get_settings

settings = get_settings()


@dataclass
class LLMResponse:
    """Standardized LLM response."""
    content: str
    model: str
    input_tokens: int
    output_tokens: int
    finish_reason: str
    latency_ms: float


class LLMClient:
    """Unified LLM client with automatic fallback and retry logic."""

    def __init__(self):
        self._anthropic_client: Optional[anthropic.AsyncAnthropic] = None
        self._openai_client: Optional[AsyncOpenAI] = None
        self._default_model = settings.claude_default_model
        self._max_tokens = settings.claude_max_tokens
        self._temperature = settings.claude_temperature

    @property
    def anthropic(self) -> anthropic.AsyncAnthropic:
        if self._anthropic_client is None:
            self._anthropic_client = anthropic.AsyncAnthropic(
                api_key=settings.anthropic_api_key,
                max_retries=2,
            )
        return self._anthropic_client

    @property
    def openai(self) -> AsyncOpenAI:
        if self._openai_client is None:
            self._openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
        return self._openai_client

    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        model: Optional[str] = None,
        system: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        retries: int = 3,
        prefer_provider: str = "anthropic",
    ) -> LLMResponse:
        """
        Send a chat completion request.

        Args:
            messages: List of {"role": "user|assistant", "content": "..."}
            model: Model override (default: claude-sonnet-5)
            system: System prompt
            max_tokens: Max output tokens
            temperature: Sampling temperature
            retries: Number of retries on failure
            prefer_provider: "anthropic" or "openai"

        Returns:
            LLMResponse with content, tokens, latency, etc.
        """
        model = model or self._default_model
        max_tokens = max_tokens or self._max_tokens
        temperature = temperature if temperature is not None else self._temperature

        last_error = None
        for attempt in range(retries):
            try:
                if prefer_provider == "anthropic" and settings.anthropic_api_key:
                    return await self._call_claude(
                        messages, model=model, system=system,
                        max_tokens=max_tokens, temperature=temperature,
                    )
                elif settings.openai_api_key:
                    return await self._call_openai(
                        messages, model="gpt-4o", system=system,
                        max_tokens=max_tokens, temperature=temperature,
                    )
                else:
                    raise ValueError("No LLM API key configured")
            except Exception as e:
                last_error = e
                logger.warning(f"LLM call attempt {attempt + 1}/{retries} failed: {e}")
                if attempt < retries - 1:
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
                    # Fallback to OpenAI if Claude fails
                    if prefer_provider == "anthropic" and settings.openai_api_key:
                        prefer_provider = "openai"

        raise RuntimeError(f"All {retries} LLM attempts failed. Last error: {last_error}")

    async def _call_claude(
        self,
        messages: list[dict[str, str]],
        model: str,
        system: Optional[str],
        max_tokens: int,
        temperature: float,
    ) -> LLMResponse:
        """Call Claude API via Anthropic SDK."""
        start = time.perf_counter()

        # Convert messages to Anthropic format
        anthropic_messages = []
        for m in messages:
            role = m["role"]
            if role == "system":
                system = (system or "") + "\n" + m["content"]
            else:
                anthropic_messages.append({
                    "role": role,
                    "content": m["content"],
                })

        kwargs = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": anthropic_messages,
        }
        if system:
            kwargs["system"] = system
        if temperature > 0:
            kwargs["temperature"] = temperature

        response = await self.anthropic.messages.create(**kwargs)

        latency = (time.perf_counter() - start) * 1000

        return LLMResponse(
            content=response.content[0].text,
            model=response.model,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            finish_reason=response.stop_reason or "unknown",
            latency_ms=latency,
        )

    async def _call_openai(
        self,
        messages: list[dict[str, str]],
        model: str,
        system: Optional[str],
        max_tokens: int,
        temperature: float,
    ) -> LLMResponse:
        """Call OpenAI API as fallback."""
        start = time.perf_counter()

        openai_messages = []
        if system:
            openai_messages.append({"role": "system", "content": system})
        for m in messages:
            openai_messages.append({"role": m["role"], "content": m["content"]})

        response = await self.openai.chat.completions.create(
            model=model,
            messages=openai_messages,
            max_tokens=max_tokens,
            temperature=temperature,
        )

        latency = (time.perf_counter() - start) * 1000
        choice = response.choices[0]

        return LLMResponse(
            content=choice.message.content or "",
            model=response.model,
            input_tokens=response.usage.prompt_tokens if response.usage else 0,
            output_tokens=response.usage.completion_tokens if response.usage else 0,
            finish_reason=choice.finish_reason or "unknown",
            latency_ms=latency,
        )

    async def chat_stream(
        self,
        messages: list[dict[str, str]],
        *,
        model: Optional[str] = None,
        system: Optional[str] = None,
        max_tokens: Optional[int] = None,
    ) -> AsyncIterator[str]:
        """Stream a chat completion (Claude only)."""
        model = model or self._default_model
        max_tokens = max_tokens or self._max_tokens

        anthropic_messages = []
        for m in messages:
            if m["role"] == "system":
                system = (system or "") + "\n" + m["content"]
            else:
                anthropic_messages.append({"role": m["role"], "content": m["content"]})

        kwargs = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": anthropic_messages,
        }
        if system:
            kwargs["system"] = system

        async with self.anthropic.messages.stream(**kwargs) as stream:
            async for text in stream.text_stream:
                yield text

    async def generate_with_prompt(
        self,
        prompt_template: str,
        *,
        variables: Optional[dict[str, str]] = None,
        system: Optional[str] = None,
        model: Optional[str] = None,
    ) -> LLMResponse:
        """
        Generate content from a prompt template with variable substitution.

        Args:
            prompt_template: Template string with {variable} placeholders
            variables: Dict of variable values
            system: System prompt
            model: Model override

        Returns:
            LLMResponse
        """
        variables = variables or {}
        try:
            user_prompt = prompt_template.format(**variables)
        except KeyError as e:
            # Missing variables — use as-is, LLM can handle it
            user_prompt = prompt_template
            logger.warning(f"Missing variable {e} in prompt template, using raw template")

        return await self.chat(
            messages=[{"role": "user", "content": user_prompt}],
            system=system,
            model=model,
        )


# Singleton instance
_llm_client: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    """Get or create the singleton LLM client."""
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient()
    return _llm_client
