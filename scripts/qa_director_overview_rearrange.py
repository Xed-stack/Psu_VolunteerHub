"""Director Overview layout and chart checks against disposable synthetic data."""
import json
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path
from threading import Thread

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.qa_paths import QA_ROOT
from app import create_app
from app.models import db
from app.models.user import User
from app.models.event import Event, Campus, Registration, Attendance
from app.report_demo import seed_aop_commitments
from app.services.activity_workflow import local_now
from playwright.sync_api import sync_playwright, expect
from werkzeug.serving import make_server


def main():
    out=QA_ROOT / 'director-rearrange'
    out.mkdir(parents=True,exist_ok=True)
    app=create_app('testing')
    app.config.update(WTF_CSRF_ENABLED=True, PRIVATE_UPLOAD_FOLDER=str(out/'private'))
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    cookies,checks,errors={ },[],[]
    with app.app_context():
        for role in ('director','coordinator'):
            user=User.query.filter_by(role=role).first()
            user.first_use_guide_dismissed_at=datetime.utcnow()
            db.session.flush()
            cookies[role]=app.session_interface.get_signing_serializer(app).dumps(dict(
                _user_id=str(user.id),_fresh=True,auth_version=user.auth_version))
        now=local_now()
        events=Event.query.order_by(Event.id).all()
        for index,event in enumerate(events):
            event.date=now-timedelta(days=10+index)
            event.end_date=event.date+timedelta(hours=2)
            event.lifecycle_status='approved'
        people=User.query.filter_by(role='volunteer').limit(2).all()
        for user,sex in zip(people,('female','male')):
            user.sex=sex
            registration=Registration(user_id=user.id,event_id=events[0].id,status='confirmed')
            db.session.add(registration);db.session.flush()
            db.session.add(Attendance(user_id=user.id,event_id=events[0].id,
                                      registration_id=registration.id,status='present'))
        ongoing=Event(title='Synthetic Ongoing Campus Activity',description='Synthetic',campus_id=1,
                      date=now-timedelta(hours=1),end_date=now+timedelta(hours=2),slots=20,lifecycle_status='approved')
        db.session.add(ongoing);db.session.flush()
        db.session.add(Registration(user_id=people[0].id,event_id=ongoing.id,status='confirmed'))
        seed_aop_commitments(now.year,Campus.query.order_by(Campus.id).all(),events)
        over_events=[]
        for index in range(13):
            event=Event(title=f'Synthetic Overachievement {index}',description='Synthetic',campus_id=1,
                        date=datetime(now.year-1,6,1,8),end_date=datetime(now.year-1,6,1,9),lifecycle_status='approved')
            db.session.add(event);over_events.append(event)
        db.session.flush()
        seed_aop_commitments(now.year-1,Campus.query.order_by(Campus.id).all(),over_events)
        db.session.commit()
        for name in app.jinja_env.list_templates():app.jinja_env.get_template(name)
    server=make_server('127.0.0.1',0,app)
    Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}'
    charts='[data-review-chart],[data-campus-chart],[data-month-chart],[data-sex-chart]'
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True)
            context=browser.new_context(reduced_motion='reduce')
            context.add_cookies([dict(name='session',value=cookies['director'],url=base)])
            page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            for enabled in (False,True):
                app.config['FINDING_REVIEWS_ENABLED']=enabled
                baseline=None
                for width in (1440,1280,1024,768,390,320):
                    page.set_viewport_size(dict(width=width,height=900))
                    assert page.goto(base+'/workspace/overview?period=annual').status==200
                    page.wait_for_load_state('networkidle')
                    assert page.locator('.metric-title').all_text_contents()==[
                        'Conducted Activities','Verified Attendees','Campus Commitments Met']
                    assert page.locator(charts).count()==4
                    expect(page.locator('.review-card [data-review-chart] .main-svg').first).to_be_visible()
                    for selector in ('[data-campus-chart]','[data-month-chart]','[data-sex-chart]'):
                        expect(page.locator(selector+' .main-svg').first).to_be_visible()
                    values=page.locator(charts).evaluate_all('els=>els.map(el=>el.getAttribute("data-chart-values"))')
                    if baseline is None:baseline=values
                    assert baseline==values,'Resizing changed chart values'
                    assert len(json.loads(page.locator('[data-month-chart]').get_attribute('data-chart-labels')))==12
                    assert not page.evaluate('document.documentElement.scrollWidth>innerWidth+1'),(enabled,width)
                    assert page.locator('.director-primary-grid > section').evaluate_all(
                        'els=>els.map(el=>el.classList.contains("review-card"))')==[True,False]
                    positions=[page.locator(selector).bounding_box() for selector in (
                        '.review-card','[data-tour-id=campus-comparison]','.director-aop',
                        '.director-trends-grid','.director-secondary-summary')]
                    if width>=1280:
                        assert abs(positions[0]['y']-positions[1]['y'])<2
                        assert positions[1]['width']>positions[0]['width']
                        trend=page.locator('.director-trends-grid > section').all()
                        assert trend[0].bounding_box()['width']>trend[1].bounding_box()['width']
                    else:
                        assert positions[0]['y']<positions[1]['y']
                        trend=page.locator('.director-trends-grid > section').all()
                        assert trend[0].bounding_box()['y']<trend[1].bounding_box()['y']
                    assert positions[2]['y'] < page.locator('.staff-scope').bounding_box()['y'] < positions[0]['y']
                    assert positions[2]['y']<positions[3]['y']<positions[4]['y']
                    tiles=page.locator('.metric-tile').evaluate_all('els=>els.map(el=>({x:el.offsetLeft,y:el.offsetTop,w:el.offsetWidth}))')
                    if width>=1024:assert len({tile['y'] for tile in tiles})==1
                    elif width>=480:assert tiles[0]['y']==tiles[1]['y'] and tiles[2]['w']>tiles[0]['w']
                    else:assert len({tile['y'] for tile in tiles})==3
                    for link in page.locator('.review-card-groups a').all():
                        box=link.bounding_box();assert box['height']>=44 and box['width']>=44
                    page.get_by_text('Expand Campus Details',exact=True).click()
                    expect(page.locator('.staff-campus-table')).to_be_visible()
                    assert page.locator('.staff-campus-table tbody tr').count()==9
                    page.get_by_text('View Delivery Values',exact=True).click()
                    expect(page.locator('.staff-value-list')).to_be_visible()
                    page.get_by_text('Expand Campus Details',exact=True).click()
                    page.get_by_text('View Delivery Values',exact=True).click()
                    page.evaluate('document.activeElement.blur();window.scrollTo(0,0)')
                    page.screenshot(path=str(out/f'director-{enabled}-{width}.png'),full_page=True)
                    checks.append([enabled,width,'Order, four charts, original values, targets, reflow'])
                page.set_viewport_size(dict(width=390,height=900))
                page.goto(base+'/workspace/overview?period=all&campus_id=1&sex=female')
                page.wait_for_load_state('networkidle')
                assert page.locator('.director-aop').count()==1
                assert 'campus=1' in page.get_by_role('link',name='View AOP Goal Results').get_attribute('href')
                link=page.locator('.review-card-groups a').first.get_attribute('href')
                assert 'campus_id=1' in link and 'sex=female' in link
                page.locator('.review-card-groups a').first.focus()
                assert page.evaluate('document.activeElement.matches(".review-card-groups a")')
                page.keyboard.press('Enter');page.wait_for_url('**/workspace/follow-up**')
                page.wait_for_load_state('networkidle')
                assert '/workspace/follow-up' in page.url
                checks.append([enabled,'Filtered scope, single annual column, keyboard queue navigation'])
            for width in (1440,1024,768,390,320):
                page.set_viewport_size(dict(width=width,height=900))
                page.goto(base+f'/workspace/overview?year={now.year-1}');page.wait_for_load_state('networkidle')
                expect(page.locator('.director-aop-rate')).to_have_text('130%')
                expect(page.locator('.director-aop-context')).to_have_text('13 completed activities exceed the Director AOP target of 10 by 3.')
                assert not page.evaluate('document.documentElement.scrollWidth>innerWidth+1')
                link=page.get_by_role('link',name='View AOP Goal Results')
                box=link.bounding_box();assert box['height']>=44 and box['width']>=44
                label=page.locator('.director-aop h3').first.bounding_box()
                assert page.locator('.director-aop-context').bounding_box()['y'] >= label['y']+label['height']
                if width==320:
                    page.evaluate("document.documentElement.style.fontSize='24px'")
                    assert not page.evaluate('document.documentElement.scrollWidth>innerWidth+1')
                    page.evaluate("document.documentElement.style.fontSize=''")
                    link.focus();page.keyboard.press('Enter');page.wait_for_url('**/annual-goals**')
                    assert f'year={now.year-1}' in page.url
                    page.go_back();page.wait_for_load_state('networkidle')
                page.screenshot(path=str(out/f'aop-exceeded-{width}.png'),full_page=True)
            checks.append('130% achievement and exceeded-target context at all five requested widths; keyboard result navigation and enlarged text')
            context.add_cookies([dict(name='session',value=cookies['coordinator'],url=base)])
            page.goto(base+'/workspace/overview?period=all');page.wait_for_load_state('networkidle')
            assert page.locator('.metric-tile').count()==5 and page.locator('.director-primary-grid').count()==0
            page.goto(base+'/workspace/reports/results?period=all');page.wait_for_load_state('networkidle')
            assert page.locator('.metric-tile').count()==5
            checks.append('Coordinator Overview and Reports retain five metrics')
            context.add_cookies([dict(name='session',value=cookies['director'],url=base)])
            page.goto(base+'/workspace/overview?year=1900&activity_name=NoSuchSyntheticActivity');page.wait_for_load_state('networkidle')
            assert page.locator('.review-empty').is_visible() and page.locator('.metric-tile').count()==3
            page.evaluate("document.documentElement.style.fontSize='24px'")
            assert not page.evaluate('document.documentElement.scrollWidth>innerWidth+1')
            checks.append('Empty scope and enlarged text')
            page.goto(base+'/workspace/overview?period=all&tour=1');page.wait_for_load_state('networkidle')
            for title in ('Review AOP Achievement','Start with University Results','Follow Up With Evidence','Campus Accomplishments'):
                expect(page.locator('#tourTitle')).to_have_text(title)
                page.locator('[data-tour-next]').click()
            page.locator('[data-tour-skip]').click()
            expect(page.locator('.first-use-tour')).not_to_be_visible()
            checks.append('Director guide follows summary, attention, campus and annual sections')
            blocked=browser.new_context(viewport=dict(width=390,height=900))
            blocked.add_cookies([dict(name='session',value=cookies['director'],url=base)])
            unavailable=blocked.new_page()
            unavailable.route('**/plotly-5.24.1.min.js',lambda route:route.abort())
            unavailable.goto(base+'/workspace/overview?period=all');unavailable.wait_for_load_state('networkidle')
            unavailable.get_by_text('Expand Campus Details',exact=True).click()
            expect(unavailable.locator('.staff-campus-table')).to_be_visible()
            expect(unavailable.locator('.sex-breakdown-table')).to_be_visible()
            assert unavailable.locator('.review-card-groups a').count()==4
            checks.append('Unavailable chart library retains exact values and review actions')
            blocked.close()
            native=browser.new_context(java_script_enabled=False,viewport=dict(width=320,height=900))
            native.add_cookies([dict(name='session',value=cookies['director'],url=base)])
            fallback=native.new_page();fallback.goto(base+'/workspace/overview?period=all')
            fallback.get_by_text('Expand Campus Details',exact=True).click()
            expect(fallback.locator('.staff-campus-table')).to_be_visible()
            fallback.get_by_text('View Delivery Values',exact=True).click()
            expect(fallback.locator('.staff-value-list')).to_be_visible()
            assert fallback.locator('.sex-breakdown-table').is_visible()
            assert fallback.locator('.review-card-groups a').count()==4
            checks.append('No-JavaScript chart values and queue links')
            native.close();context.close();browser.close()
        assert not errors,errors
        print(f'{len(checks)} Director rearrangement browser groups passed; {out}')
    finally:
        (out/'results.json').write_text(json.dumps(dict(checks=checks,errors=errors),indent=2),encoding='utf-8')
        server.shutdown()


if __name__=='__main__':main()
