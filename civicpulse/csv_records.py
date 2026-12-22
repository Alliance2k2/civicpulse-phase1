"""Strict CSV parsing with optional safe quarantine of field-count failures."""
import csv
import io
from civicpulse.loader import FIELDS


class CSVStructureError(ValueError):
    """A file-level structural failure, never an individual accepted reject."""


def read_records(payload: bytes, quarantine_malformed: bool = False):
    """Return header and (logical row, physical start/end, row, malformed).

    Invalid encoding, ambiguous quoting and invalid headers fail the entire file.
    Width failures have known record boundaries; no raw payload is retained.
    """
    reader = csv.reader(io.StringIO(payload.decode('utf-8-sig'), newline=''), strict=True)
    header = next(reader, [])
    if len(header) != len(set(header)) or not set(FIELDS).issubset(header):
        raise CSVStructureError('Missing or duplicate required CSV columns')
    records = []
    previous = reader.line_num
    try:
        for number, values in enumerate(reader, 1):
            start, end = previous + 1, reader.line_num
            previous = end
            malformed = len(values) != len(header)
            if malformed and not quarantine_malformed:
                error = CSVStructureError('Malformed CSV row; month not replaced')
                error.records_seen = number
                raise error
            # Do not guess which cells shifted, even if some look usable.
            row = dict.fromkeys(FIELDS, '') if malformed else dict(zip(header, values))
            records.append((number, start, end, row, malformed))
    except csv.Error as error:
        error.records_seen = len(records)
        raise
    return header, records
