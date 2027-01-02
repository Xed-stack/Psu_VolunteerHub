"""Local Chromium walkthrough for masterlist selection and corrections."""
from datetime import datetime
from io import BytesIO
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright
from reportlab.pdfgen.canvas import Canvas

from app.models import db
from app.models.user import User
from tests.qa_batch_80 import server
from tests.test_consolidated_workflow import app, login, make_proposal
from tests.test_coordinator_masterlists_refined import create_draft


def check_layout(page):
    for width in (1366, 1440, 1920, 390, 320):
        page.set_viewport_size(dict(width=width, height=900))
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (page.url, width)
    page.set_viewport_size(dict(width=1366, height=900))


def check_submission_queue(page, server, call_id, record):
    base = server + '/workspaces/annual?year=2026'
    page.goto(base + '&tab=call', wait_until='networkidle')
    expect(page.get_by_label('Call link', exact=True)).to_be_visible()
    check_layout(page)
    queue = base + f'&tab=submissions&call_id={call_id}'
    page.goto(queue, wait_until='networkidle')
    check_layout(page)
    year = page.locator('.pc-cycle-filter select')
    other_year = next(value for value in year.locator('option').evaluate_all(
        'options => options.map(o => o.value)') if value != '2026')
    year.select_option(other_year)
    page.locator('.pc-cycle-filter button').click()
    query = parse_qs(urlsplit(page.url).query)
    assert query['year'] == [other_year] and 'call_id' not in query
    page.go_back(wait_until='networkidle')
    expect(year).to_have_value('2026')
    page.go_forward(wait_until='networkidle')
    expect(year).to_have_value(other_year)

    page.goto(queue + f'&filter=pending&q=Math&record={record}', wait_until='networkidle')
    page.get_by_text('Mark unanswered findings Yes').click()
    page.get_by_role('button', name='Accept for consolidation').click()
    page.get_by_role('link', name='Review remaining submissions').click()
    expect(page.locator('.pc-submissions-table tbody')).to_contain_text('English')
    assert 'q' not in parse_qs(urlsplit(page.url).query)


def approve_resubmission(page, server):
    page.goto(server + '/workspaces/annual?tab=masterlist&year=2026', wait_until='networkidle')
    check_layout(page)
    page.get_by_role('link', name='Review masterlist').click()
    expect(page.get_by_text('Coordinator response', exact=False)).to_contain_text('Checked all three')
    dialog = page.get_by_role('dialog')
    pdf = BytesIO()
    canvas = Canvas(pdf)
    canvas.drawString(60, 720, 'Batch 87 approval')
    canvas.save()
    for search, count in [('Education', 1), ('', 2)]:
        page.locator('[name=proposal_search]').fill(search)
        page.locator('.list-head input[type=checkbox]').check()
        page.get_by_role('button', name='Apply shared approval proof').click()
        expect(dialog.locator('[name=revision]')).to_have_count(count)
        if search:
            dialog.locator('[name=shared_document]').set_input_files(
                dict(name='approval.pdf', mimeType='application/pdf', buffer=pdf.getvalue()))
            dialog.locator('[name=document_reference]').fill('Batch 87')
        else:
            dialog.locator('[name=batch_document_id]').select_option(index=1)
        for field, value in [('approving_authority', 'Director'), ('approval_identifier', 'AP-87'),
                             ('decision_date', '2026-11-20')]:
            dialog.locator(f'[name={field}]').fill(value)
        dialog.get_by_role('button', name='Apply approval proof').click()
        expect(page.locator('progress')).to_have_attribute('value', '1' if search else '3')
        if search:
            expect(page.get_by_role('button', name='Approve masterlist')).to_be_disabled()
    page.get_by_role('button', name='Approve masterlist').click()
    dialog.locator('[name=confirmation_reference]').fill('CONF-87')
    dialog.get_by_role('button', name='Confirm masterlist approval').click()
    expect(page.get_by_text('Finalized and read-only')).to_be_visible()
    page.reload(wait_until='networkidle')
    expect(page.get_by_text('Finalized and read-only')).to_be_visible()


