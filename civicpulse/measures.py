"""Authoritative, parameterized queries shared by the dashboard and reports."""
import json
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta


@dataclass(frozen=True)
class Filters:
    start: date
    end: date
    category: str | None = None
    subdivision: str | None = None
    area: str | None = None
    mode: str = 'dockets'

    def __post_init__(self):
        if self.end < self.start:
            raise ValueError('End date must not precede start date')
        if self.mode not in ('dockets', 'events'):
            raise ValueError('Mode must be dockets or events')

    @property
    def cutoff(self) -> datetime:
        return datetime.combine(self.end + timedelta(days=1), time.min)


def relation(filters: Filters) -> str:
    return 'fact_complaints' if filters.mode == 'dockets' else 'fact_feeder_events'


def conditions(filters: Filters) -> tuple[str, list]:
    where, params = [], []
    for column in ('category', 'subdivision', 'area'):
        value = getattr(filters, column)
        if value is not None:
            where.append(f'{column} = ?')
            params.append(value)
    return (' AND '.join(where) or 'TRUE'), params


def metadata(con) -> dict:
    return json.loads(con.execute('SELECT report_json FROM build_metadata').fetchone()[0])


def assert_current(con) -> None:
    """Prevent serving analytics after ingestion changed the underlying versions."""
    built = metadata(con)['source_versions']
    current = [list(r) for r in con.execute('SELECT month, sha256 FROM run_log ORDER BY month').fetchall()]
    if built != current:
        raise ValueError('Warehouse is stale; run the analytical build again')


def summary(con, filters: Filters) -> dict:
    assert_current(con)
    where, params = conditions(filters)
    table = relation(filters)
    query = f'''WITH cohort AS (SELECT * FROM {table} WHERE {where}
        AND opened_at >= ? AND opened_at < ?)
        SELECT count(*) AS received,
          count(*) FILTER (WHERE closed_at < ?) AS closed,
          count(*) FILTER (WHERE closed_at IS NULL OR closed_at >= ?) AS open_in_cohort,
          median(closure_hours) FILTER (WHERE closed_at < ?) AS median_closure_hours,
          quantile_cont(closure_hours, 0.9) FILTER (WHERE closed_at < ?) AS p90_closure_hours,
          count(*) FILTER (WHERE performance_eligible) AS eligible_received,
          count(*) FILTER (WHERE performance_eligible AND closed_at < ?) AS eligible_closed,
          count(*) FILTER (WHERE performance_eligible AND closed_at < ? AND within_standard) AS within_standard,
          count(*) FILTER (WHERE performance_eligible AND closed_at < ? AND within_standard IS FALSE) AS late_closed
        FROM cohort'''
    cutoff = filters.cutoff
    cursor = con.execute(query, params + [filters.start, cutoff] + [cutoff] * 7)
    result = dict(zip([c[0] for c in cursor.description], cursor.fetchone()))
    backlog = con.execute(f'''SELECT count(*),
        median(date_diff('second', opened_at, ?)/3600.0),
        count(*) FILTER (WHERE performance_eligible AND date_diff('second', opened_at, ?)/3600.0 > target_hours)
        FROM {table} WHERE {where} AND opened_at < ? AND (closed_at IS NULL OR closed_at >= ?)''',
        [cutoff, cutoff] + params + [cutoff, cutoff]).fetchone()
    result.update(open_backlog=backlog[0], median_backlog_age_hours=backlog[1], pending_beyond_standard=backlog[2])
    meta = metadata(con)
    denominator_rule = meta['policy'].get('percentage_denominator')
    denominator = result['eligible_received' if denominator_rule == 'received' else 'eligible_closed']
    result['percent_within_standard'] = (100.0 * result['within_standard'] / denominator
                                         if meta['compliance_ready'] and denominator_rule and denominator else None)
    result['compliance_available'] = meta['compliance_ready']
    if not meta['compliance_ready']:
        for key in ('within_standard', 'late_closed', 'pending_beyond_standard'):
            result[key] = None
    return result


