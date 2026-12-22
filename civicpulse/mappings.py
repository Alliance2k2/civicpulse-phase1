"""Versioned declarations: a proposal never becomes client approval implicitly."""
import re


def check_registry(registry: dict) -> None:
    from civicpulse.validation import CATEGORIES, OUT_OF_SCOPE, SUBDIVISIONS
    if not registry:
        return
    if not isinstance(registry, dict) or set(registry) != {'version', 'status', 'approval_reference', 'category', 'subdivision'}:
        raise ValueError('Mapping registry must use the documented schema')
    if not isinstance(registry['version'], str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', registry['version']):
        raise ValueError('Mapping version must be an opaque identifier')
    if registry['status'] not in ('proposed', 'approved'):
        raise ValueError('Invalid mapping approval status')
    ref = registry['approval_reference']
    if ref is not None and (not isinstance(ref, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', ref)):
        raise ValueError('Invalid mapping approval reference')
    if registry['status'] == 'approved' and not ref:
        raise ValueError('Approved mappings require an external approval reference')
    for field, allowed in [('category', CATEGORIES + OUT_OF_SCOPE), ('subdivision', SUBDIVISIONS)]:
        aliases = registry[field]
        if not isinstance(aliases, dict) or any(not isinstance(k, str) or not k.strip() or
                len(k) > 80 or v not in allowed or (k in allowed and k != v)
                for k, v in aliases.items()):
            raise ValueError('Invalid mapping source or canonical destination')
