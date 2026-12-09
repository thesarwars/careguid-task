import dataclasses
from dataclasses import dataclass

from validationio.choices import IssueSeverity, RuleCode


@dataclass
class Issue:
    rule: RuleCode
    severity: IssueSeverity
    message: str
    field: str = ""
    details: dict = dataclasses.field(default_factory=dict)
