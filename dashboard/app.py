"""Local management dashboard; only safe warehouse aggregates are displayed."""
import os
import time
from datetime import date, timedelta
from pathlib import Path

import duckdb
import plotly.express as px
import streamlit as st

from civicpulse.measures import (Filters, breaches, compliance_trend, duration_distribution, metadata, rankings,
                                summary, trend)
from civicpulse.reports import month_bounds, monthly_statement, weekly_position

st.set_page_config(page_title='CivicPulse | Service Analytics', page_icon='⚡', layout='wide')
st.markdown('''<style>
    .stApp {background: #f6f8fc;}
    [data-testid="stMetric"] {background:white; border:1px solid #dce3ef;
        border-radius:12px; padding:18px;}
    h1,h2,h3 {color:#132d50;}
    [data-testid="stSidebar"] {background:#eaf0f8;}
    </style>''', unsafe_allow_html=True)

st.title('CivicPulse')
st.caption('VIDARBHA URJA VITARAN LIMITED · SERVICE ANALYTICS · RELEASE 1.0')
database = Path(os.environ.get('CIVICPULSE_DB', 'data/civicpulse.duckdb'))
if not database.is_file():
    st.info('No data has been loaded. Ask the project operator to run the pipeline.')
    st.stop()


@st.cache_data(ttl=60, max_entries=32)
def options(path, modified):
    with duckdb.connect(path, read_only=True) as con:
        meta = metadata(con)
        categories = [r[0] for r in con.execute('SELECT category FROM dim_category ORDER BY 1').fetchall()]
        subdivisions = [r[0] for r in con.execute('SELECT subdivision FROM dim_subdivision ORDER BY 1').fetchall()]
        bounds = con.execute('SELECT min(date), max(date) FROM dim_calendar').fetchone()
        return meta, categories, subdivisions, bounds


@st.cache_data(ttl=60, max_entries=32)
def load_view(path, modified, filters):
    with duckdb.connect(path, read_only=True) as con:
        return {'summary': summary(con, filters), 'trend': trend(con, filters),
                'rankings': rankings(con, filters), 'areas': rankings(con, filters, 'area'),
                'durations': duration_distribution(con, filters)}


try:
    modified = database.stat().st_mtime_ns
    meta, categories, subdivisions, bounds = options(str(database), modified)
except Exception:
    st.info('The analytical tables are not ready. Ask the project operator to rebuild the warehouse.')
    st.stop()

if meta['policy'].get('demonstration', False):
    st.warning('SYNTHETIC DEMONSTRATION — no client records. All observations, classifications, '
               'standards and event assumptions are illustrative software examples, not client findings or approvals.')

page = st.sidebar.radio('Workspace', ['Executive overview', 'Subdivision performance', 'Feeder-event analysis',
                                     'Regulatory compliance', 'Data quality', 'Official reports'])
months = [r[0] for r in meta['source_versions']]
month = st.sidebar.selectbox('Month', ['All months'] + months)
default_range = ((month_bounds(months[0])[0], month_bounds(months[-1])[1] - timedelta(days=1))
                 if month == 'All months' else (month_bounds(month)[0], month_bounds(month)[1] - timedelta(days=1)))
selected_dates = st.sidebar.date_input('Date range', value=default_range, min_value=bounds[0],
                                      max_value=bounds[1], key=f'dates_{month}')
if len(selected_dates) != 2:
    st.info('Choose both a start date and an end date.')
    st.stop()
category = st.sidebar.selectbox('Complaint category', ['All categories'] + categories)
subdivision = st.sidebar.selectbox('Subdivision', ['All subdivisions'] + subdivisions)
area = st.sidebar.selectbox('Area classification', ['All areas', 'URBAN', 'RURAL', 'UNKNOWN'])
mode = st.sidebar.selectbox('Analysis unit', ['dockets', 'events'])
if mode == 'events' and not meta['events']['available']:
    st.info('Event analysis is unavailable until the feeder-window rule is selected explicitly.')
    st.stop()
