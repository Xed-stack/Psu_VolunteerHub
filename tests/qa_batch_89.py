"""Local Chromium coverage for saved participation and roster navigation."""
from datetime import datetime

from playwright.sync_api import expect, sync_playwright

from app.models import db
from app.models.user import User
from tests.qa_batch_80 import server
from tests.test_consolidated_reports import app
from tests.test_participation_summary import participation_case


def check_layout(page):
    for width in (1366, 1440, 1920, 390, 320):
        page.set_viewport_size(dict(width=width, height=900))
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (page.url, width)
        for control in page.locator('.av-roster :is(input:not([type=hidden]), select, button):visible').all():
            box = control.bounding_box()
            assert box['x'] >= 0 and box['x'] + box['width'] <= width and box['height'] >= 44, (
                width, control.evaluate('e => e.outerHTML.slice(0, 100)'), box)
    page.set_viewport_size(dict(width=1366, height=900))


def test_participation_workspace(app, server, monkeypatch):
    now = datetime(2026, 11, 11, 17, 1)
    for module in ('app.routes.api_v1_activities', 'app.routes.coordinator', 'app.services.activity_workflow'):
        monkeypatch.setattr(module + '.local_now', lambda: now)
    activity = participation_case(app)
    path = f'{server}/workspaces/activities?year=2026&record={activity.id}&detail='
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for role in ('director', 'coordinator_a'):
            user = db.session.get(User, app.extra['users'][role])
            cookie = app.session_interface.get_signing_serializer(app).dumps(
                dict(_user_id=str(user.id), _fresh=True, auth_version=user.auth_version))
            context = browser.new_context(viewport=dict(width=1366, height=900))
            context.add_cookies([dict(name='session', value=cookie, url=server)])
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(path + 'participants&roster_q=Guest', wait_until='networkidle')
            panel = page.locator('.av-roster')
            expect(panel).to_contain_text('Eligible for certificates')
            check_layout(page)
            if role == 'director':
                expect(panel).not_to_contain_text('Guest')
                expect(panel).not_to_contain_text('No roster entries')
            else:
                expect(panel.get_by_role('searchbox')).to_have_value('Guest')
            page.locator('.av-tabs a[href*="detail=attendance"]').click()
            expect(panel).to_contain_text('Eligible for certificates')
            assert 'roster_q' not in page.url
            check_layout(page)
            if role == 'director':
                expect(panel.locator('.attendance-editor, .attendance-pages, table')).to_have_count(0)
                expect(panel.locator('div').filter(has=page.get_by_text('Unmarked', exact=True)).last).to_contain_text('2')
            else:
                expect(panel.get_by_role('searchbox')).to_have_value('')
                expect(panel.locator('.attendance-rows li')).to_have_count(6)
                panel.get_by_role('button', name='Unmarked only').click()
                target = panel.get_by_role('group', name='Attendance for Guest 2')
                target.get_by_role('button', name='Attended', exact=True).press('Space')
                expect(panel).to_contain_text('1 hidden change will also be saved')
                panel.get_by_role('button', name='Undo all').click()
                expect(target).to_be_visible()
                panel.get_by_role('button', name='Clear filters').click()
                panel.get_by_role('searchbox').fill('EX-2')
                expect(panel.locator('.attendance-rows li')).to_have_count(1)
                expect(panel).to_contain_text('Guest 2')
                target.get_by_role('button', name='Attended', exact=True).click()
                expect(panel).to_contain_text('saved attendance · 2')
                with page.expect_response(lambda r: r.request.method == 'POST' and '/attendance' in r.url) as save:
                    panel.get_by_role('button', name='Save attendance', exact=True).click()
                assert save.value.ok
                expect(panel).to_contain_text('saved attendance · 3')
                page.reload(wait_until='networkidle')
                expect(panel).to_contain_text('saved attendance · 3')
            assert not errors
            context.close()
        browser.close()
