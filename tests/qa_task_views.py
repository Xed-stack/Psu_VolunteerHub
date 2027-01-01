"""Opt-in browser checks using an in-memory database and isolated sessions."""
from datetime import datetime
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from app.models import db
from app.models.user import User
from tests.qa_batch_80 import server
from tests.test_consolidated_reports import app, make_event
from tests.test_director_home import report


def check_report_sections(page, server, role):
    page.goto(server + '/workspaces/reports?tab=reports&year=2026&quarter=4')
    sections = page.get_by_role('navigation', name='Report sections')
    labels = ['Reports', 'Analytics']
    if role == 'director':
        labels.append('Consolidation')
    labels.append('Forms')
    links = sections.get_by_role('link')
    expect(links).to_have_text(labels)
    heading = page.get_by_role('heading', name='Reports & analytics', exact=True)
    heading_x = heading.bounding_box()['x']
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert page.locator('.rp-metric').evaluate_all(
        '(cards) => cards.every(card => card.scrollWidth <= card.clientWidth)')
    forms = sections.get_by_role('link', name='Forms')
    forms_url = forms.get_attribute('href')
    sections.get_by_role('link', name='Analytics').press('Enter')
    views = page.get_by_role('navigation', name='Analytics views')
    for view in ('Overview', 'Comparisons', 'Needs Attention', 'Executive Brief'):
        if view != 'Overview':
            views.get_by_role('link', name=view).click()
        expect(views.locator('[aria-current="page"]')).to_have_text(view)
        expect(page.get_by_role('status').filter(has_text='Loading')).to_have_count(0)
        expect(page.get_by_role('alert')).to_have_count(0)
        expect(sections.locator('[aria-current="page"]')).to_have_text('Analytics')
        expect(links).to_have_text(labels)
        expect(forms).to_have_attribute('href', forms_url)
        expect(links).to_have_count(len(labels))
        assert links.evaluate_all('(items) => items.every(a => a.getBoundingClientRect().height >= 44)')
        apply = page.get_by_role('button', name='Apply filters', exact=True)
        expect(apply).to_be_enabled()
        assert apply.bounding_box()['height'] >= 44
        if page.viewport_size['width'] >= 1366:
            assert abs(heading.bounding_box()['x'] - heading_x) < 1
            year = page.get_by_role('form', name='Analytics filters').locator('[name=year]')
            assert abs(apply.bounding_box()['y'] - year.bounding_box()['y']) < 1
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    if role == 'director':
        sections.get_by_role('link', name='Consolidation').click()
        query = parse_qs(urlsplit(page.url).query)
        assert (query['tab'], query['year'], query['quarter']) == (['consolidation'], ['2026'], ['4'])
        expect(links).to_have_text(labels)
        expect(forms).to_have_attribute('href', forms_url)
        expect(sections.locator('[aria-current="page"]')).to_have_text('Consolidation')
    else:
        forms.click()
        expect(page).to_have_url(server + forms_url)


def check_analytics_scope(page, server, role, campus_id):
    path = f'/workspaces/reports?tab=analytics&year=2026&quarter=4&campus_id={campus_id}'
    page.route('**/api/v1/workspaces/analytics*', lambda route: route.fulfill(
        status=503, json={'error': 'Data unavailable'}), times=1)
    page.goto(server + path)
    expect(page.get_by_role('alert')).to_contain_text('Data unavailable')
    sections = page.get_by_role('navigation', name='Report sections')
    reports = sections.get_by_role('link', name='Reports', exact=True)
    query = parse_qs(urlsplit(reports.get_attribute('href')).query)
    assert (query['year'], query['quarter'], query['campus_id']) == (['2026'], ['4'], [str(campus_id)])
    page.get_by_role('button', name='Retry', exact=True).press('Enter')
    form = page.get_by_role('form', name='Analytics filters')
    apply = form.get_by_role('button', name='Apply filters', exact=True)
    expect(apply).to_be_enabled()
    expect(page.get_by_role('alert')).to_have_count(0)
    if role == 'director':
        sections.get_by_role('link', name='Consolidation').click()
        expect(sections.locator('[aria-current="page"]')).to_have_text('Consolidation')
        sections.get_by_role('link', name='Analytics').click()
        expect(apply).to_be_enabled()
        expect(form.locator('[name=campus_id]')).to_have_value(str(campus_id))
    form.locator('[name=year]').select_option('2025')
    form.locator('[name=quarter]').select_option('2')
    expect(form.locator('[name=quarter] option:checked')).to_have_text('Q2 2025')
    apply.click()
    expect(apply).to_be_enabled()
    query = parse_qs(urlsplit(page.url).query)
    assert (query['year'], query['quarter']) == (['2025'], ['2'])
    if role == 'director':
        assert query['campus_id'] == [str(campus_id)]
    expect(page.get_by_text('Active scope:', exact=True).locator('..')).to_contain_text('Lingayen')


