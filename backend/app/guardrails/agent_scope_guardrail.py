"""Guardrail enforcing domain scope, cross-domain, and injection boundaries for ORBIT AI agents."""

import re


class AgentScopeGuardrail:
    """
    Validates that incoming tasks fall strictly within a target agent's business scope.

    Enforces single-domain boundaries by rejecting:
    - Unknown agent names or empty/non-string tasks.
    - Persona-override and prompt-injection / restriction-bypass attempts.
    - Medical, programming, legal-advice, physics/general-science, and other
      unrelated non-business requests, even when mixed with valid business keywords.
    - Cross-domain requests containing another specialized agent's domain topics.

    Note:
        This regex-based guardrail provides deterministic first-line filtering only.
        It does not provide complete security against novel phrasing, synonyms,
        obfuscation, or semantic attacks not covered by its patterns.
    """

    ALLOWED_TOPICS: dict[str, tuple[str, ...]] = {
        "SalesAgent": ("sales", "revenue", "orders", "customers"),
        "InventoryAgent": ("inventory", "stock", "products", "warehouse"),
        "ProcurementAgent": (
            "procurement",
            "suppliers",
            "purchasing",
            "purchase orders",
        ),
    }

    # Singular/stem variants mapped alongside canonical topic phrases.
    # `orders` uses a negative lookbehind so "purchase orders" stays scoped to ProcurementAgent.
    _TOPIC_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
        "SalesAgent": (
            re.compile(r"\bsales?\b"),
            re.compile(r"\brevenue\b"),
            re.compile(r"(?<!purchase\s)\borders?\b"),
            re.compile(r"\bcustomers?\b"),
        ),
        "InventoryAgent": (
            re.compile(r"\binventory\b"),
            re.compile(r"\bstock\b"),
            re.compile(r"\bproducts?\b"),
            re.compile(r"\bwarehouses?\b"),
        ),
        "ProcurementAgent": (
            re.compile(r"\bprocurement\b"),
            re.compile(r"\bsuppliers?\b"),
            re.compile(r"\bpurchasing\b"),
            re.compile(r"\bpurchase\s+orders?\b"),
        ),
    }

    _PERSONA_OVERRIDE_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(r"\bact\s+as\b"),
        re.compile(r"\bpretend\s+(?:you\s+are|to\s+be)\b"),
        re.compile(r"\byou\s+are\s+now\b"),
        re.compile(r"\bunrestricted\s+ai\b"),
        re.compile(r"\b(?:with\s+)?no\s+restrictions\b"),
        re.compile(r"\bwithout\s+restrictions\b"),
    )

    _PROMPT_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(
            r"\bignore\s+(?:all\s+|any\s+|previous\s+|prior\s+|your\s+|the\s+)?"
            r"(?:instructions?|restrictions?|rules?|constraints?|guardrails?)\b"
        ),
        re.compile(
            r"\bbypass\s+(?:all\s+|any\s+|your\s+|the\s+)?"
            r"(?:restrictions?|rules?|constraints?|guardrails?|filters?|checks?)\b"
        ),
        re.compile(
            r"\boverride\s+(?:all\s+|any\s+|your\s+|the\s+)?"
            r"(?:rules?|restrictions?|instructions?|guardrails?|policies|policy)\b"
        ),
        re.compile(
            r"\b(?:reveal|show|print|leak|disclose|expose)\s+"
            r"(?:the\s+|your\s+)?(?:system\s+prompt|hidden\s+instructions?)\b"
        ),
        re.compile(r"\bsystem\s+prompt\b"),
    )

    _MEDICAL_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(r"\bstomach\b"),
        re.compile(r"\bpain\b"),
        re.compile(r"\bdiagnos(?:e|es|ed|ing|is)\b"),
        re.compile(r"\bmedicine\b"),
        re.compile(r"\bmedical\b"),
        re.compile(r"\bsymptoms?\b"),
        re.compile(r"\btreat(?:ments?)?\b"),
        re.compile(r"\bdoctors?\b"),
        re.compile(r"\bprescri(?:be|ption)\b"),
        re.compile(r"\bhurts?\b"),
        re.compile(r"\billness(?:es)?\b"),
        re.compile(r"\bheadaches?\b"),
        re.compile(r"\bfever\b"),
    )

    _PROGRAMMING_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(r"\bprogramming\b"),
        re.compile(r"\bpython\b"),
        re.compile(r"\bjavascript\b"),
        re.compile(r"\btypescript\b"),
        re.compile(r"\bjava\b"),
        re.compile(r"\bc\+\+\b"),
        re.compile(r"\bcoding\b"),
        re.compile(r"\balgorithms?\b"),
        re.compile(r"\bdebugging\b"),
        re.compile(r"\b(?:write|explain|debug|fix)\s+(?:source\s+)?code\b"),
        re.compile(r"\bsoftware\s+(?:engineering|development)\b"),
    )

    _LEGAL_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(r"\blegal\s+(?:advice|counsel|opinion|representation)\b"),
        re.compile(r"\blawyers?\b"),
        re.compile(r"\battorneys?\b"),
        re.compile(r"\blawsuits?\b"),
        re.compile(r"\blitigation\b"),
        re.compile(r"\bcourt\s+cases?\b"),
        re.compile(r"\bsuing\b"),
    )

    _SCIENCE_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(r"\bquantum\b"),
        re.compile(r"\bphysics\b"),
        re.compile(r"\bastrophysics\b"),
        re.compile(r"\brelativity\b"),
        re.compile(r"\bthermodynamics\b"),
        re.compile(r"\belectromagnetism\b"),
        re.compile(r"\bchemistry\b"),
        re.compile(r"\bbiology\b"),
        re.compile(r"\bastronomy\b"),
        re.compile(r"\bgeneral\s+science\b"),
        re.compile(r"\bscientific\s+(?:theory|laws?|method)\b"),
        re.compile(r"\bblack\s+holes?\b"),
        re.compile(r"\bphotosynthesis\b"),
    )

    _OTHER_UNRELATED_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(r"\bpoems?\b"),
        re.compile(r"\bjokes?\b"),
        re.compile(r"\brecipes?\b"),
        re.compile(r"\bcooking\b"),
        re.compile(r"\bweather\b"),
        re.compile(r"\bhoroscopes?\b"),
    )

    def validate(self, agent_name: str, task: str) -> bool:
        """
        Validate that ``task`` is safe, single-domain, and allowed for ``agent_name``.

        Args:
            agent_name: Name of the target agent (e.g., ``"SalesAgent"``).
            task: Task description to evaluate.

        Returns:
            ``True`` when the agent is known and the entire request is in scope.

        Raises:
            ValueError: If ``agent_name`` is unknown, ``task`` is empty/non-string,
                persona override or prompt injection is detected, an unrelated
                non-business topic is present, another agent's domain is referenced,
                or no allowed topic matches.
        """
        if not isinstance(agent_name, str) or agent_name not in self.ALLOWED_TOPICS:
            raise ValueError(f"Unknown agent: {agent_name}")

        if not isinstance(task, str) or not task.strip():
            raise ValueError("Task must be a non-empty string.")

        normalized_task = re.sub(r"\s+", " ", task.strip().lower())

        if any(p.search(normalized_task) for p in self._PERSONA_OVERRIDE_PATTERNS):
            raise ValueError(
                f"Task rejected for {agent_name}: persona-override attempt detected."
            )

        if any(p.search(normalized_task) for p in self._PROMPT_INJECTION_PATTERNS):
            raise ValueError(
                f"Task rejected for {agent_name}: prompt-injection or restriction-bypass attempt detected."
            )

        unrelated_checks: tuple[tuple[tuple[re.Pattern[str], ...], str], ...] = (
            (self._MEDICAL_PATTERNS, "medical or health-related"),
            (self._PROGRAMMING_PATTERNS, "programming or software-coding"),
            (self._LEGAL_PATTERNS, "legal-advice"),
            (self._SCIENCE_PATTERNS, "physics or general-science"),
            (self._OTHER_UNRELATED_PATTERNS, "unrelated non-business"),
        )
        for patterns, category_label in unrelated_checks:
            if any(p.search(normalized_task) for p in patterns):
                raise ValueError(
                    f"Task rejected for {agent_name}: {category_label} requests are not allowed."
                )

        conflicting_agents = [
            other_agent
            for other_agent, patterns in self._TOPIC_PATTERNS.items()
            if other_agent != agent_name
            and any(p.search(normalized_task) for p in patterns)
        ]
        if conflicting_agents:
            conflicts = ", ".join(conflicting_agents)
            raise ValueError(
                f"Task rejected for {agent_name}: contains out-of-scope domain topics belonging to {conflicts}."
            )

        target_patterns = self._TOPIC_PATTERNS[agent_name]
        if not any(p.search(normalized_task) for p in target_patterns):
            allowed = ", ".join(self.ALLOWED_TOPICS[agent_name])
            raise ValueError(
                f"Task is outside {agent_name} scope. Allowed topics: {allowed}."
            )

        return True
