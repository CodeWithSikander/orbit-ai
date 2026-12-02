"""Domain model representing a system user in ORBIT AI."""

import re


class User:
    """
    Represents a user in the ORBIT AI system.

    OOP Concepts Demonstrated:
    - Class & Object: `User` is the blueprint for creating user objects.
    - Encapsulation: Internal data is stored in private attributes (`__attribute`)
      and exposed safely through `@property` getters and setters.
    - Data Validation: Setters and initializer enforce business invariants
      so an object cannot enter an invalid state.
    """

    _EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

    def __init__(
        self,
        user_id: int | str,
        full_name: str,
        email: str,
        is_active: bool = True,
    ) -> None:
        """Initialize a User instance with validated attributes."""
        # Private attribute: `user_id` is encapsulated and kept read-only after creation.
        if user_id is None or (isinstance(user_id, str) and not user_id.strip()):
            raise ValueError("user_id cannot be empty.")
        if isinstance(user_id, bool) or (isinstance(user_id, int) and user_id <= 0):
            raise ValueError("Numeric user_id must be a positive integer.")

        self.__user_id: int | str = user_id.strip() if isinstance(user_id, str) else user_id

        # Delegate to property setters so validation logic is centralized (DRY).
        self.full_name = full_name
        self.email = email

        if not isinstance(is_active, bool):
            raise ValueError("is_active must be a boolean value.")
        self.__is_active: bool = is_active

    # Encapsulation: Read-only property prevents external code from mutating user_id.
    @property
    def user_id(self) -> int | str:
        """Return the unique identifier of the user."""
        return self.__user_id

    # Encapsulation: Getter and setter control read/write access to full_name.
    @property
    def full_name(self) -> str:
        """Return the user's full name."""
        return self.__full_name

    @full_name.setter
    def full_name(self, value: str) -> None:
        """Validate and update the user's full name."""
        if not isinstance(value, str) or not value.strip():
            raise ValueError("full_name cannot be empty.")
        self.__full_name = value.strip()

    # Encapsulation: Getter and setter enforce email format rules on every update.
    @property
    def email(self) -> str:
        """Return the user's normalized email address."""
        return self.__email

    @email.setter
    def email(self, value: str) -> None:
        """Validate and update the user's email address."""
        if not isinstance(value, str) or not self._EMAIL_PATTERN.match(value.strip()):
            raise ValueError("Invalid email address.")
        self.__email = value.strip().lower()

    # Encapsulation: `is_active` has no public setter; state changes go through domain methods.
    @property
    def is_active(self) -> bool:
        """Return whether the user account is currently active."""
        return self.__is_active

    # Behavior methods: Provide explicit, controlled state transitions instead of raw attribute edits.
    def activate(self) -> None:
        """Activate the user account."""
        self.__is_active = True

    def deactivate(self) -> None:
        """Deactivate the user account."""
        self.__is_active = False

    # Special (dunder) method: Defines a readable string representation of the object.
    def __str__(self) -> str:
        """Return a human-readable summary of the user."""
        status = "Active" if self.__is_active else "Inactive"
        return f"User(id={self.__user_id}, name='{self.__full_name}', email='{self.__email}', status={status})"
