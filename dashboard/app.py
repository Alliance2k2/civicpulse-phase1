"""Premium utility operations workspace over shared, privacy-safe measures."""
import os
import time
from dataclasses import replace
from datetime import timedelta
from html import escape
from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from civicpulse.measures import (Filters, summary, trend, rankings, metadata, coverage,
    duration_distribution, monthly_statistics, previous_period_change,
    subdivision_diagnostics, event_diagnostics, compliance_trend, breaches)
from civicpulse.quality_metrics import quality_metrics
from civicpulse.reports import month_bounds, monthly_statement, weekly_position, printable_report

STARTED=time.perf_counter()
st.set_page_config(page_title='CivicPulse | Operations Center',page_icon='⚡',layout='wide')
st.markdown('<style>'+Path(__file__).with_name('style.css').read_text(encoding='utf-8')+'</style>',unsafe_allow_html=True)
PAGES={'Executive overview':('◈','Executive Overview'),
       'Subdivision performance':('▦','Subdivision Performance'),
       'Feeder-event analysis':('ϟ','Feeder Events'),
       'Regulatory compliance':('◎','Regulatory Compliance'),
       'Data quality':('✓','Data Quality'),'Official reports':('▤','Official Reports')}
COLORS=['#38BDF8','#2DD4BF','#F59E0B','#A78BFA','#EF4444','#94A3B8']
px.defaults.color_discrete_sequence=COLORS
st.markdown('<div class="cp-eyebrow">UTILITY OPERATIONS CENTER</div>',unsafe_allow_html=True)
st.title('CivicPulse')
st.caption('Electricity Service Analytics Platform · Release 1.0')
st.sidebar.markdown('### ⚡ CivicPulse\nElectricity service intelligence')
database=Path(os.environ.get('CIVICPULSE_DB','data/civicpulse.duckdb'))
if not database.is_file():
    st.info('No analytical warehouse is available. Ask the project operator to load and validate the source files.')
    st.stop()


@st.cache_data(ttl=300,max_entries=64,show_spinner=False)
def options(path,modified):
    with duckdb.connect(path,read_only=True) as con:
        return (metadata(con),[r[0] for r in con.execute('SELECT category FROM dim_category ORDER BY 1').fetchall()],
                [r[0] for r in con.execute('SELECT subdivision FROM dim_subdivision ORDER BY 1').fetchall()],
                con.execute('SELECT min(date),max(date) FROM dim_calendar').fetchone())


@st.cache_data(ttl=300,max_entries=128,show_spinner=False)
def load_view(path,modified,filters,page,panel):
    with duckdb.connect(path,read_only=True) as con:
        view={'summary':summary(con,filters)}
        if page=='Executive overview':
            view.update(coverage=coverage(con,filters),change=previous_period_change(con,filters))
            view['event_count']=(summary(con,replace(filters,mode='events'))['received']
                                  if metadata(con)['events']['available'] else None)
            if panel=='Activity':view['trend']=trend(con,filters)
            elif panel=='Mix & subdivisions':
                view.update(categories=rankings(con,filters,'category'),rankings=rankings(con,filters))
            else:
                view.update(durations=duration_distribution(con,filters),monthly=monthly_statistics(con,filters),
                            areas=rankings(con,filters,'area'))
        elif page=='Subdivision performance':
            view.update(diagnostics=subdivision_diagnostics(con,filters),monthly=monthly_statistics(con,filters))
        elif page=='Feeder-event analysis' and filters.category in (None,'NO SUPPLY'):
            view['events']=event_diagnostics(con,filters)
        elif page=='Regulatory compliance':
            view['areas']=rankings(con,filters,'area')
            view['targets']=con.execute('SELECT * FROM dim_targets ORDER BY category,area').df()
            if metadata(con)['compliance_ready']:
                view.update(compliance=compliance_trend(con,filters),breaches=breaches(con,filters),
                            diagnostics=subdivision_diagnostics(con,filters))
        return view


@st.cache_data(ttl=300,max_entries=32,show_spinner=False)
def load_quality(path,modified,month):
    with duckdb.connect(path,read_only=True) as con:return quality_metrics(con,month)


@st.cache_data(ttl=300,max_entries=64,show_spinner=False)
def load_reports(path,modified,month,subdivision,week_start):
    with duckdb.connect(path,read_only=True) as con:
        statement=monthly_statement(con,month,subdivision)
        weekly=weekly_position(con,week_start,week_start+timedelta(days=6))
        if subdivision is not None:weekly=weekly[weekly['subdivision']==subdivision]
        return statement,weekly


