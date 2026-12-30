"""Connected report screens must preserve authoritative scopes and evidence."""
import csv
import io
from datetime import timedelta
from html import unescape
from urllib.parse import urlencode,parse_qs,urlsplit

from openpyxl import load_workbook
from app.models import db
from app.models.event import Event,Registration,Attendance
from app.services.activity_workflow import local_now
from tests.test_workspace_overhaul import app,client,actors,sign_in
from tests.test_ui_reimagining import screen
from tests.test_annual_goals import target


def test_views_preserve_scope_and_export_dataset(client,app,actors):
    sign_in(client,actors)
    event=Event.query.first();event.title='Authored 100%_Activity';event.date=local_now()-timedelta(days=1);event.end_date=event.date+timedelta(hours=1);db.session.commit()
    query='?period=all&campus=1&campus=2&activity_name=100%25_'
    for view in ['summary','activities','participation','invalid']:
        response,data=screen(client,app,'/workspace/reports/results'+query+'&view='+view)
        assert data['report_view']==('summary' if view=='invalid' else view)
        assert data['total']==1
        if view in ('summary','invalid'):
            assert b'Activity Delivery and Proposals</h2>' not in response.data
            assert b'Participation Measures"' not in response.data
        elif view=='activities':assert b'Activity Delivery and Proposals</h2>' in response.data
        else:assert b'Numeric Targets</h2>' in response.data
        assert 'campus=1&amp;campus=2' in response.text
    for view in ['summary','activities','participation']:
        rows=list(csv.DictReader(io.StringIO(client.get('/workspace/reports/export/csv'+query+'&view='+view).data.decode('utf-8-sig'))))
        assert len(rows)==1 and rows[0]['Activity']=='Authored 100%_Activity'
    sign_in(client,actors,'director')
    redirect=client.get('/analytics'+query+'&view=participation')
    assert parse_qs(urlsplit(redirect.location).query)['view']==['participation']


def test_combined_report_forces_event_and_keeps_scoped_roster(client,app,actors, server_activity_pages):
    sign_in(client,actors)
    event=Event.query.first();event.date=local_now()-timedelta(days=2);event.end_date=event.date+timedelta(hours=1)
    reg=Registration(event_id=event.id,user_id=actors['volunteer'],status='confirmed');db.session.add(reg);db.session.flush();db.session.add(Attendance(event_id=event.id,registration_id=reg.id,status='present'));db.session.commit()
    origin='/workspace/reports/results?period=all&view=participation&campus=1&campus=2&page=1'
    query='?'+urlencode({'return_to':origin,'event_id':'999','sex':'prefer_not_to_say'})
    response,data=screen(client,app,f'/workspace/reports/activities/{event.id}'+query)
    assert data['event_id']==event.id and data['row']['metrics']['present']==1
    assert data['roster'].total==1 and b'volunteer' in response.data
    assert 'href="'+origin+'"' in unescape(response.text)
    assert data['export_query']['event_id']==[str(event.id)]
    export=client.get('/workspace/reports/export/xlsx',query_string=[(key,value) for key,values in data['export_query'].items() for value in values])
    book=load_workbook(io.BytesIO(export.data))
    assert book['Named attendance'].max_row==2 and book['Activities'].max_row==2
    trend = book['Delivery trend']._charts[0]
    assert trend.title.overlay is False and trend.legend is None
    assert trend.x_axis.axPos == 'b' and trend.x_axis.delete is False
    assert trend.y_axis.scaling.min == 0 and trend.series[0].smooth is False
    assert client.get(f'/workspace/reports/activities/{event.id}?period=all&sex=female').status_code==404
    sign_in(client,actors,'other');assert client.get(f'/workspace/reports/activities/{event.id}').status_code==404
    sign_in(client,actors,'volunteer');assert client.get(f'/workspace/reports/activities/{event.id}').status_code==403