filters = Filters(selected_dates[0], selected_dates[1],
                  None if category == 'All categories' else category,
                  None if subdivision == 'All subdivisions' else subdivision,
                  None if area == 'All areas' else area, mode)
if not meta['compliance_ready']:
    st.warning('Regulatory performance is unavailable: client decisions and the complete shutdown list are pending. '
               'Durations below measure clerk closure time, a provisional restoration proxy.')
if meta['policy']['provisional_aliases']:
    st.info('This build uses proposed spelling mappings. Their transformation audit is retained; client approval is pending.')
started = time.perf_counter()
try:
    view = load_view(str(database), modified, filters)
except Exception:
    st.warning('The data changed after the analytical build. Ask the operator to rebuild the warehouse.')
    st.stop()
elapsed = time.perf_counter() - started
s = view['summary']
if not s['received']:
    st.info('No records match this received-date selection. Historical backlog may still exist.')


def number(value, decimals=0):
    return '—' if value is None else f'{value:,.{decimals}f}'


def download(frame, label, filename):
    st.download_button(label, frame.to_csv(index=False).encode('utf-8'), filename, 'text/csv')


if page == 'Executive overview':
    cols = st.columns(4)
    for col, label, value in zip(cols, ['Received', 'Closed in received cohort', 'Backlog at period end', 'Within standard'],
                                 [number(s['received']), number(s['closed']), number(s['open_backlog']),
                                  number(s['percent_within_standard'], 1) + ('%' if s['percent_within_standard'] is not None else '')]):
        col.metric(label, value)
    left, right = st.columns(2)
    left.metric('Median closure duration · hours', number(s['median_closure_hours'], 2))
    right.metric('P90 closure duration · hours', number(s['p90_closure_hours'], 2))
    st.subheader('Daily activity')
    st.plotly_chart(px.line(view['trend'], x='date', y=['opened', 'closed'],
                            color_discrete_sequence=['#1857a4', '#13a58c']), width='stretch')
    left, right = st.columns(2)
    with left:
        st.subheader('Open backlog')
        st.plotly_chart(px.area(view['trend'], x='date', y='backlog', color_discrete_sequence=['#1857a4']), width='stretch')
    with right:
        st.subheader('Closure duration distribution')
        st.plotly_chart(px.histogram(view['durations'], x='closure_hours', nbins=35,
                                    color_discrete_sequence=['#d99426']), width='stretch')
    monthly = view['trend'].copy()
    monthly['month'] = monthly['date'].dt.strftime('%Y-%m')
    monthly = monthly.groupby('month', as_index=False)['opened'].sum()
    st.subheader('Monthly complaint volume')
    st.plotly_chart(px.bar(monthly, x='month', y='opened', color_discrete_sequence=['#1857a4']), width='stretch')
elif page == 'Subdivision performance':
    st.subheader('Subdivision ranking · longest median closure duration first')
    st.caption('Durations use closed records in the received-date cohort. They are not compliance rankings.')
    st.dataframe(view['rankings'], hide_index=True, width='stretch')
    st.plotly_chart(px.bar(view['rankings'], x='subdivision', y='median_closure_hours',
                            color_discrete_sequence=['#1857a4']), width='stretch')
    download(view['rankings'], 'Download aggregate ranking', 'subdivision_performance.csv')
elif page == 'Feeder-event analysis':
    st.subheader('Feeder-event analysis')
    if not meta['events']['available']:
        st.info('The 30-minute window interpretation is unresolved. No event count is presented.')
    else:
        st.write({'window': meta['events']['window'], 'unassigned_missing_feeder': meta['events']['unassigned_missing_feeder'],
                  'restored_fraction': meta['events']['restored_fraction']})
        st.caption('Event mode covers no-supply records with known feeders. Missing-feeder records are retained unassigned. '
                   'Use the analysis-unit filter to compare docket and event measures. Cross-subdivision events use “Multiple”.')
        st.dataframe(view['trend'], hide_index=True, width='stretch')
