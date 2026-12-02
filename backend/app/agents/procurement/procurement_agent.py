"""Procurement agent implementation for ORBIT AI."""

try:
    from ..base.base_agent import BaseAgent
except ImportError:
    from app.agents.base.base_agent import BaseAgent


class ProcurementAgent(BaseAgent):
    """Specialized AI agent responsible for supplier evaluation and procurement recommendations."""

    def __init__(self) -> None:
        super().__init__("ProcurementAgent")

    def execute(self, task: str) -> str:
        """Execute a procurement-related task and return a summary message."""
        return f"[{self._agent_name}] Executed task: {task}"
