"""Opt-in browser checks using an in-memory database and isolated sessions."""
from datetime import datetime

from playwright.sync_api import expect, sync_playwright

from app.models import db
from app.models.user import User
from tests.qa_batch_80 import server
from tests.test_consolidated_reports import app, make_event
from tests.test_director_home import report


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