def reset_filters():
    for key in list(st.session_state):
        if key.startswith(('filter_','dates_')):del st.session_state[key]


def number(value,decimals=0):
    return '—' if value is None or pd.isna(value) else f'{value:,.{decimals}f}'


def chart(figure,height=330):
    figure.update_layout(template='plotly_dark',height=height,
        font=dict(family='Arial, sans-serif',size=14,color='#F1F5F9'),
        margin=dict(l=12,r=18,t=24,b=24),paper_bgcolor='#172338',plot_bgcolor='#172338',
        legend_title_text='',legend=dict(orientation='h',yanchor='bottom',y=1.01,x=0),colorway=COLORS)
    figure.update_xaxes(showgrid=False,color='#94A3B8')
    figure.update_yaxes(gridcolor='#29384D',color='#94A3B8')
    semantic={'URBAN':'#38BDF8','RURAL':'#2DD4BF','UNKNOWN':'#94A3B8',
              'ELIGIBLE':'#22C55E','INVALID':'#EF4444','INGESTION_REJECTED':'#F59E0B',
              'OUT_OF_SCOPE':'#A78BFA','TEST':'#94A3B8'}
    for trace in figure.data:
        color=semantic.get((trace.name or '').split(',')[0].strip())
        if color:
            if trace.type=='scatter':trace.line.color=color
            if trace.type in ('scatter','bar','histogram'):trace.marker.color=color
    st.plotly_chart(figure,width='stretch',config={'displaylogo':False})


def download(frame,label,filename):
    st.download_button(label,frame.to_csv(index=False).encode('utf-8'),filename,'text/csv')


def table(frame,**kwargs):
    """Human-readable labels without changing underlying/exported field names."""
    labels={'subdivision':'Subdivision','category':'Category','area':'Classification',
            'median_closure_hours':'Median closure (hours)','p90_closure_hours':'P90 closure (hours)',
            'open_backlog':'Open backlog','percent_within_standard':'Within standard (%)',
            'late_closed_percent':'Late / eligible closed (%)','reason_code':'Reason code',
            'eligible_closed':'Eligible closed','rows':'Source rows','hours':'Allowed hours'}
    config={c:st.column_config.Column(labels.get(c,c.replace('_',' ').title())) for c in frame.columns}
    for c in frame.columns:
        if c.endswith('_hours') or c.endswith('_percent') or c=='percent_within_standard':
            config[c]=st.column_config.NumberColumn(labels.get(c,c.replace('_',' ').title()),format='%.2f')
    st.dataframe(frame,column_config=config,**kwargs)


def count(frame,column,value):
    return int(frame.loc[frame[column]==value,'rows'].sum()) if frame is not None else None


try:
    modified=database.stat().st_mtime_ns
    meta,categories,subdivisions,bounds=options(str(database),modified)
except Exception:
    st.info('The warehouse is not ready for analysis. Ask the project operator to complete the analytical build.')
    st.stop()

page=st.sidebar.radio('Workspace',list(PAGES),format_func=lambda p:PAGES[p][0]+'  '+PAGES[p][1])
months=[r[0] for r in meta['source_versions']]
if not months:
    st.info('No monthly source partitions have been loaded.')
    st.stop()
st.sidebar.divider()
st.sidebar.caption('REPORTING FILTERS')
st.sidebar.button('Reset filters',on_click=reset_filters,width='stretch')
month=st.sidebar.selectbox('Month',['All months']+months,key='filter_month')
default_range=((month_bounds(months[0])[0],month_bounds(months[-1])[1]-timedelta(days=1))
               if month=='All months' else (month_bounds(month)[0],month_bounds(month)[1]-timedelta(days=1)))
selected_dates=st.sidebar.date_input('Date range',value=default_range,min_value=bounds[0],max_value=bounds[1],key=f'dates_{month}')
category=st.sidebar.selectbox('Complaint category',['All categories']+categories,key='filter_category')
subdivision=st.sidebar.selectbox('Subdivision',['All subdivisions']+subdivisions,key='filter_subdivision')
area=st.sidebar.selectbox('Area classification',['All areas','URBAN','RURAL','UNKNOWN'],key='filter_area')
mode=st.sidebar.selectbox('Analysis unit',['dockets','events'],key='filter_mode')
if len(selected_dates)!=2:
    st.info('Select both the start and end of the reporting period.')
    st.stop()
