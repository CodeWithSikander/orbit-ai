"""Abstract base class defining the common contract for all ORBIT AI agents."""

from abc import ABC, abstractmethod


class BaseAgent(ABC):
    """
    Abstract Base Class (ABC) for all specialized AI agents in ORBIT AI.

    OOP Concept - Abstraction:
    `BaseAgent` defines *what* every agent must be able to do (`execute(task)`)
    without dictating *how* each concrete agent performs its work.
    Inheriting from `ABC` and declaring `@abstractmethod` methods ensures:
    1. `BaseAgent` itself cannot be instantiated directly.
    2. Every subclass (e.g., InventoryAgent, SalesAgent, ProcurementAgent)
       must implement `execute(task)` before it can be instantiated.
    """

    def __init__(self, agent_name: str) -> None:
        """Initialize the agent with a validated name stored as a protected attribute."""
        if not isinstance(agent_name, str) or not agent_name.strip():
            raise ValueError("agent_name cannot be empty.")

        # Protected attribute (single underscore): accessible to subclasses
        # while signaling to external callers not to modify it directly.
        self._agent_name: str = agent_name.strip()

    @abstractmethod
    def execute(self, task: str) -> str:
        """
        Execute a given task.

        Abstraction: Subclasses must override this method with their own
        domain-specific execution logic.
        """
        raise NotImplementedError

    def get_agent_name(self) -> str:
        """Concrete method inherited by all agents to retrieve their name."""
        return self._agent_name