def test_return_cycle(app, server):
    proposals = [make_proposal(app, status='accepted', receipt=name, department_name=name)
                 for name in ('Extension', 'Education', 'Research')]
    owner = login(app.test_client(), app, 'coordinator_a')
    batch = create_draft(owner, proposals, app.extra['call_id'])
    assert owner.post(f'/hub/masterlists/{batch.id}/endorse').status_code == 302
    batch.endorsed_at = datetime(2026, 12, 31, 17, 30)
    db.session.commit()
    path = server + f'/workspaces/annual?year=2026&tab=masterlist&record={batch.id}'
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        def staff(role):
            user = db.session.get(User, app.extra['users'][role])
            user.first_use_guide_dismissed_at = datetime.utcnow()
            db.session.commit()
            cookie = app.session_interface.get_signing_serializer(app).dumps(
                dict(_user_id=str(user.id), _fresh=True, auth_version=user.auth_version))
            context = browser.new_context(viewport=dict(width=1366, height=900), timezone_id='UTC')
            context.add_cookies([dict(name='session', value=cookie, url=server)])
            page = context.new_page()
            page.set_default_timeout(8000)
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(path, wait_until='networkidle')
            return page

        director = staff('director')
        expect(director.locator('.ml-review header')).to_contain_text('Jan 1, 2027')
        search = director.locator('[name=proposal_search]')
        select_all = director.locator('.list-head input[type=checkbox]')
        director.locator('.entry input[type=checkbox]').first.check()
        expect(select_all).to_have_js_property('indeterminate', True)
        director.get_by_role('button', name='Complete (0)').click()
        expect(select_all).to_be_disabled()
        director.get_by_role('button', name='All (3)').click()
        expect(select_all).not_to_be_checked()
        search.fill('Education')
        select_all.press('Space')
        director.get_by_role('button', name='Apply shared approval proof').click()
        dialog = director.get_by_role('dialog')
        expect(dialog.locator('[name=revision]')).to_have_count(1)
        expect(dialog.locator('[name=revision]')).to_have_value(f'{proposals[1].id}:1')
        director.keyboard.press('Escape')
        expect(director.get_by_role('button', name='Apply shared approval proof')).to_be_focused()
        search.fill('Research')
        expect(director.get_by_role('button', name='Apply shared approval proof')).to_have_count(0)
        search.fill('')
        check_layout(director)
        director.get_by_role('button', name='Return for correction').click()
        expect(dialog).to_contain_text('0 of 3 proposal revisions have complete proof')
        dialog.locator('[name=note]').fill('Clarify the implementing units.')
        dialog.get_by_role('button', name='Return for correction').click()
        expect(director.locator('.return-note')).to_have_text('Clarify the implementing units.')
        director.reload(wait_until='networkidle')
        expect(director.locator('.return-note')).to_have_text('Clarify the implementing units.')
        expect(director.locator('main form[method=post]')).to_have_count(0)
        check_layout(director)
        director.get_by_role('link', name='Back to masterlists').click()
        director.get_by_role('link', name='View correction').first.click()
        expect(director.locator('.return-note')).to_have_text('Clarify the implementing units.')

        coordinator = staff('coordinator_a')
        expect(coordinator.locator('.ml-record-facts time')).to_have_text('Jan 1, 2027')
        check_layout(coordinator)
        coordinator.goto(path + '&ml_status=returned', wait_until='networkidle')
        coordinator.get_by_role('link', name='Open revised draft').click()
        response = coordinator.locator('[name=correction_response]')
        expect(response).to_be_visible()
        assert parse_qs(urlsplit(coordinator.url).query)['ml_status'] == ['draft']
        check_layout(coordinator)
        response.fill('Checked all three implementing units.')
        coordinator.get_by_role('button', name='Resubmit masterlist to Director').click()
        expect(response).to_have_count(0)
        coordinator.goto(path, wait_until='networkidle')
        expect(coordinator.get_by_role('link', name='View submitted version')).to_be_visible()
        expect(coordinator.get_by_text('Open revised draft')).to_have_count(0)
        director.reload(wait_until='networkidle')
        expect(director.locator('.return-note')).to_have_text('Clarify the implementing units.')
        approve_resubmission(director, server)
        coordinator.reload(wait_until='networkidle')
        expect(coordinator.get_by_role('link', name='View approved version')).to_be_visible()
        first = make_proposal(app, receipt='math', department_name='Math')
        make_proposal(app, receipt='english', department_name='English')
        check_submission_queue(coordinator, server, app.extra['call_id'], first.id)
        assert not errors
        browser.close()
