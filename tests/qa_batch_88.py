"""Populated Chromium checks for activity filters, delivery and completion."""
from datetime import datetime

from playwright.sync_api import expect, sync_playwright

from app.models import db
from app.models.user import User
from tests.qa_batch_80 import server
from tests.test_consolidated_reports import app, make_event


def check_layout(page):
    for width in (1366, 1440, 1920, 390, 320):
        page.set_viewport_size(dict(width=width, height=900))
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (page.url, width)
        for control in page.locator('.ac-filters input, .ac-filters select, .ac-filters button').all():
            box = control.bounding_box()
            assert box and box['x'] >= 0 and box['x'] + box['width'] <= width and box['height'] >= 44, (width, box)
    page.set_viewport_size(dict(width=1366, height=900))


def test_activity_workspace(app, server, monkeypatch):
    now = datetime(2027, 1, 2)
    monkeypatch.setattr('app.routes.api_v1_activities.local_now', lambda: now)
    activity = make_event(app, 'River restoration')
    missing = make_event(app, 'Tree planting', attendance=False, evidence=False)
    missing.category = 'Education'
    cancelled = make_event(app, 'Cancelled workshop', attendance=False, evidence=False)
    cancelled.lifecycle_status = 'cancelled'
    db.session.commit()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for role in ('director', 'coordinator_a'):
            now = datetime(2027, 1, 2)
            user = db.session.get(User, app.extra['users'][role])
            cookie = app.session_interface.get_signing_serializer(app).dumps(
                dict(_user_id=str(user.id), _fresh=True, auth_version=user.auth_version))
            context = browser.new_context(viewport=dict(width=1366, height=900))
            context.add_cookies([dict(name='session', value=cookie, url=server)])
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            base = server + '/workspaces/activities?year=2026'
            page.goto(base, wait_until='networkidle')
            board = page.locator('.ac-board')
            expect(board.locator('.ac-eyebrow')).to_contain_text('2026 annual cycle')
            filters = board.locator('.ac-filters')
            check_layout(page)
            category = filters.locator('[name=category]')
            schedule = filters.locator('[name=tab]')
            schedule.select_option('past')
            category.select_option('Environment')
            filters.locator('button').focus()
            filters.locator('button').press('Enter')
            rows = board.locator('.ac-table-wrap tbody tr')
            expect(rows).to_have_count(1)
            expect(rows).to_contain_text('Report ready')
            expect(category.locator('option[value=Education]')).to_have_count(1)
            search = board.locator('input[type=search]')
            search.fill('River')
            page.reload(wait_until='networkidle')
            expect(search).to_have_value('River')
            expect(schedule).to_have_value('past')
            expect(category).to_have_value('Environment')
            link = rows.locator('a[data-activity]')
            link.click()
            expect(board.locator('.av-head h2')).to_be_focused()
            expect(schedule).to_have_value('past')
            check_layout(page)
            expect(board.locator('.av-report-handoff a')).to_have_count(int(role == 'coordinator_a'))
            board.locator('.av-head-top a').first.click()
            expect(board.locator('.av-head')).to_have_count(0)
            expect(link).to_be_focused()
            expect(schedule).to_have_value('past')
            page.go_back(wait_until='networkidle')
            expect(board.locator('.av-head')).to_be_visible()
            page.go_forward(wait_until='networkidle')
            expect(board.locator('.av-head')).to_have_count(0)
            search.fill('')
            category.select_option('')
            filters.locator('button').click()
            expect(rows).to_have_count(2)
            if role == 'coordinator_a':
                board.locator('.ac-queue-tabs').get_by_text('Cancelled').click()
            else:
                schedule.select_option('cancelled')
                filters.locator('button').click()
            expect(rows).to_have_count(1)
            expect(rows).to_contain_text('Cancelled workshop')
            page.route('**/api/v1/workspaces/activities*', lambda route: route.fulfill(status=503), times=1)
            page.reload(wait_until='networkidle')
            expect(page.get_by_text('Sign in again', exact=True)).to_have_count(0)
            page.get_by_role('button', name='Try again').click()
            expect(rows).to_contain_text('Cancelled workshop')
            for year in (2000, 9999, 2027, 2026):
                filters.locator('input[name=year]').fill(str(year))
                filters.locator('button').click()
                expect(board.locator('.ac-eyebrow')).to_contain_text(f'{year} annual cycle')
                expect(page.locator('.activities-page')).to_have_attribute('aria-busy', 'false')
            page.goto(server + '/workspaces/activities?year=bad&queue=old&tab=unknown', wait_until='networkidle')
            expect(schedule).to_have_value('all')
            expect(filters.locator('input[name=year]')).to_have_value(
                page.evaluate("new Intl.DateTimeFormat('en-US', {year:'numeric',timeZone:'Asia/Manila'}).format(new Date())"))
            now = datetime(2026, 11, 11, 16, 59, 58)
            page.goto(base + '&tab=past&category=Environment', wait_until='networkidle')
            expect(rows).not_to_contain_text('River restoration')
            now = activity.end_date
            expect(rows).to_contain_text('River restoration', timeout=10000)
            context.clear_cookies()
            page.get_by_role('form', name='Activity filters').locator('button').click()
            expect(page.get_by_role('link', name='Sign in again')).to_have_attribute('href', '/auth/login')
            assert not errors
            context.close()
        browser.close()
