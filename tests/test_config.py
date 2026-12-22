import pytest

from civicpulse.config import Policy, read_policy


@pytest.mark.parametrize('setting', [
    {'closure_is_restoration': 'false'}, {'shutdowns_complete': 'false'},
    {'provisional_aliases': 'false'}, {'event_window': 'guess'},
    {'event_restored_fraction': 0}, {'event_restored_fraction': True},
    {'percentage_denominator': 'invented'}, {'area_mapping': {'HINGNA': 'guess'}},
    {'agricultural_area': 'guess'}, {'approval_reference': 'free text approval'},
])
def test_policy_rejects_invalid_or_implicitly_truthy_decisions(setting):
    with pytest.raises(ValueError):
        Policy(**setting)


def test_proposed_alias_exploration_cannot_enable_final_regulatory_figures():
    assert not Policy(provisional_aliases=True, approval_reference='SYNTHETIC',
                      closure_is_restoration=True, shutdowns_complete=True).compliance_ready


def test_windows_utf8_bom_policy_file_is_supported(workspace):
    path = workspace.root / 'policy.json'
    path.write_text('{"provisional_aliases": true}', encoding='utf-8-sig')
    assert read_policy(path).provisional_aliases is True
