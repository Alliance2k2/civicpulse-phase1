"""Nonconfidential fixtures: all source rows are constructed, never client data."""
import csv
from pathlib import Path
from uuid import uuid4

import pytest

from civicpulse.config import Policy
from civicpulse.loader import FIELDS, load
from civicpulse.warehouse import build


def docket(key='VU1', opened='2025-11-01T00:00:00', closed='2025-11-01T04:00:00',
           category='NO SUPPLY', subdivision='DHARAMPETH', status='CLOSED', feeder='F-DHA-01', consumer='RES'):
    return dict(zip(FIELDS, (key, opened, closed, category, subdivision, status, feeder, consumer)))


class Workspace:
    def __init__(self):
        self.root = Path('data/tests') / uuid4().hex
        self.root.mkdir(parents=True)
        self.output = self.root / 'output'
        self.targets = self.root / 'VUVL_dockets_targets.csv'
        self.targets.write_text('NATURE,URBAN_HRS,RURAL_HRS\nNO SUPPLY,4,24\nLINE SNAPPED,6,24\n'
                                'TRANSFORMER,24,48\nVOLTAGE,240,240\nMETER,168,360\nSTREET LIGHT,72,168\n')
        self.shutdowns = self.root / 'shutdowns.csv'
        self.shutdowns.write_text('feeder,start_at,end_at\n')

    def source(self, rows, month='2025_11'):
        path = self.root / f'VUVL_dockets_{month}.csv'
        with path.open('w', encoding='utf-8', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        return path

    def ingest(self, rows, month='2025_11'):
        path = self.source(rows, month)
        load(path, self.output)
        return path

    def build(self, policy=None):
        return build(self.output, self.targets, policy or Policy(), self.shutdowns)


@pytest.fixture
def workspace():
    return Workspace()


@pytest.fixture
def approved_test_policy():
    """Approval identifiers here are synthetic test inputs, never client approval."""
    return Policy(area_mapping={'DHARAMPETH': 'URBAN', 'HINGNA': 'RURAL'},
                  closure_is_restoration=True, shutdowns_complete=True,
                  approval_reference='SYNTHETIC-TEST-ONLY', percentage_denominator='received')


@pytest.fixture
def analytical_workspace(workspace, approved_test_policy):
    workspace.ingest([
        docket(),
        docket('VU2', '2025-11-01T01:00:00', '2025-11-02T03:00:00', subdivision='HINGNA', feeder='F-HIN-01'),
        docket('VU3', '2025-11-01T02:00:00', '', status='OPEN'),
        docket('VU4', '2025-11-02T00:00:00', '2025-11-02T02:00:00', subdivision='HINGNA', feeder='F-HIN-01'),
    ])
    workspace.build(approved_test_policy)
    return workspace