def trend(con, filters: Filters):
    assert_current(con)
    where, params = conditions(filters)
    return con.execute(f'''WITH f AS (SELECT * FROM {relation(filters)} WHERE {where}),
        opened AS (SELECT opened_at::DATE AS date, count(*) AS n FROM f GROUP BY 1),
        closed AS (SELECT closed_at::DATE AS date, count(*) AS n FROM f WHERE closed_at IS NOT NULL GROUP BY 1),
        carry AS (SELECT count(*) AS n FROM f WHERE opened_at < ? AND (closed_at IS NULL OR closed_at >= ?)),
        days AS (SELECT d::DATE AS date FROM generate_series(?::DATE, ?::DATE, INTERVAL 1 DAY) t(d)),
        activity AS (SELECT date, COALESCE(o.n, 0) AS opened, COALESCE(c.n, 0) AS closed
                     FROM days LEFT JOIN opened o USING(date) LEFT JOIN closed c USING(date))
        SELECT *, (SELECT n FROM carry) + sum(opened-closed) OVER (ORDER BY date) AS backlog FROM activity ORDER BY date''',
        params + [filters.start, filters.start, filters.start, filters.end]).df()


def rankings(con, filters: Filters, group: str = 'subdivision'):
    assert_current(con)
    if group not in ('subdivision', 'area', 'category'):
        raise ValueError('Unsupported ranking dimension')
    where, params = conditions(filters)
    frame = con.execute(f'''SELECT {group}, count(*) AS received,
        count(*) FILTER (WHERE closed_at < ?) AS closed,
        median(closure_hours) FILTER (WHERE closed_at < ?) AS median_closure_hours,
        quantile_cont(closure_hours, .9) FILTER (WHERE closed_at < ?) AS p90_closure_hours,
        count(*) FILTER (WHERE performance_eligible) AS eligible_received,
        count(*) FILTER (WHERE performance_eligible AND closed_at < ? AND within_standard) AS within_standard
        FROM {relation(filters)} WHERE {where} AND opened_at >= ? AND opened_at < ?
        GROUP BY {group} ORDER BY median_closure_hours DESC NULLS LAST, {group}''',
        [filters.cutoff] * 4 + params + [filters.start, filters.cutoff]).df()
    if not metadata(con)['compliance_ready']:
        frame['within_standard'] = None
    return frame


def duration_distribution(con, filters: Filters):
    assert_current(con)
    where, params = conditions(filters)
    return con.execute(f'''SELECT closure_hours FROM {relation(filters)} WHERE {where}
        AND opened_at >= ? AND opened_at < ? AND closed_at < ? ORDER BY closure_hours''',
        params + [filters.start, filters.cutoff, filters.cutoff]).df()


def compliance_trend(con, filters: Filters):
    """Monthly received cohorts with explicit eligibility and percentage coverage."""
    assert_current(con)
    where, params = conditions(filters)
    frame = con.execute(f'''SELECT strftime(opened_at, '%Y-%m') AS month, area,
        count(*) AS received, count(*) FILTER (WHERE performance_eligible) AS eligible_received,
        count(*) FILTER (WHERE performance_eligible AND closed_at < ? AND within_standard) AS within_standard,
        count(*) FILTER (WHERE performance_eligible AND closed_at < ?) AS eligible_closed
        FROM {relation(filters)} WHERE {where} AND opened_at >= ? AND opened_at < ? GROUP BY 1,2 ORDER BY 1,2''',
        [filters.cutoff, filters.cutoff] + params + [filters.start, filters.cutoff]).df()
    meta = metadata(con)
    rule = meta['policy'].get('percentage_denominator')
    denominator = 'eligible_received' if rule == 'received' else 'eligible_closed'
    frame['percent_within_standard'] = [100 * r.within_standard / getattr(r, denominator)
        if meta['compliance_ready'] and rule and getattr(r, denominator) else None for r in frame.itertuples()]
    if not meta['compliance_ready']:
        frame['within_standard'] = None
    return frame


def breaches(con, filters: Filters):
    """Safe docket/event references with late closure or pending-beyond-standard."""
    assert_current(con)
    where, params = conditions(filters)
    identity = 'docket_no' if filters.mode == 'dockets' else 'event_id'
    return con.execute(f'''SELECT {identity} AS reference, category, subdivision, area,
        strftime(opened_at, '%Y-%m') AS logged_month, target_hours,
        CASE WHEN closed_at < ? THEN 'LATE_CLOSURE' ELSE 'PENDING_BEYOND_STANDARD' END AS breach
        FROM {relation(filters)} WHERE {where} AND performance_eligible
        AND opened_at >= ? AND opened_at < ? AND (
           (closed_at < ? AND within_standard IS FALSE) OR
           ((closed_at IS NULL OR closed_at >= ?) AND date_diff('second', opened_at, ?)/3600.0 > target_hours))
        ORDER BY subdivision, logged_month, reference''',
        [filters.cutoff] + params + [filters.start, filters.cutoff] + [filters.cutoff]*3).df()
