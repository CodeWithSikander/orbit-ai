"""Authenticated read-only AI business assistant endpoint."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agents.business_assistant_agent import BusinessAssistantAgent
from app.agents.gemini_provider import AssistantProvider, GeminiProvider
from app.api.deps import get_db
from app.core.rbac import ALL_ROLES, require_roles
from app.schemas.assistant_schema import AssistantChatRequest, AssistantChatResponse

router = APIRouter(prefix="/api/assistant", tags=["Assistant"])


def get_assistant_provider() -> AssistantProvider:
    """Provide the configured Gemini provider; credentials are validated on use."""
    return GeminiProvider()


def get_assistant_agent(
    db: Session = Depends(get_db),
    provider: AssistantProvider = Depends(get_assistant_provider),
) -> BusinessAssistantAgent:
    """Build the existing BaseAgent-compatible assistant for this request."""
    return BusinessAssistantAgent(db, provider)


@router.post(
    "/chat",
    response_model=AssistantChatResponse,
    dependencies=[Depends(require_roles(*ALL_ROLES))],
)
def chat(
    request: AssistantChatRequest,
    agent: BusinessAssistantAgent = Depends(get_assistant_agent),
) -> AssistantChatResponse:
    """Answer one bounded business question using only the read-only tool allowlist."""
    reply = agent.chat(
        request.message,
        [item.model_dump() for item in request.context],
    )
    return AssistantChatResponse(
        answer=reply.answer,
        tools_used=list(reply.tools_used),
    )