elif page == 'Regulatory compliance':
    st.subheader('Urban and rural performance')
    st.dataframe(view['areas'], hide_index=True, width='stretch')
    if not meta['compliance_ready']:
        st.info('Urban/rural compliance, the monthly gap and breach lists cannot be finalized without approved classifications, '
                'restoration-time interpretation and shutdown exclusions. UNKNOWN is retained explicitly.')
    else:
        st.metric('Within standard', number(s['percent_within_standard'], 1))
        st.metric('Pending beyond standard', number(s['pending_beyond_standard']))
        st.caption('Unclassified and otherwise ineligible records are excluded from regulatory measures, with coverage shown.')
        with duckdb.connect(str(database), read_only=True) as con:
            compliance = compliance_trend(con, filters)
            breach_rows = breaches(con, filters)
        st.plotly_chart(px.line(compliance, x='month', y='percent_within_standard', color='area'), width='stretch')
        gap = compliance.pivot(index='month', columns='area', values='percent_within_standard')
        if 'URBAN' in gap and 'RURAL' in gap:
            gap['urban_minus_rural_pp'] = gap['URBAN'] - gap['RURAL']
            st.plotly_chart(px.line(gap.reset_index(), x='month', y='urban_minus_rural_pp'), width='stretch')
        st.dataframe(breach_rows.groupby(['subdivision', 'logged_month', 'breach']).size().reset_index(name='dockets'), hide_index=True)
        download(breach_rows, 'Download breach references', 'breach_references.csv')
elif page == 'Data quality':
    st.subheader('Source reconciliation and analytical eligibility')
    with duckdb.connect(str(database), read_only=True) as con:
        quality = con.execute('SELECT * FROM data_quality_summary ORDER BY month, disposition').df()
        reasons = con.execute('SELECT month, reason_code, count(*) AS rows FROM rejects GROUP BY ALL ORDER BY 1, 2').df()
        runs = con.execute('SELECT month, rows_read, rows_loaded, rows_set_aside FROM run_log ORDER BY month').df()
    st.caption('Quality totals describe the whole build, independently of dashboard date/category filters. '
               'A row can have multiple reasons; reason counts need not sum to source counts.')
    st.dataframe(runs, hide_index=True, width='stretch')
    st.dataframe(quality, hide_index=True, width='stretch')
    st.dataframe(reasons, hide_index=True, width='stretch')
    download(reasons, 'Download aggregate reason counts', 'quality_reasons.csv')
elif page == 'Official reports':
    st.subheader('Official report layouts · draft')
    st.caption('Report controls below define their own full-month and weekly cuts. Other sidebar filters do not alter these layouts.')
    report_month = st.selectbox('Statement month', months)
    report_area = st.selectbox('Statement subdivision', ['All subdivisions'] + subdivisions)
    week_start = st.date_input('Week starting', value=selected_dates[0])
    with duckdb.connect(str(database), read_only=True) as con:
        statement = monthly_statement(con, report_month, None if report_area == 'All subdivisions' else report_area)
        weekly = weekly_position(con, week_start, week_start + timedelta(days=6))
    st.markdown('**Monthly Standards of Performance statement**')
    st.dataframe(statement, hide_index=True, width='stretch')
    st.caption('Received-month cohort; pending measured at month end. Blank compliance cells mean unavailable. '
               'Percentage denominator and official acceptance require client confirmation.')
    download(statement, 'Download draft monthly statement', f'statement_{report_month}.csv')
    st.markdown('**Weekly Docket Position**')
    st.dataframe(weekly, hide_index=True, width='stretch')
    download(weekly, 'Download weekly docket position', 'weekly_position.csv')

st.caption(f'Aggregate query response: {elapsed:.3f} s · Closure time is measured in source local time · '
           f'Build {meta["build_id"][:8]}')
