"""Explicit analysis policy; unset client decisions never acquire guessed values."""
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class Policy:
    provisional_aliases: bool = False
    area_mapping: dict[str, str] = field(default_factory=dict)
    agricultural_area: str | None = None
    closure_is_restoration: bool = False
    shutdowns_complete: bool = False
    event_window: str | None = None
    event_restored_fraction: float | None = None
    approval_reference: str | None = None
    percentage_denominator: str | None = None
    demonstration: bool = False
    validation_mappings: dict = field(default_factory=dict)

    def __post_init__(self):
        from civicpulse.mappings import check_registry
        if not isinstance(self.validation_mappings, dict):
            raise ValueError('Validation mappings must be an object')
        check_registry(self.validation_mappings)
        if not isinstance(self.area_mapping, dict):
            raise ValueError('Area mapping must be an object')
        if any(v not in ('URBAN', 'RURAL') for v in self.area_mapping.values()):
            raise ValueError('Area mapping values must be URBAN or RURAL')
        if self.agricultural_area not in (None, 'URBAN', 'RURAL'):
            raise ValueError('Invalid agricultural classification')
        if self.event_window not in (None, 'anchored', 'successive'):
            raise ValueError('Event window must be anchored or successive')
        if self.percentage_denominator not in (None, 'received', 'closed'):
            raise ValueError('Percentage denominator must be received or closed')
        if self.event_restored_fraction is not None and (
            isinstance(self.event_restored_fraction, bool) or
            not isinstance(self.event_restored_fraction, (int, float)) or
            not 0 < self.event_restored_fraction <= 1):
            raise ValueError('Event restoration fraction must be numeric in (0, 1]')
        if not all(isinstance(value, bool) for value in
                   (self.provisional_aliases, self.shutdowns_complete, self.closure_is_restoration, self.demonstration)):
            raise ValueError('Policy switches must be booleans')
        if self.approval_reference is not None and not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', self.approval_reference):
            raise ValueError('Approval reference must be an opaque ID')

    @property
    def compliance_ready(self) -> bool:
        return bool(self.approval_reference and self.closure_is_restoration and self.shutdowns_complete
                    and not self.provisional_aliases)

    def to_dict(self) -> dict:
        return asdict(self)


def read_policy(path: Path | None) -> Policy:
    return Policy(**json.loads(path.read_text(encoding='utf-8-sig'))) if path else Policy()