if mode=='events' and not meta['events']['available']:
    st.info('Event analysis is unavailable until the feeder-window rule is selected explicitly. Reset filters to return to docket mode.')
    st.stop()
filters=Filters(selected_dates[0],selected_dates[1],None if category=='All categories' else category,
                None if subdivision=='All subdivisions' else subdivision,None if area=='All areas' else area,mode)
is_demo=bool(meta['policy'].get('demonstration',False))
mode_label='SYNTHETIC DEMONSTRATION' if is_demo else 'LOCAL CLIENT ANALYSIS · PRIVATE DATA'
st.markdown('<span class="cp-status cp-mode">'+escape(mode_label)+'</span><span class="cp-status">Warehouse built '+
            escape(meta.get('built_at','Unavailable'))+'</span>',unsafe_allow_html=True)
if is_demo:
    st.warning('SYNTHETIC DEMONSTRATION — no client records. All observations, classifications, standards and event assumptions are fictional software examples, not client findings or approvals.')
st.subheader(PAGES[page][1])
st.caption(f'{selected_dates[0]:%d %b %Y} – {selected_dates[1]:%d %b %Y} · {category} · {subdivision} · {area} · Unit: {mode}')
if not meta['compliance_ready']:
    st.warning('Regulatory performance is unavailable: client decisions and the complete shutdown list are pending. Durations measure clerk closure time, a provisional restoration proxy.')
if meta['policy']['provisional_aliases']:
    st.info('Proposed spelling mappings are enabled. Their transformations are audited; client approval remains pending.')
panel=(st.segmented_control('Overview analysis',['Activity','Mix & subdivisions','Duration & areas'],
                           default='Activity',required=True,key='overview_panel') if page=='Executive overview' else None)
started=time.perf_counter()
try:
    with st.spinner('Loading validated analytical results…'):
        view=load_view(str(database),modified,filters,page,panel)
except Exception:
    st.error('These analytical results could not be read safely. The warehouse may have changed; ask the operator to rebuild it.')
    st.stop()
query_seconds=time.perf_counter()-started
s=view['summary']
if not s['received'] and page in ('Executive overview','Subdivision performance'):
    st.info('No analytical records match this received-date selection. Historical backlog may still exist; unavailable durations are not zero.')

