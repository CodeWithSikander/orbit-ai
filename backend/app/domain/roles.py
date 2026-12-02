"""Role-based domain classes inheriting from User in ORBIT AI."""

# Inheritance: Import the parent (base) class `User` from `user.py`.
try:
    from .user import User
except ImportError:
    from user import User


class Admin(User):
    """
    Represents an Administrator in ORBIT AI.

    OOP Concept - Inheritance:
    `Admin` is a subclass (child class) of `User` (parent/base class).
    It automatically inherits all properties (`user_id`, `full_name`, `email`,
    `is_active`) and methods (`activate()`, `deactivate()`, `__str__()`)
    from `User`, while adding admin-specific capabilities.
    """

    def __init__(
        self,
        user_id: int | str,
        full_name: str,
        email: str,
        is_active: bool = True,
    ) -> None:
        # `super().__init__(...)` delegates initialization and validation to the
        # parent `User` class instead of duplicating setup code.
        super().__init__(
            user_id=user_id,
            full_name=full_name,
            email=email,
            is_active=is_active,
        )

    def manage_users(self) -> str:
        """Perform user management operations restricted to Admins."""
        return f"Admin {self.full_name} is managing system users."

    # Polymorphism: Same method signature as Manager and Employee, specialized for Admin.
    def get_dashboard(self) -> str:
        """Return the Admin-specific dashboard summary."""
        return (
            f"Admin Dashboard for {self.full_name}: "
            "System health, user & role administration, audit logs, and global KPIs."
        )


class Manager(User):
    """
    Represents a Manager in ORBIT AI.

    OOP Concept - Inheritance:
    `Manager` inherits all encapsulated attributes, validation, and lifecycle
    methods from `User`, and extends the class with team management behavior.
    """

    def __init__(
        self,
        user_id: int | str,
        full_name: str,
        email: str,
        is_active: bool = True,
    ) -> None:
        # Call the parent `User.__init__()` via `super()`.
        super().__init__(
            user_id=user_id,
            full_name=full_name,
            email=email,
            is_active=is_active,
        )

    def manage_team(self) -> str:
        """Perform team coordination and oversight operations."""
        return f"Manager {self.full_name} is managing the operations team."

    # Polymorphism: Same method name, tailored behavior for Manager.
    def get_dashboard(self) -> str:
        """Return the Manager-specific dashboard summary."""
        return (
            f"Manager Dashboard for {self.full_name}: "
            "Team performance, pending approvals, inventory alerts, and sales reports."
        )


class Employee(User):
    """
    Represents an Employee in ORBIT AI.

    OOP Concept - Inheritance:
    `Employee` reuses `User`'s core identity and activation logic while adding
    employee-specific task viewing behavior.
    """

    def __init__(
        self,
        user_id: int | str,
        full_name: str,
        email: str,
        is_active: bool = True,
    ) -> None:
        # Initialize inherited `User` state through `super().__init__()`.
        super().__init__(
            user_id=user_id,
            full_name=full_name,
            email=email,
            is_active=is_active,
        )

    def view_tasks(self) -> str:
        """View operational tasks assigned to the employee."""
        return f"Employee {self.full_name} is viewing assigned tasks."

    # Polymorphism: Same method name, tailored behavior for Employee.
    def get_dashboard(self) -> str:
        """Return the Employee-specific dashboard summary."""
        return (
            f"Employee Dashboard for {self.full_name}: "
            "Assigned daily tasks, stock updates, and recent notifications."
        )
