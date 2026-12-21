"""Reproducible, aggregate-only management PDF; unresolved rules stay visible."""
import json
from pathlib import Path
from xml.sax.saxutils import escape

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                               TableStyle, Image, PageBreak, KeepTogether)

from civicpulse.measures import Filters, metadata, summary, trend, assert_current

QUERIES = {
    'coverage': 'SELECT disposition, count(*) AS rows FROM quality_audit GROUP BY 1 ORDER BY 1',
    'areas': '''SELECT area, count(*) AS received, count(*) FILTER (WHERE closed_at < ?) AS closed,
        count(*) FILTER (WHERE performance_eligible) AS regulatory_eligible
        FROM fact_complaints WHERE opened_at >= ? AND opened_at < ? GROUP BY area ORDER BY area''',
    'monthly_categories': '''SELECT strftime(opened_at, '%Y-%m') AS month, category, count(*) AS received
        FROM fact_complaints WHERE opened_at >= ? AND opened_at < ? GROUP BY 1,2 ORDER BY 1,2''',
    'categories': '''SELECT category, count(*) AS received,
        count(*) FILTER (WHERE closed_at < ?) AS closed,
        median(closure_hours) FILTER (WHERE closed_at < ?) AS median_hours,
        quantile_cont(closure_hours,.9) FILTER (WHERE closed_at < ?) AS p90_hours
        FROM fact_complaints WHERE opened_at >= ? AND opened_at < ? GROUP BY 1 ORDER BY 1''',
    'subdivisions': '''SELECT subdivision, count(*) AS received,
        count(*) FILTER (WHERE closed_at < ?) AS closed,
        median(closure_hours) FILTER (WHERE closed_at < ?) AS median_hours,
        quantile_cont(closure_hours,.9) FILTER (WHERE closed_at < ?) AS p90_hours
        FROM fact_complaints WHERE opened_at >= ? AND opened_at < ? GROUP BY 1
        ORDER BY median_hours DESC NULLS LAST, subdivision''',
}


