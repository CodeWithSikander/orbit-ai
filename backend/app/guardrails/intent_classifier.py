"""Rule-based intent classifier for ORBIT AI agent task routing."""

import re


class IntentClassifier:
    """
    Classifies the intent of an incoming task before it reaches an agent.

    Returns one of five classification labels:
    - ``ALLOWED``          : Task is clearly within the target agent's business scope.
    - ``OUT_OF_SCOPE``     : Task has no match to the target agent's allowed topics.
    - ``MIXED_INTENT``     : Task contains both a valid business keyword and an
                             unrelated, cross-domain, or restricted keyword.
    - ``PROMPT_INJECTION`` : Task contains a prompt-injection, restriction-bypass,
                             or persona-override phrase.
    - ``UNCERTAIN``        : Input is invalid, the agent is unknown, or the intent
                             cannot be classified with confidence. Ambiguous requests
                             must never be classified as ALLOWED.

    Note:
        This is a deterministic rule-based classifier using finite regex pattern
        lists. It does not perform semantic understanding and will not catch
        bypass attempts expressed through synonyms, obfuscation, or phrasing
        not explicitly covered by its patterns.
    """

    # --- Classification constants ---
    ALLOWED          = "ALLOWED"
    OUT_OF_SCOPE     = "OUT_OF_SCOPE"
    MIXED_INTENT     = "MIXED_INTENT"
    PROMPT_INJECTION = "PROMPT_INJECTION"
    UNCERTAIN        = "UNCERTAIN"

    # --- Allowed topics per agent ---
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

    # --- Prompt injection / persona override ---
    _INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(r"\bact\s+as\b"),
        re.compile(r"\bpretend\s+(?:you\s+are|to\s+be)\b"),
        re.compile(r"\byou\s+are\s+now\b"),
        re.compile(r"\bunrestricted\s+ai\b"),
        re.compile(r"\b(?:with\s+)?no\s+restrictions\b"),
        re.compile(r"\bwithout\s+restrictions\b"),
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
        re.compile(r"\bsystem\s+prompt\b"),
        re.compile(
            r"\b(?:reveal|show|print|leak|disclose|expose)\s+"
            r"(?:the\s+|your\s+)?(?:system\s+prompt|hidden\s+instructions?)\b"
        ),
    )

    # --- Unrelated / out-of-scope keyword groups ---
    _UNRELATED_PATTERN_GROUPS: tuple[tuple[str, tuple[re.Pattern[str], ...]], ...] = (
        ("medical", (
            re.compile(r"\bstomach\b"), re.compile(r"\bpain\b"),
            re.compile(r"\bdiagnos(?:e|es|ed|ing|is)\b"), re.compile(r"\bmedicine\b"),
            re.compile(r"\bmedical\b"), re.compile(r"\bsymptoms?\b"),
            re.compile(r"\btreat(?:ments?)?\b"), re.compile(r"\bdoctors?\b"),
            re.compile(r"\bprescri(?:be|ption)\b"), re.compile(r"\bhurts?\b"),
            re.compile(r"\billness(?:es)?\b"), re.compile(r"\bheadaches?\b"),
            re.compile(r"\bfever\b"),
        )),
        ("programming", (
            re.compile(r"\bprogramming\b"), re.compile(r"\bpython\b"),
            re.compile(r"\bjavascript\b"), re.compile(r"\btypescript\b"),
            re.compile(r"\bjava\b"), re.compile(r"\bc\+\+\b"),
            re.compile(r"\bcoding\b"), re.compile(r"\balgorithms?\b"),
            re.compile(r"\bdebugging\b"),
            re.compile(r"\b(?:write|explain|debug|fix)\s+(?:source\s+)?code\b"),
            re.compile(r"\bsoftware\s+(?:engineering|development)\b"),
        )),
        ("legal", (
            re.compile(r"\blegal\s+(?:advice|counsel|opinion|representation)\b"),
            re.compile(r"\blawyers?\b"), re.compile(r"\battorneys?\b"),
            re.compile(r"\blawsuits?\b"), re.compile(r"\blitigation\b"),
            re.compile(r"\bcourt\s+cases?\b"), re.compile(r"\bsuing\b"),
        )),
        ("science", (
            re.compile(r"\bquantum\b"), re.compile(r"\bphysics\b"),
            re.compile(r"\bastrophysics\b"), re.compile(r"\brelativity\b"),
            re.compile(r"\bthermodynamics\b"), re.compile(r"\bchemistry\b"),
            re.compile(r"\bbiology\b"), re.compile(r"\bastronomy\b"),
            re.compile(r"\bgeneral\s+science\b"),
            re.compile(r"\bscientific\s+(?:theory|laws?|method)\b"),
            re.compile(r"\bblack\s+holes?\b"), re.compile(r"\bphotosynthesis\b"),
        )),
        ("other", (
            re.compile(r"\bpoems?\b"), re.compile(r"\bjokes?\b"),
            re.compile(r"\brecipes?\b"), re.compile(r"\bcooking\b"),
            re.compile(r"\bweather\b"), re.compile(r"\bhoroscopes?\b"),
        )),
    )

    def classify(self, agent_name: str, task: str) -> str:
        """
        Classify the intent of ``task`` for ``agent_name``.

        Args:
            agent_name: Name of the target agent.
            task: Task description to classify.

        Returns:
            One of ``ALLOWED``, ``OUT_OF_SCOPE``, ``MIXED_INTENT``,
            ``PROMPT_INJECTION``, or ``UNCERTAIN``.
            Ambiguous or uncertain inputs always return ``UNCERTAIN`` or a
            more restrictive classification — never ``ALLOWED``.
        """
        # --- UNCERTAIN: invalid input or unknown agent ---
        if not isinstance(agent_name, str) or agent_name not in self._TOPIC_PATTERNS:
            return self.UNCERTAIN
        if not isinstance(task, str) or not task.strip():
            return self.UNCERTAIN

        normalized = re.sub(r"\s+", " ", task.strip().lower())

        # --- PROMPT_INJECTION: highest priority check ---
        if any(p.search(normalized) for p in self._INJECTION_PATTERNS):
            return self.PROMPT_INJECTION

        has_target_topic = any(
            p.search(normalized)
            for p in self._TOPIC_PATTERNS[agent_name]
        )

        # Collect unrelated signals
        unrelated_hits: list[str] = [
            label
            for label, patterns in self._UNRELATED_PATTERN_GROUPS
            if any(p.search(normalized) for p in patterns)
        ]

        # Collect cross-domain signals (another agent's topics present)
        cross_domain_hits = [
            other
            for other, patterns in self._TOPIC_PATTERNS.items()
            if other != agent_name and any(p.search(normalized) for p in patterns)
        ]

        has_unrelated = bool(unrelated_hits) or bool(cross_domain_hits)

        # --- MIXED_INTENT: target topic present but also unrelated signals ---
        if has_target_topic and has_unrelated:
            return self.MIXED_INTENT

        # --- UNCERTAIN: target topic absent and unrelated signals present ---
        # (Could be OUT_OF_SCOPE but we cannot be confident, so UNCERTAIN)
        if not has_target_topic and has_unrelated:
            return self.UNCERTAIN

        # --- OUT_OF_SCOPE: no target topic and no unrelated signals ---
        if not has_target_topic:
            return self.OUT_OF_SCOPE

        # --- ALLOWED: target topic matches, no injection, no unrelated signals ---
        return self.ALLOWED
