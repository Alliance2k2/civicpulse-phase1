"""Authoritative, parameterized queries shared by the dashboard and reports."""
import json
from dataclasses import dataclass
from dataclasses import replace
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


def monthly_statistics(con, filters: Filters):
    """Received-month cohorts; observed closures before the selected end cutoff.

    Sample sizes accompany quantiles. Open records are not zero-duration closures.
    Months are descriptive, with no causal or seasonal-model inference.
    """
    assert_current(con)
    where, params = conditions(filters)
    return con.execute(f'''SELECT strftime(opened_at, '%Y-%m') AS month, area,
        count(*) AS received, count(*) FILTER (WHERE closed_at < ?) AS closed,
        median(closure_hours) FILTER (WHERE closed_at < ?) AS median_closure_hours,
        quantile_cont(closure_hours,.9) FILTER (WHERE closed_at < ?) AS p90_closure_hours
        FROM {relation(filters)} WHERE {where} AND opened_at >= ? AND opened_at < ?
        GROUP BY 1,2 ORDER BY 1,2''',
        [filters.cutoff]*3 + params + [filters.start,filters.cutoff]).df()


def coverage(con, filters: Filters) -> dict:
    """Coverage of this received cohort, independent of regulatory approval."""
    assert_current(con)
    where, params = conditions(filters)
    # Feeder absence refers to dockets, not already-grouped feeder events.
    feeder = ("count(*) FILTER (WHERE category='NO SUPPLY' AND feeder IS NULL)"
              if filters.mode == 'dockets' else 'NULL::BIGINT')
    cursor = con.execute(f'''SELECT count(*) AS received,
        count(*) FILTER (WHERE area='UNKNOWN') AS unknown_area,
        count(*) FILTER (WHERE subdivision='Unallocated') AS unallocated,
        count(*) FILTER (WHERE category='NO SUPPLY') AS no_supply,
        {feeder} AS no_supply_missing_feeder,
        count(*) FILTER (WHERE closed_at < ?) AS observed_closures,
        count(*) FILTER (WHERE closed_at IS NULL OR closed_at >= ?) AS not_closed_at_cutoff
        FROM {relation(filters)} WHERE {where} AND opened_at >= ? AND opened_at < ?''',
        [filters.cutoff,filters.cutoff]+params+[filters.start,filters.cutoff])
    return dict(zip([c[0] for c in cursor.description],cursor.fetchone()))


def previous_period_change(con, filters: Filters) -> dict:
    """Received growth only, against a fully loaded equal-length prior interval."""
    length=filters.end-filters.start+timedelta(days=1)
    previous=replace(filters,start=filters.start-length,end=filters.start-timedelta(days=1))
    loaded={r[0] for r in metadata(con)['source_versions']}
    days=(previous.start+timedelta(days=i) for i in range(length.days))
    if any(d.strftime('%Y-%m') not in loaded for d in days):
        return {'available':False,'percent':None,'reason':'Previous interval is not fully loaded.'}
    current=summary(con,filters)['received']
    before=summary(con,previous)['received']
    return {'available':True,'previous_received':before,'percent':100*(current-before)/before if before else None,
            'start':previous.start.isoformat(),'end':previous.end.isoformat(),
            'reason':None if before else 'Previous received count is zero.'}


def subdivision_diagnostics(con, filters: Filters):
    """Cohort rankings plus historical backlog and explicit closed-breach rate."""
    frame=rankings(con,filters)
    where,params=conditions(filters)
    extra=con.execute(f'''SELECT subdivision,
        count(*) FILTER (WHERE closed_at IS NULL OR closed_at >= ?) AS open_backlog,
        count(*) FILTER (WHERE opened_at>=? AND performance_eligible AND closed_at<?) AS eligible_closed,
        count(*) FILTER (WHERE opened_at>=? AND performance_eligible AND closed_at<? AND within_standard IS FALSE) AS late_closed,
        min(target_hours) FILTER (WHERE opened_at>=? AND performance_eligible) AS min_target_hours,
        max(target_hours) FILTER (WHERE opened_at>=? AND performance_eligible) AS max_target_hours
        FROM {relation(filters)} WHERE {where} AND opened_at<? GROUP BY 1''',
        [filters.cutoff,filters.start,filters.cutoff,filters.start,filters.cutoff,
         filters.start,filters.start]+params+[filters.cutoff]).df()
    # Retain all canonical subdivisions even when there are no receipts.
    dimensions=con.execute('SELECT subdivision FROM dim_subdivision ORDER BY 1').df()
    if filters.mode=='events':
        import pandas as pd
        dimensions=pd.concat([dimensions,frame[['subdivision']]],ignore_index=True).drop_duplicates()
    if filters.subdivision is not None:
        dimensions=dimensions[dimensions['subdivision']==filters.subdivision]
    result=dimensions.merge(frame,on='subdivision',how='left').merge(extra,on='subdivision',how='left')
    for col in ('received','closed','eligible_received','open_backlog','eligible_closed','late_closed'):
        result[col]=result[col].fillna(0).astype('int64')
    meta=metadata(con)
    rule=meta['policy'].get('percentage_denominator')
    result['percent_within_standard']=[100*r.within_standard/(r.eligible_received if rule=='received' else r.eligible_closed)
        if meta['compliance_ready'] and rule and (r.eligible_received if rule=='received' else r.eligible_closed) else None
        for r in result.itertuples()]
    result['late_closed_percent']=[100*r.late_closed/r.eligible_closed
        if meta['compliance_ready'] and r.eligible_closed else None for r in result.itertuples()]
    if not meta['compliance_ready']:
        result['late_closed']=None
        result['min_target_hours']=None
        result['max_target_hours']=None
    return result.sort_values(['median_closure_hours','subdivision'],ascending=[False,True],na_position='last')


def event_diagnostics(con, filters: Filters) -> dict:
    """No-supply feeder coverage and event cohorts; no inferred assignments."""
    assert_current(con)
    selected=replace(filters,mode='dockets',category='NO SUPPLY')
    where,params=conditions(selected)
    feeders=con.execute(f'''SELECT COALESCE(feeder,'UNASSIGNED') AS feeder,count(*) AS dockets
        FROM fact_complaints WHERE {where} AND opened_at>=? AND opened_at<?
        GROUP BY 1 ORDER BY dockets DESC,feeder''',params+[filters.start,filters.cutoff]).df()
    result={'coverage':coverage(con,selected),'feeders':feeders,'available':metadata(con)['events']['available']}
    if result['available']:
        events=replace(selected,mode='events')
        result['summary']=summary(con,events)
        result['monthly']=monthly_statistics(con,events)
        result['impact']=con.execute(f'''SELECT event_id,feeder,subdivision,area,opened_at,
            closed_at,dockets,closure_hours FROM fact_feeder_events WHERE {where}
            AND opened_at>=? AND opened_at<? ORDER BY dockets DESC,opened_at,event_id LIMIT 25''',
            params+[filters.start,filters.cutoff]).df()
    return result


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