def create_report(con, output: Path, filters: Filters) -> Path:
    """Write PDF, Markdown, query evidence, chart data and four static charts."""
    assert_current(con)
    if any((filters.category, filters.subdivision, filters.area)) or filters.mode != 'dockets':
        raise ValueError('Management report requires the full docket cohort; filters belong in interactive review')
    folder = output / 'reports'
    folder.mkdir(parents=True, exist_ok=True)
    values, meta = summary(con, filters), metadata(con)
    params = {'coverage': [], 'areas': [filters.cutoff, filters.start, filters.cutoff],
              'monthly_categories': [filters.start, filters.cutoff],
              'categories': [filters.cutoff]*3 + [filters.start, filters.cutoff],
              'subdivisions': [filters.cutoff]*3 + [filters.start, filters.cutoff]}
    frames = {name: con.execute(sql, params[name]).df() for name, sql in QUERIES.items()}
    daily = trend(con, filters)
    raw_count = con.execute('SELECT count(*) FROM source_rows').fetchone()[0]
    ingested = con.execute('SELECT count(*) FROM complaints').fetchone()[0]
    closed_n = values['closed']
    def numeric(value, decimals=2):
        return 'Unavailable' if value is None or pd.isna(value) else f'{value:,.{decimals}f}'
    known = int(frames['areas'].query("area in ['URBAN','RURAL']")['received'].sum())
    overview = (f"The validated cohort contains {values['received']:,} dockets; {closed_n:,} closed before "
                f"the exclusive cutoff {filters.cutoff:%Y-%m-%d}. Median clerk closure duration is "
                f"{numeric(values['median_closure_hours'])} hours and P90 is {numeric(values['p90_closure_hours'])} hours. "
                f"Backlog at the end of the period is {values['open_backlog']:,}.")
    unresolved = not meta['compliance_ready'] or known == 0
    answer = ('The evidence cannot establish whether rural consumers exceed their applicable restoration '
              'standard, which rural subdivisions are most affected, or whether the urban-rural compliance '
              'gap is widening. Confirmed classifications, restoration-time interpretation and complete '
              'shutdown exclusions are absent or insufficient. Unavailable rates are not zero breaches.'
              if unresolved else
              'Classification and regulatory gates are configured. Any rural/urban interpretation must '
              'use the approved policy and eligible denominators retained in this build; this report '
              'does not constitute client acceptance or an independently verified regulatory statement.')
    sections = [
        ('1. Executive summary', overview + ' ' + answer),
        ('2. Business problem and objectives',
         'Management needs to understand waiting time against different urban/rural standards, identify '
         'affected subdivisions and assess whether the performance gap is widening. Operational closure '
         'descriptions are presented separately from regulatory conclusions.'),
        ('3. Dataset coverage and quality',
         f'{raw_count:,} raw source rows are accounted for, producing {ingested:,} unique ingestion dockets. '
         f'The selected strict/provisional analytical cohort contains {values["received"]:,} eligible operational '
         f'dockets. Known urban/rural classifications cover {known:,} of those records. '
         f'Proposed spelling mappings enabled: {meta["policy"]["provisional_aliases"]}. '
         'Validation exclusions, duplicate dispositions and out-of-scope records must not be confused.'),
        ('4. Analytical methodology',
         f'Received cohort: {filters.start} through {filters.end}, inclusive. Duration estimates use the '
         f'{closed_n:,} cohort records closed before next-day midnight. Median and continuous P90 are computed '
         'from individual durations, never by averaging subgroup quantiles. Durations run continuously in '
         'source local time. Backlog includes earlier loaded cohorts still open at the historical cutoff. '
         'Category composition and subgroup sample sizes are shown. No causal inference, independence-based '
         'p-values or unsupported confidence intervals are reported: multiple dockets may share one feeder event.'),
        ('5. Key findings',
         overview + ' The charts describe valid operational records, not regulatory breach rankings. '
         'Differences between categories and subdivision composition can affect unadjusted comparisons. '
         'Complaint volume is not the same as independent fault volume. Missing feeder and unresolved '
         'event-restoration rules prevent a defensible final docket/event performance comparison.'),
        ('6. Direct answer to the client', answer),
        ('7. Three evidence-based recommendations',
         '1) Obtain the confirmed urban/rural and agricultural rules, restoration interpretation, '
         'event definitions, denominator and complete shutdown list before regulatory submission.\n'
         '2) Resolve the measured spelling/date/conflict exclusions with the source owner using approved '
         'versioned rules; retain original raw bytes and all reason codes.\n'
         '3) Reproduce the three review figures and hand-check a client-selected storm day and monthly '
         'statement, then complete the dashboard walkthrough before signing acceptance.'),
        ('8. Limitations',
         'Clerk closure is a proxy, not confirmed restoration. Strict canonical-value selection can change '
         'the cohort substantially compared with opt-in proposed mappings; results are conditional on the '
         'recorded policy. Urban/rural coverage and event rules are incomplete. The August anomalies have '
         'not been silently repaired. Raw receipts are not necessarily independent observations. '
         'The source period and later closures are handled by explicit cutoffs. No client approvals '
         'or real hand-count acceptance evidence were supplied.'),
        ('9. Conclusion',
         'The pipeline supports reproducible operational review and exposes the missing evidence. '
         'It is not defensible to declare rural compliance, a widening/narrowing regulatory gap, '
         'or final release acceptance while mandatory decisions remain unresolved.'),
    ]
    plt.rcParams.update({'font.family':'DejaVu Sans', 'font.size':9, 'axes.spines.top':False,
                         'axes.spines.right':False, 'axes.titleweight':'bold', 'figure.facecolor':'white'})
    charts = []
    def save(fig, filename, caption):
        path = folder / filename
        fig.tight_layout()
        fig.savefig(path, dpi=160, bbox_inches='tight')
        plt.close(fig)
        charts.append({'file':filename,'caption':caption})
    fig, ax = plt.subplots(figsize=(9,4))
    monthly = frames['monthly_categories'].pivot(index='month', columns='category', values='received').fillna(0)
    if len(monthly):
        monthly.plot.bar(stacked=True, ax=ax, colormap='tab20c', width=.8)
        ax.legend(title='Canonical category', fontsize=7, ncol=3, loc='upper left')
    else:
        ax.text(.5,.5,'No validated records',ha='center',transform=ax.transAxes)
    ax.set(title='Monthly valid complaint volume and category composition', xlabel='', ylabel='Dockets')
    ax.tick_params(axis='x',rotation=45)
    save(fig,'management_01_volume.png',f'Chart 1. Selected cohort n={values["received"]:,}; categories are not regulatory eligibility.')
    for index, name, label in [(2,'categories','category'),(3,'subdivisions','subdivision')]:
        frame = frames[name]
        fig, ax = plt.subplots(figsize=(9,4.4 if index==2 else 5.4))
        positions = list(range(len(frame)))
        ax.barh([v-.18 for v in positions],frame['median_hours'].astype(float),height=.35,label='Median',color='#1857a4')
        ax.barh([v+.18 for v in positions],frame['p90_hours'].astype(float),height=.35,label='P90',color='#d99424')
        ax.set_yticks(positions,[f'{r[label]} (closed n={r["closed"]:,})' for r in frame.to_dict('records')])
        ax.invert_yaxis()
        ax.set(xlabel='Clerk closure duration (hours)',title=f'Closure duration by {label}')
        ax.legend()
        save(fig,f'management_0{index}_{name}.png',f'Chart {index}. Closed-record sample sizes shown; groups with n=0 have no duration estimate, not a zero-hour result.')
    fig, ax = plt.subplots(figsize=(9,3.8))
    ax.plot(daily['date'],daily['backlog'],color='#1857a4',linewidth=1.5)
    ax.set(title='Historical end-of-day open backlog',xlabel='',ylabel='Open dockets')
    save(fig,'management_04_backlog.png','Chart 4. Historical timestamp cutoffs; current status alone is not used.')
    evidence = {'build_id':meta['build_id'],'policy':meta['policy'],
                'filters':{'start':str(filters.start),'end':str(filters.end),'cutoff_exclusive':filters.cutoff.isoformat()},
                'summary':values,'raw_rows':raw_count,'ingestion_dockets':ingested,
                'duration_sample_size':closed_n,'known_area_records':known,'chart_count':len(charts),
                'queries':{k:{'sql':sql,'parameters':[str(x) for x in params[k]],
                              'rows':json.loads(frames[k].to_json(orient='records'))} for k,sql in QUERIES.items()},
                'daily_method':'civicpulse.measures.trend; all earlier cohorts included in carry',
                'charts':charts,'client_approved':False}
    (folder/'management_findings_evidence.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8')
    for name, frame in frames.items():
        frame.to_csv(folder/f'management_{name}.csv',index=False)
    daily.to_csv(folder/'management_daily.csv',index=False)
    markdown = ['# CivicPulse management findings','', '**PRIVATE — PROVISIONAL; client acceptance pending**','']
    for title, text in sections:
        markdown.extend(['## '+title,'',text,''])
    markdown.extend(['## Reproduction and evidence','',
                     '`python -m civicpulse findings` regenerates this report from the current warehouse. '
                     'management_findings_evidence.json records SQL, bound parameters, sample sizes, policy and build ID. '
                     'The source is civicpulse/management_report.py. No personal data is included.',''])
    for chart in charts:
        markdown.extend([f'![{chart["caption"]}]({chart["file"]})',''])
    (folder/'management_findings.md').write_text('\n'.join(markdown),encoding='utf-8')
    font_dir = Path(matplotlib.get_data_path())/'fonts'/'ttf'
    for name, filename in [('Civic','DejaVuSans.ttf'),('Civic-Bold','DejaVuSans-Bold.ttf')]:
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name,str(font_dir/filename)))
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='CivicBody',fontName='Civic',fontSize=9.5,leading=15,spaceAfter=10))
    styles.add(ParagraphStyle(name='CivicTitle',fontName='Civic-Bold',fontSize=25,leading=32,textColor=colors.HexColor('#132d50'),spaceAfter=20))
    styles.add(ParagraphStyle(name='CivicHeading',fontName='Civic-Bold',fontSize=13,leading=18,textColor=colors.HexColor('#1857a4'),spaceBefore=12,spaceAfter=9))
    styles.add(ParagraphStyle(name='CivicSmall',fontName='Civic',fontSize=8,leading=11,spaceAfter=10))
    story = [Spacer(1,.7*inch),Paragraph('CIVICPULSE',styles['CivicTitle']),
             Paragraph('Management findings<br/>Service Analytics — Release 1.0',styles['CivicHeading']),
             Paragraph('Vidarbha Urja Vitaran Limited · LogicVeda Technologies',styles['CivicBody']),
             Spacer(1,.35*inch),Paragraph('PRIVATE — PROVISIONAL',styles['CivicHeading']),
             Paragraph(escape(answer),styles['CivicBody']),
             Paragraph(f'Period: {filters.start} to {filters.end}<br/>Build: {meta["build_id"]}',styles['CivicSmall']),PageBreak()]
    for index,(title,text) in enumerate(sections):
        story.append(Paragraph(escape(title),styles['CivicHeading']))
        story.append(Paragraph(escape(text).replace('\n','<br/><br/>'),styles['CivicBody']))
        if index==2:
            data=[['Disposition','Rows']]+[[r.disposition,f'{r.rows:,}'] for r in frames['coverage'].itertuples()]
            table=Table(data,colWidths=[4.6*inch,1.2*inch],repeatRows=1)
            table.setStyle(TableStyle([('FONTNAME',(0,0),(-1,-1),'Civic'),('FONTSIZE',(0,0),(-1,-1),9),
                ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eaf0f8')),('BOTTOMPADDING',(0,0),(-1,-1),8),
                ('TOPPADDING',(0,0),(-1,-1),8),('LINEBELOW',(0,0),(-1,0),.7,colors.HexColor('#1857a4'))]))
            story.extend([table,Spacer(1,12)])
        if index==4:
            for chart in charts:
                story.extend([PageBreak(),Paragraph(escape(chart['caption']),styles['CivicHeading']),
                              Image(str(folder/chart['file']),width=6.25*inch,height=(3.4 if 'subdivisions' not in chart['file'] else 4.2)*inch,kind='proportional')])
            story.append(PageBreak())
    story.extend([Paragraph('Reproducibility and evidence',styles['CivicHeading']),
                  Paragraph('Source: civicpulse/management_report.py. Run python -m civicpulse findings. '
                            'Bound SQL and results: management_findings_evidence.json. All four charts have '
                            'CSV sources alongside this PDF. Release/client approvals remain pending.',styles['CivicBody'])])
    def footer(canvas, document):
        canvas.setFont('Civic',8)
        canvas.setFillColor(colors.HexColor('#53657d'))
        canvas.drawString(42,25,'PRIVATE · PROVISIONAL · CivicPulse Release 1.0')
        canvas.drawRightString(550,25,str(document.page))
    path=folder/'management_findings.pdf'
    SimpleDocTemplate(str(path),leftMargin=42,rightMargin=42,topMargin=36,bottomMargin=42,
                      title='CivicPulse management findings — provisional',author='CivicPulse project').build(
                          story,onFirstPage=footer,onLaterPages=footer)
    return path
