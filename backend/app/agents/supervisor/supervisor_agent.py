"""Supervisor agent implementation for ORBIT AI."""

try:
    from ..base.base_agent import BaseAgent
    from ..inventory.inventory_agent import InventoryAgent
    from ..procurement.procurement_agent import ProcurementAgent
    from ..sales.sales_agent import SalesAgent
except ImportError:
    from app.agents.base.base_agent import BaseAgent
    from app.agents.inventory.inventory_agent import InventoryAgent
    from app.agents.procurement.procurement_agent import ProcurementAgent
    from app.agents.sales.sales_agent import SalesAgent


class SupervisorAgent(BaseAgent):
    """Orchestrator AI agent responsible for coordinating specialized ORBIT AI agents."""

    def __init__(self) -> None:
        super().__init__("SupervisorAgent")
        # Composition: SupervisorAgent owns and manages specialized agent instances.
        self.inventory_agent = InventoryAgent()
        self.sales_agent = SalesAgent()
        self.procurement_agent = ProcurementAgent()
        self.agent_registry: dict[str, BaseAgent] = {
            self.inventory_agent.get_agent_name(): self.inventory_agent,
            self.sales_agent.get_agent_name(): self.sales_agent,
            self.procurement_agent.get_agent_name(): self.procurement_agent,
        }

    def get_agents(self) -> list[BaseAgent]:
        """Return the list of composed specialized agent instances."""
        return [
            self.inventory_agent,
            self.sales_agent,
            self.procurement_agent,
        ]

    def _validate_task(self, task: str) -> str:
        """Ensure the task is a non-empty, non-whitespace string."""
        if not isinstance(task, str) or not task.strip():
            raise ValueError("Task must be a non-empty string")
        return task.strip()

    def delegate_task(self, task: str) -> list[str]:
        """Delegate a task to each composed agent and return their results."""
        validated_task = self._validate_task(task)
        return [agent.execute(validated_task) for agent in self.get_agents()]

    def route_task(self, agent_name: str, task: str) -> str:
        """Route a task to a single matching specialized agent by name."""
        validated_task = self._validate_task(task)
        agent = self.agent_registry.get(agent_name)
        if agent is None:
            raise ValueError(f"Unknown agent: {agent_name}")
        return agent.execute(validated_task)

    def execute(self, task: str) -> str:
        """Execute a supervisor coordination task and return a summary message."""
        return f"[{self._agent_name}] Executed task: {task}"