def test_indicator_shared_members_conflicts_and_permissions(client,app,actors):
    first=target(campus=1,shared='shared',actual=4);second=target(campus=1,shared='shared',actual=4)
    sign_in(client,actors)
    for item in [first,second]:
        response,data=screen(client,app,f'/annual-goals/targets/{item.id}?campus=2')
        assert data['row']['met'] and data['row']['plan_types']==['AOP'] and len(data['members'])==2
        assert b'Manage AOP Evidence' not in response.data
    second.results[0].actual_value=3;db.session.commit()
    response,data=screen(client,app,f'/annual-goals/targets/{second.id}')
    assert data['row']['pending'] and b'Shared target evidence conflicts' in response.data
    assert client.get(f'/annual-goals/targets/{first.id}?sample=1').status_code==400
    sign_in(client,actors,'other');assert client.get(f'/annual-goals/targets/{first.id}').status_code==403
    sign_in(client,actors,'director')
    history = client.get(f'/annual-goals/targets/{first.id}')
    assert b'This historical record is read-only' in history.data and b'Manage AOP Evidence' not in history.data
    from app.models.user import User
    university=target()
    db.session.get(User,actors['coordinator']).campus_id=None;db.session.commit()
    sign_in(client,actors)
    assert client.get(f'/annual-goals/targets/{university.id}').status_code==403
    assert client.get(f'/annual-goals/targets/{university.id}/activities').status_code==403


def test_annual_rollup_export_and_exact_links(client,app,actors):
    from app.models.annual_plan import AnnualTarget
    from app.models.event import Campus
    from app.report_demo import seed_aop_commitments
    year = local_now().year - 1
    events = [Event(title=f'Outreach {i}', description='Test', campus_id=1,
                    date=local_now().replace(year=year, month=6, day=1),
                    end_date=local_now().replace(year=year, month=6, day=2),
                    lifecycle_status='approved') for i in range(2)]
    db.session.add_all(events)
    db.session.flush()
    seed_aop_commitments(year, Campus.query.order_by(Campus.id).all(), events)
    db.session.commit()
    campus = AnnualTarget.query.filter_by(campus_id=1, workflow_kind='campus_commitment').one()
    university = AnnualTarget.query.filter_by(workflow_kind='director_goal').one()
    sign_in(client,actors,'director')
    response,data=screen(client,app,f'/workspace/reports/aop?year={year}')
    assert (data['campus_rollup']['total'],data['campus_rollup']['met'],data['campus_rollup']['pending'])==(2,1,0)
    assert data['goals']['total']==1 and data['goals']['met']==0
    assert f'/annual-goals/targets/{university.id}?' in response.text
    response,_=screen(client,app,f'/workspace/reports/aop?year={year}&campus_id=1')
    assert f'/annual-goals/targets/{campus.id}?' in response.text
    book=load_workbook(io.BytesIO(client.get(f'/workspace/reports/export/xlsx?report=aop&year={year}').data))
    assert sum(row[1] for row in list(book['Campus obligations'].values)[1:])==1
    assert sum(row[2] for row in list(book['Campus obligations'].values)[1:])==2
    assert len(book['Comparison 1']._charts)==1
    comparison = book['Comparison 1']._charts[0]
    assert comparison.legend.position == 'b' and comparison.legend.overlay is False
    assert comparison.x_axis.axPos == 'l' and comparison.y_axis.axPos == 'b'
    assert b'Campus,Obligations achieved' in client.get(f'/workspace/reports/export/csv?report=aop&year={year}').data


def test_indicator_return_context_evidence_and_sample(client,app,actors):
    item=target(campus=1)
    sign_in(client,actors,'director')
    origin='/annual-goals?campus=1&plan=AOP&status=pending&page=1'
    detail=f'/annual-goals/targets/{item.id}?'+urlencode({'return_to':origin})
    response=client.get(detail);assert 'href="'+origin+'"' in unescape(response.text)
    evidence=f'/annual-goals/targets/{item.id}/evidence?'+urlencode({'return_to':detail})
    from app.models.annual_plan import AnnualResult
    before = AnnualResult.query.count()
    response=client.post(evidence,data=dict(actual_value='4',source_document='Approved source',coverage_start=f'{local_now().year}-01-01',coverage_end=local_now().date().isoformat(),coverage_note='Approved year-to-date snapshot.',approved='1'))
    assert response.status_code == 409
    assert AnnualResult.query.count() == before
    sample=client.get('/annual-goals?sample=1', follow_redirects=True)
    assert b'Sample' in sample.data and b'/annual-goals/targets/' not in sample.data
    assert b'Actual Participation by Recorded Sex' not in client.get('/annual-goals').data