if page=='Executive overview':
    st.caption('Received means validated in-scope analytical units, not raw rows or regulatory eligibility. Closed counts use the received cohort; backlog includes earlier loaded cohorts.')
    change=view['change']
    delta=(f"{change['percent']:+.1f}% vs previous equal-length period" if change.get('percent') is not None else None)
    cols=st.columns(4)
    cols[0].metric('Received',number(s['received']),delta=delta,delta_color='off',
                   help='Growth is (current − previous) / previous × 100. Suppressed for unloaded prior intervals or a zero denominator.')
    cols[1].metric('Closed in received cohort',number(s['closed']))
    cols[2].metric('Backlog at period end',number(s['open_backlog']))
    cols[3].metric('Within standard',number(s['percent_within_standard'],1)+('%' if s['percent_within_standard'] is not None else ''))
    cols=st.columns(4)
    cols[0].metric('Median closure duration · hours',number(s['median_closure_hours'],2))
    cols[1].metric('P90 closure duration · hours',number(s['p90_closure_hours'],2))
    cols[2].metric('Pending beyond standard',number(s['pending_beyond_standard']))
    cols[3].metric('Feeder events opening in period',number(view['event_count']),help='No-supply event cohorts only; not all complaint categories.')
    if change.get('available'):
        st.caption(f"Volume comparison: {change['start']} to {change['end']}. {change.get('reason') or 'Counts use equivalent date intervals; no causal interpretation is implied.'}")
    if panel=='Activity':
        left,right=st.columns([2,1])
        with left:
            st.subheader('Daily activity and historical backlog')
            activity=make_subplots(rows=2,cols=1,shared_xaxes=True,vertical_spacing=.12,
                                   subplot_titles=['Opened and closed','Open backlog at day end'])
            for field,color in [('opened',COLORS[0]),('closed',COLORS[1])]:
                activity.add_trace(go.Scatter(x=view['trend']['date'],y=view['trend'][field],
                    name=field.title(),mode='lines',line=dict(color=color,width=1.6)),row=1,col=1)
            activity.add_trace(go.Scatter(x=view['trend']['date'],y=view['trend']['backlog'],
                name='Backlog',mode='lines',fill='tozeroy',line=dict(color=COLORS[0],width=1.6),
                fillcolor='rgba(56,189,248,.16)'),row=2,col=1)
            activity.update_yaxes(title_text='Activity count',row=1,col=1)
            activity.update_yaxes(title_text='Open at day end',row=2,col=1)
            activity.update_xaxes(title_text='Date',row=2,col=1)
            chart(activity,height=540)
        with right:
            st.subheader('Monthly complaint volume')
            monthly=view['trend'].assign(month=lambda d:d['date'].dt.strftime('%Y-%m')).groupby('month',as_index=False)['opened'].sum()
            chart(px.bar(monthly,x='month',y='opened',labels={'month':'Received month','opened':'Received'}),height=540)
        st.caption('Partial date selections produce partial-month counts. A single annual cycle does not establish a seasonal effect.')
    elif panel=='Mix & subdivisions':
        left,right=st.columns(2)
        with left:
            st.subheader('Complaint category distribution')
            chart(px.bar(view['categories'],x='received',y='category',orientation='h',color_discrete_sequence=[COLORS[1]],labels={'received':'Received','category':''}))
        with right:
            st.subheader('Most affected subdivisions · volume')
            top=view['rankings'].sort_values(['received','subdivision'],ascending=[False,True]).head(10)
            chart(px.bar(top,x='received',y='subdivision',orientation='h',labels={'received':'Received','subdivision':''}))
        download(view['categories'],'Download category statistics','category_statistics.csv')
    else:
        left,right=st.columns(2)
        with left:
            st.subheader('Closure duration distribution')
            chart(px.histogram(view['durations'],x='closure_hours',nbins=30,labels={'closure_hours':'Closure hours'},color_discrete_sequence=[COLORS[1]]))
        with right:
            st.subheader('Area comparison · closure proxy')
            chart(px.bar(view['areas'],x='area',y=['median_closure_hours','p90_closure_hours'],barmode='group',hover_data=['closed'],labels={'value':'Closure hours','area':'Classification','variable':'Statistic'}))
        if not view['monthly'].empty:
            st.subheader('Monthly duration trend with observed samples')
            duration=view['monthly'].melt(id_vars=['month','area','closed'],value_vars=['median_closure_hours','p90_closure_hours'],var_name='statistic',value_name='hours')
            chart(px.line(duration,x='month',y='hours',color='area',line_dash='statistic',hover_data=['closed'],labels={'hours':'Closure hours','month':'Received month'}))
        download(view['monthly'],'Download monthly statistics','monthly_statistics.csv')
    with st.expander('Coverage and interpretation'):
        c=view['coverage']
        st.write(f"Observed closures: {c['observed_closures']:,} of {c['received']:,}; unclassified area: {c['unknown_area']:,}; Unallocated subdivision: {c['unallocated']:,}.")
        if c['no_supply_missing_feeder'] is not None:st.write(f"Missing feeder: {c['no_supply_missing_feeder']:,} of {c['no_supply']:,} no-supply records.")
        st.caption('Open records are not zero-duration observations. Quantiles are calculated from individual records, never averaged across areas. Composition, missing data and right censoring limit comparisons.')
elif page=='Subdivision performance':
    data=view['diagnostics']
    st.caption('All canonical subdivisions and Unallocated are retained. Quantiles use observed closures; backlog includes earlier cohorts. Late-closed % uses eligible closed records, distinct from the official statement denominator.')
    table(data,hide_index=True,width='stretch')
    left,right=st.columns(2)
    with left:
        st.subheader('Longest median closure durations')
        chart(px.bar(data[data['closed']>0],x='median_closure_hours',y='subdivision',orientation='h',hover_data=['closed','p90_closure_hours'],labels={'median_closure_hours':'Median closure hours','subdivision':''}))
    with right:
        st.subheader('Complaint volume and open backlog')
        chart(px.bar(data[(data['received']>0)|(data['open_backlog']>0)],x='subdivision',y=['received','open_backlog'],barmode='group',labels={'value':'Analysis units','variable':'Measure'}))
    st.caption('Use the global subdivision selector to drill down. Target minimum/maximum describe eligible complaint mix; the category-specific targets remain on the compliance page.')
    if not view['monthly'].empty:
        chart(px.line(view['monthly'],x='month',y='median_closure_hours',color='area',hover_data=['closed'],labels={'median_closure_hours':'Median closure hours','month':'Received month'}))
    download(data,'Download aggregate ranking','subdivision_performance.csv')
