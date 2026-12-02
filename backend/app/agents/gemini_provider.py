"""Gemini REST provider used by the business assistant agent."""

from dataclasses import dataclass
import json
import re
import socket
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from app.core.config import GEMINI_API_KEY, GEMINI_MODEL
from app.core.exceptions import AppError

_REQUEST_TIMEOUT_SECONDS = 20
_MAX_RESPONSE_BYTES = 1_048_576
_MODEL_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,100}$")


class AssistantConfigurationError(AppError):
    """Raised when Gemini is not configured safely."""

    status_code = 503


class AssistantProviderUnavailableError(AppError):
    """Raised when Gemini is temporarily unavailable or rate-limited."""

    status_code = 503


class AssistantProviderTimeoutError(AppError):
    """Raised when the Gemini request exceeds its timeout."""

    status_code = 504


class AssistantProviderResponseError(AppError):
    """Raised when Gemini returns an unusable response."""

    status_code = 502


@dataclass(frozen=True)
class FunctionCall:
    """A model-requested call to one declared business tool."""

    name: str
    arguments: Any
    call_id: str | None = None


@dataclass(frozen=True)
class ProviderTurn:
    """Validated content returned for one provider generation turn."""

    text: str
    function_calls: tuple[FunctionCall, ...]
    model_content: dict[str, Any]


class AssistantProvider(Protocol):
    """Provider contract consumed by the business assistant agent."""

    def generate(
        self,
        *,
        system_instruction: str,
        contents: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> ProviderTurn: ...


class GeminiProvider:
    """Small synchronous Gemini generateContent client using the standard library."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float = _REQUEST_TIMEOUT_SECONDS,
    ) -> None:
        self._api_key = GEMINI_API_KEY if api_key is None else api_key.strip()
        self._model = GEMINI_MODEL if model is None else model.strip()
        self._timeout_seconds = timeout_seconds

    def generate(
        self,
        *,
        system_instruction: str,
        contents: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> ProviderTurn:
        if not self._api_key:
            raise AssistantConfigurationError(
                "Gemini is not configured. Set GEMINI_API_KEY to enable the assistant."
            )
        if (
            len(self._api_key) > 256
            or any(ord(character) < 33 or ord(character) > 126 for character in self._api_key)
        ):
            raise AssistantConfigurationError(
                "Gemini API key configuration is invalid."
            )
        if not _MODEL_PATTERN.fullmatch(self._model):
            raise AssistantConfigurationError("Gemini model configuration is invalid.")
        if not 1 <= self._timeout_seconds <= 60:
            raise AssistantConfigurationError("Gemini timeout configuration is invalid.")

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{quote(self._model, safe='-_.')}:generateContent"
        )
        body = {
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "contents": contents,
            "tools": tools,
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 512},
        }
        request = Request(
            url,
            data=json.dumps(body, separators=(",", ":")).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self._api_key,
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=self._timeout_seconds) as response:
                raw_response = response.read(_MAX_RESPONSE_BYTES + 1)
        except HTTPError as exc:
            status_code = exc.code
            exc.close()
            if status_code == 429 or status_code >= 500:
                raise AssistantProviderUnavailableError(
                    "Gemini is temporarily unavailable. Try again shortly."
                ) from None
            raise AssistantProviderResponseError(
                "Gemini could not process the assistant request."
            ) from None
        except (socket.timeout, TimeoutError):
            raise AssistantProviderTimeoutError(
                "Gemini did not respond before the request timed out."
            ) from None
        except (URLError, OSError):
            raise AssistantProviderUnavailableError(
                "Gemini is temporarily unavailable. Try again shortly."
            ) from None

        if len(raw_response) > _MAX_RESPONSE_BYTES:
            raise AssistantProviderResponseError(
                "Gemini returned an oversized response."
            )

        try:
            payload = json.loads(raw_response)
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise AssistantProviderResponseError(
                "Gemini returned a malformed response."
            ) from None

        return self._parse_response(payload)

    @staticmethod
    def _parse_response(payload: Any) -> ProviderTurn:
        try:
            candidate = payload["candidates"][0]
            content = candidate["content"]
            parts = content["parts"]
            if not isinstance(parts, list):
                raise TypeError
        except (KeyError, IndexError, TypeError):
            raise AssistantProviderResponseError(
                "Gemini returned a malformed response."
            ) from None

        text_parts: list[str] = []
        function_calls: list[FunctionCall] = []
        normalized_parts: list[dict[str, Any]] = []
        for part in parts:
            if not isinstance(part, dict):
                raise AssistantProviderResponseError(
                    "Gemini returned a malformed response."
                )
            text = part.get("text")
            if text is not None:
                if not isinstance(text, str):
                    raise AssistantProviderResponseError(
                        "Gemini returned a malformed response."
                    )
                text_parts.append(text)
                normalized_parts.append({"text": text})

            function_call = part.get("functionCall")
            if function_call is not None:
                if not isinstance(function_call, dict):
                    raise AssistantProviderResponseError(
                        "Gemini returned a malformed response."
                    )
                name = function_call.get("name")
                if not isinstance(name, str) or not name:
                    raise AssistantProviderResponseError(
                        "Gemini returned a malformed response."
                    )
                arguments = function_call.get("args", {})
                call_id = part.get("id")
                if call_id is not None and not isinstance(call_id, str):
                    raise AssistantProviderResponseError(
                        "Gemini returned a malformed response."
                    )
                function_calls.append(FunctionCall(name, arguments, call_id))
                normalized_part: dict[str, Any] = {
                    "functionCall": function_call
                }
                for signature_key in ("thoughtSignature", "thought_signature"):
                    signature = part.get(signature_key)
                    if isinstance(signature, str):
                        normalized_part[signature_key] = signature
                if call_id is not None:
                    normalized_part["id"] = call_id
                normalized_parts.append(normalized_part)

        response_text = "\n".join(part for part in text_parts if part.strip()).strip()
        if not response_text and not function_calls:
            raise AssistantProviderResponseError(
                "Gemini returned an empty response."
            )

        return ProviderTurn(
            text=response_text,
            function_calls=tuple(function_calls),
            model_content={"role": "model", "parts": normalized_parts},
        )