def check_comparison_filters(page, server, role):
    base = server + '/workspaces/reports?tab=analytics'
    form = page.get_by_role('form', name='Analytics filters')
    apply = form.get_by_role('button', name='Apply filters', exact=True)
    quarter = form.locator('[name=quarter]')
    year = form.locator('[name=compare_year]')
    baseline = form.locator('[name=compare_quarter]')
    views = page.get_by_role('navigation', name='Analytics views')
    page.goto(base + '&year=oops&quarter=5')
    expect(apply).to_be_enabled()
    assert 2000 <= int(form.locator('[name=year]').input_value()) <= 9998
    expect(page.locator('main')).not_to_contain_text('NaN')
    page.goto(base + '&view=comparisons&year=2026&quarter=1&compare_year=2026&compare_quarter=1')
    expect(page.get_by_role('alert')).to_contain_text('different comparison period')
    expect(page.get_by_text('Named comparison period')).to_have_count(0)
    expect(apply).to_be_disabled()
    page.goto(base + '&view=comparisons&year=2026&quarter=4')
    expect(apply).to_be_enabled()
    quarter.select_option('3')
    expect(baseline).to_have_value('2')
    apply.click()
    expect(page.get_by_text('Q3 2026 (Jul–Sep) compared with Q2 2026', exact=False)).to_be_visible()
    baseline.select_option('3')
    expect(apply).to_be_disabled()
    expect(page.get_by_role('alert')).to_contain_text('different comparison period')
    year.fill('2024')
    if role == 'coordinator':
        expect(page.locator('.ca-guide')).to_contain_text('Pending changes')
    apply.click()
    expect(page.get_by_text('compared with Q3 2024', exact=False)).to_be_visible()
    views.get_by_text('Overview').click()
    expect(apply).to_be_enabled()
    quarter.select_option('1')
    apply.click()
    expect(apply).to_be_enabled()
    views.get_by_text('Comparisons').click()
    expect(year).to_have_value('2024')
    expect(baseline).to_have_value('3')
    page.goto(base + '&view=comparisons&year=2026&quarter=1')
    expect(year).to_have_value('2025')
    expect(baseline).to_have_value('4')
    for q in ('1', '0'):
        page.goto(base + '&view=comparisons&year=2000&quarter=' + q, wait_until='networkidle')
        expect(page.get_by_role('alert')).to_contain_text('Earlier periods')
        expect(year).to_have_value('')
        expect(apply).to_be_disabled()
        year.fill('2001')
        expect(apply).to_be_enabled()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def test_task_views(app, server):
    for i in range(3):
        make_event(app, f'Campus workshop {i}', attendance=False, evidence=False)
    report(app.extra['campus_a'], 'QA-TASKS')
    for uid in app.extra['users'].values():
        db.session.get(User, uid).first_use_guide_dismissed_at = datetime.utcnow()
    db.session.commit()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for role in ('director', 'coordinator_a'):
            user = db.session.get(User, app.extra['users'][role])
            cookie = app.session_interface.get_signing_serializer(app).dumps(
                dict(_user_id=str(user.id), _fresh=True, auth_version=user.auth_version))
            context = browser.new_context()
            context.add_cookies([dict(name='session', value=cookie, url=server)])
            page = context.new_page()
            page.set_default_timeout(6000)
            page.set_viewport_size(dict(width=1366, height=850))
            check_comparison_filters(page, server, role)
            for width in (1920, 320):
                page.set_viewport_size(dict(width=width, height=900))
                check_report_sections(page, server, role)
                check_analytics_scope(page, server, role, app.extra['campus_a'])
            for width in (1366, 390):
                page.set_viewport_size(dict(width=width, height=850))
                page.goto(server + '/workspaces/home?year=2026&quarter=4')
                header = page.locator('th.issued')
                expect(header).to_have_attribute('aria-sort', 'descending')
                header.locator('a').press('Enter')
                expect(header).to_have_attribute('aria-sort', 'ascending')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.goto(server + '/workspace/follow-up?period=all&year=2026')
                expect(page.locator('.na-tabs a')).to_have_count(3)
                expect(page.locator('.na-board')).not_to_contain_text('My tasks')
                check_report_sections(page, server, role)
                if role == 'director':
                    continue
                page.goto(server + '/workspaces/reports?tab=reports&year=2026&quarter=4')
                for selector in ('.cr-incomplete', '.cr-history'):
                    section = page.locator(selector).first
                    expect(section).to_have_js_property('open', False)
                    section.locator('summary').first.press('Enter')
                    expect(section).to_have_js_property('open', True)
                cards = page.locator('.cr-incomplete li')
                expect(cards).to_have_count(3)
                expect(page.locator('.cr-missing-count')).to_have_text('3')
                assert cards.evaluate_all('(nodes) => nodes[0].offsetTop === nodes[1].offsetTop') == (width > 900)
                count = page.locator('.cr-missing-count')
                assert count.evaluate('n => n.offsetWidth === n.offsetHeight && getComputedStyle(n).color === "rgb(255, 255, 255)"')
                assert cards.evaluate_all('(nodes) => nodes.every(n => n.scrollWidth <= n.clientWidth)')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            context.close()
        browser.close()