elif page=='Feeder-event analysis':
    if category not in ('All categories','NO SUPPLY'):
        st.info('Feeder events concern NO SUPPLY only. Select All categories or NO SUPPLY to inspect this workspace.')
    else:
        data=view['events'];c=data['coverage']
        cols=st.columns(3)
        cols[0].metric('No-supply dockets',number(c['received']))
        cols[1].metric('Missing feeder code',number(c['no_supply_missing_feeder']))
        cols[2].metric('Grouped events opening in period',number(data['summary']['received']) if data['available'] else '—')
        st.caption('Dockets and events are separate cohorts defined by their own opening timestamps; boundary-spanning groups can differ. Missing feeders remain unassigned.')
        if not data['available']:
            st.info('The 30-minute event-window interpretation is unresolved. No event count or event restoration is presented.')
        else:
            window=('within 30 minutes of the first docket' if meta['events']['window']=='anchored'
                    else 'within 30 minutes of the previous docket')
            fraction=meta['events']['restored_fraction']
            st.caption('Grouping: '+window+'. Restoration threshold: '+
                       (f'{fraction:.0%} of member dockets closed.' if fraction is not None else 'not confirmed.'))
            cols=st.columns(2)
            cols[0].metric('Median event closure · hours',number(data['summary']['median_closure_hours'],2))
            cols[1].metric('P90 event closure · hours',number(data['summary']['p90_closure_hours'],2))
            st.caption('An explicit exploratory rule is not a client approval. Cross-subdivision events are Multiple; closure duration is unavailable unless the restoration fraction is supplied.')
            st.subheader('Monthly feeder-event volume')
            chart(px.bar(data['monthly'],x='month',y='received',color='area',labels={'received':'Events','month':'Event opening month'}))
            st.subheader('High-impact groups · largest docket count')
            table(data['impact'],hide_index=True,width='stretch')
            download(data['impact'],'Download safe event summaries','event_summaries.csv')
        st.subheader('Feeder complaint concentration')
        chart(px.bar(data['feeders'].head(20),x='dockets',y='feeder',orientation='h',color_discrete_sequence=[COLORS[1]]))
        download(data['feeders'],'Download feeder coverage','feeder_coverage.csv')
elif page=='Regulatory compliance':
    c=st.columns(2)
    c[0].metric('Within standard',number(s['percent_within_standard'],1)+('%' if s['percent_within_standard'] is not None else ''))
    c[1].metric('Pending beyond standard',number(s['pending_beyond_standard']))
    st.subheader('Category-specific allowed time · source targets')
    table(view['targets'],hide_index=True,width='stretch')
    st.caption('Targets differ by category and classification. Source target hours alone do not establish a docket’s eligibility or prove that clerk closure equals restoration.')
    st.subheader('Area counts, observed durations and eligibility')
    table(view['areas'],hide_index=True,width='stretch')
    if not meta['compliance_ready']:
        st.info('Urban/rural compliance, monthly gaps and breach rankings are withheld until restoration meaning, classifications and complete shutdown exclusions are confirmed. UNKNOWN is retained; unavailable is not zero.')
    else:
        st.caption('Monthly received cohorts at the selected end cutoff. Denominator rule: '+str(meta['policy'].get('percentage_denominator') or 'UNRESOLVED')+'. Official monthly statements retain their own month-end cutoff.')
        chart(px.line(view['compliance'],x='month',y='percent_within_standard',color='area',labels={'month':'Received month','percent_within_standard':'Within standard (%)'}))
        gap=view['compliance'].pivot(index='month',columns='area',values='percent_within_standard')
        if 'URBAN' in gap and 'RURAL' in gap:
            gap['urban_minus_rural_pp']=gap['URBAN']-gap['RURAL']
            chart(px.line(gap.reset_index(),x='month',y='urban_minus_rural_pp',labels={'urban_minus_rural_pp':'Urban minus rural (percentage points)'}))
        st.subheader('Subdivision breach indicators')
        table(view['diagnostics'][['subdivision','eligible_closed','late_closed','late_closed_percent','percent_within_standard']],hide_index=True,width='stretch')
        download(view['breaches'],'Download breach references','breach_references.csv')
