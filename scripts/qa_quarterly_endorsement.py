"""Run after the React build. Uses a disposable copy of the December 2026 fixture."""
import logging
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'docs' / 'presentation-2026-12-16'))
import common


def exercise(app, browser, base):
    from app.models import db
    from app.models.simple_hub import HubReport
    from app.models.user import User

    def home(role):
        with app.app_context():
            user = User.query.filter_by(email=role + '@psu.edu').one()
            client = app.test_client()
            with client.session_transaction() as session:
                session.update(_user_id=str(user.id), _fresh=True, auth_version=user.auth_version)
            name = app.config['SESSION_COOKIE_NAME']
            page = browser.new_page()
            page.context.add_cookies([dict(name=name, value=client.get_cookie(name).value, url=base)])
        page.goto(base + '/workspaces/home?year=2026&quarter=4')
        return page

    def endorse(report_id, label):
        with coordinator.expect_response(
            lambda response: response.request.method == 'POST'
            and response.url.endswith(f'/hub/reports/{report_id}/endorse'), timeout=8000
        ) as result:
            coordinator.get_by_role('button', name=label, exact=True).click()
        assert result.value.status == 200
        with app.app_context():
            report = db.session.get(HubReport, report_id)
            assert report.status == 'endorsed' and report.frozen
            return report.frozen

    director = home('director')
    coordinator = home('coordinator')
    record = director.locator('main a[href*="record=24"]')
    expect(record).to_have_count(0)
    coordinator.get_by_text('Review report', exact=True).first.click()
    original = endorse(24, 'Endorse report')
    director.reload()
    record.first.click()
    director.locator('main textarea:visible').first.fill('Correct the reported results.')
    director.get_by_role('button', name='Return for correction', exact=True).click()
    expect(director.get_by_role('status').get_by_text('Saved return reason', exact=True)).to_be_visible()

    coordinator.goto(base + '/workspaces/home?year=2026&quarter=4')
    coordinator.get_by_text('Fix and resubmit', exact=True).first.click()
    coordinator.locator('[name="actual.outcomes"]').first.fill('Updated quarterly results')
    resubmit = coordinator.get_by_role('button', name='Resubmit revised report')
    expect(resubmit).to_be_disabled()
    coordinator.get_by_text('Save all changes', exact=True).first.click()
    expect(resubmit).to_be_enabled()
    with app.app_context():
        revision = HubReport.query.filter_by(replaces_id=24).one()
        assert revision.status == 'draft' and revision.actual['outcomes'] == 'Updated quarterly results'
        revision_id = revision.id
    endorse(revision_id, 'Resubmit revised report')
    with app.app_context():
        assert db.session.get(HubReport, 24).frozen == original


def main():
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    with TemporaryDirectory() as temp:
        folder = Path(temp) / 'run'
        shutil.copytree(common.here / 'snapshot', folder)
        app = common.init(folder)
        from app.models import db
        server = make_server('127.0.0.1', 0, app, threaded=True)
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    exercise(app, browser, f'http://127.0.0.1:{server.server_port}')
                finally:
                    browser.close()
        finally:
            server.shutdown()
            server.server_close()
            with app.app_context():
                db.engine.dispose()
    print('Passed quarterly endorsement, return, revision and resubmission.')


if __name__ == '__main__':
    main()