elif page=='Data quality':
    q=load_quality(str(database),modified,None if month=='All months' else month)
    st.caption('Quality uses the source-month control, independently of date/category/subdivision/area filters. Ingestion retention differs from analytical eligibility. Reason and scope indicators overlap; do not sum them as unique exclusions.')
    runs=q['runs'];cols=st.columns(4)
    cols[0].metric('Source records',number(runs['rows_read'].sum()))
    cols[1].metric('Ingestion retained',number(runs['rows_loaded'].sum()))
    cols[2].metric('Ingestion set aside',number(runs['rows_set_aside'].sum()))
    cols[3].metric('Analytical eligible',number(count(q['quality'],'disposition','ELIGIBLE')))
    cols=st.columns(4)
    cols[0].metric('Duplicate source rows',number(count(q['ingestion'],'reason','DUPLICATE_DOCKET')))
    cols[1].metric('Conflicting source rows',number(count(q['ingestion'],'reason','CONFLICTING_DUPLICATE')))
    cols[2].metric('Out-of-scope rows',number(count(q['scope'],'scope_classification','OUT_OF_SCOPE')))
    cols[3].metric('TEST rows',number(count(q['scope'],'scope_classification','TEST')))
    if (runs['rows_read']==runs['rows_loaded']+runs['rows_set_aside']).all():st.success('Every selected source month reconciles: read = loaded + set aside.')
    else:st.error('Source reconciliation failed. Do not rely on these results for reporting.')
    chart(px.bar(q['quality'],x='month',y='rows',color='disposition',color_discrete_sequence=COLORS,labels={'month':'Source month','rows':'Source rows'}))
    left,right=st.columns(2)
    with left:
        st.subheader('Missing values · allowlisted source fields')
        heat=q['completeness'].pivot(index='field',columns='month',values='missing_percent')
        if heat.empty:st.info('No structurally readable source cells are available for this month.')
        else:chart(px.imshow(heat,color_continuous_scale=['#172338','#38BDF8','#F59E0B'],zmin=0,zmax=100,labels={'color':'Missing (%)','x':'Source month','y':''},aspect='auto'))
        st.caption('Empty/whitespace cells; malformed placeholders excluded from cell denominators. Consumer names/contact values are never retained here.')
    with right:
        st.subheader('Reason-code ranking')
        reasons=q['reasons'].groupby('reason_code',as_index=False)['rows'].sum().sort_values('rows',ascending=False).head(15)
        chart(px.bar(reasons,x='rows',y='reason_code',orientation='h',color_discrete_sequence=['#F59E0B'],labels={'rows':'Reason occurrences','reason_code':''}))
    st.subheader('Source reconciliation')
    table(runs,hide_index=True,width='stretch')
    if q['classes'] is not None:
        st.subheader('Primary analytical classifications')
        table(q['classes'],hide_index=True,width='stretch')
    with st.expander('Warnings and mapping governance'):
        if q['warnings'] is not None:table(q['warnings'],hide_index=True,width='stretch')
        if q['mapping'] is not None and not q['mapping'].empty:table(q['mapping'],hide_index=True,width='stretch')
        else:st.info('No versioned mapping registry is configured. Proposed aliases do not become approved automatically.')
        table(q['transformations'],hide_index=True,width='stretch')
    download(q['reasons'],'Download aggregate reason counts','quality_reasons.csv')
    download(q['completeness'],'Download completeness counts','quality_completeness.csv')
elif page=='Official reports':
    st.caption('These controls define independent full-month/weekly periods and subdivision cuts. Other sidebar filters do not change the official layouts. Reports remain drafts until client acceptance.')
    report_month=st.selectbox('Statement month',months)
    report_area=st.selectbox('Statement subdivision',['All subdivisions']+subdivisions)
    week_start=st.date_input('Week starting',value=selected_dates[0])
    statement,weekly=load_reports(str(database),modified,report_month,None if report_area=='All subdivisions' else report_area,week_start)
    st.subheader('Monthly Standards of Performance statement')
    table(statement,hide_index=True,width='stretch')
    st.caption('Received-month cohort; pending at month end. Blank regulatory cells are unavailable. Percentage denominator and cutoff definitions require client approval.')
    download(statement,'Download draft monthly statement',f'statement_{report_month}.csv')
    st.download_button('Download printable monthly layout',printable_report(statement,'monthly',report_month,synthetic=is_demo),f'statement_{report_month}.html','text/html')
    st.subheader('Weekly Docket Position')
    table(weekly,hide_index=True,width='stretch')
    download(weekly,'Download weekly docket position','weekly_position.csv')
    st.download_button('Download printable weekly layout',printable_report(weekly,'weekly',f'{week_start} to {week_start+timedelta(days=6)}',synthetic=is_demo),'weekly_position.html','text/html')

st.caption(f'Aggregate query response: {query_seconds:.3f} s (base page bundle) · Server script: {time.perf_counter()-STARTED:.3f} s · Build {meta["build_id"][:8]} · Source local time. Browser/network timings are measured separately.')
