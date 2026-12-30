"""Opt-in Chromium walkthrough of the six Batch 72 tasks using the in-memory Hub fixture."""
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from threading import Thread

import pytest
from playwright.sync_api import expect, sync_playwright
from reportlab.pdfgen.canvas import Canvas
from werkzeug.serving import make_server

from app.models import db
from app.models.audit import AuditLog
from app.models.event import Attendance, Event, Registration
from app.models.simple_hub import (ApprovalRecord, HubActivityLink, HubReport, ProposalCall,
                                   ProposalMasterlist, WorkflowAction)
from app.models.user import User
from app.services.activity_workflow import local_now
from tests.test_simple_hub import app, make_call, make_proposal
from tests.test_consolidated_reports import make_event


@pytest.fixture
def server(app):
    assert app.testing and db.engine.url.database in ('', None, ':memory:')
    app.config['SERVER_NAME'] = None
    with make_server('127.0.0.1', 0, app) as http:
        thread = Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{http.server_port}'
        finally:
            http.shutdown()
            thread.join()


@pytest.mark.parametrize('via_listing', [False, True], ids=['home', 'full-list'])
def test_journeys(app, server, via_listing, monkeypatch):
    run_journeys(app, server, via_listing, monkeypatch)


def run_journeys(app, server, via_listing, monkeypatch, audit=None, cover_format='PNG'):
    call_id, memo_id = make_call(app)
    db.session.get(ProposalCall, call_id).memorandum_id = memo_id
    db.session.commit()
    proposal_id = make_proposal(app, call_id, 'accepted')
    pdf = BytesIO()
    document = Canvas(pdf)
    document.drawString(60, 720, 'Office A approval QA80')
    document.save()
    (Path(app.config['PRIVATE_UPLOAD_FOLDER']) / 'proposals/receipt-a.pdf').write_bytes(pdf.getvalue())
    users = app.extra['users']
    for uid in users.values():
        db.session.get(User, uid).first_use_guide_dismissed_at = datetime.utcnow()
    db.session.commit()
    steps = []
    errors = []

    def start(role, path):
        user = db.session.get(User, users[role])
        cookie = app.session_interface.get_signing_serializer(app).dumps(
            dict(_user_id=str(user.id), _fresh=True, auth_version=user.auth_version))
        options = audit.options if audit else dict(viewport={'width': 1366, 'height': 768})
        context = browser.new_context(**options)
        if audit:
            audit.prepare(context)
        context.add_cookies([dict(name='session', value=cookie, url=server)])
        page = context.new_page()
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.set_default_timeout(12000)
        page.goto(server + path, wait_until='networkidle')
        return page

    def tap(page, label, control=None):
        target = control if control is not None else page.get_by_text(label, exact=True).filter(visible=True).first
        if audit:
            audit.activate(page, target, label)
        else:
            target.click()
        page.wait_for_load_state('networkidle')
        steps.append(label)

    def measure(task, maximum):
        print(task, len(steps), ' / '.join(steps))
        assert len(steps) <= maximum
        steps.clear()

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        coordinator = start('coordinator_a', '/workspace/overview')
        tap(coordinator, 'Masterlists')
        tap(coordinator, 'Office A', coordinator.locator('.ml-choice').filter(has_text='Office A').get_by_role('checkbox'))
        tap(coordinator, 'Create masterlist draft')
        tap(coordinator, 'Submit masterlist to Director')
        expect(coordinator.get_by_text('Submitted to Director', exact=True).first).to_be_visible()
        db.session.expire_all()
        masterlist = ProposalMasterlist.query.one()
        assert masterlist.status == 'endorsed'
        assert [(i.proposal_id, i.proposal_version) for i in masterlist.items] == [(proposal_id, 1)]
        measure('Endorsement', 4)

        director = start('director', '/workspace/overview')
        tap(director, 'Review Lingayen masterlist')
        for name, value in [('approving_authority', 'Board'), ('approval_identifier', 'QA80'),
                            ('decision_date', local_now().date().isoformat())]:
            field = director.locator(f'[name={name}]')
            if audit:
                audit.field(director, field, name)
            field.fill(value)
        if audit:
            audit.field(director, director.locator('[name=supporting_document]'), 'Approval PDF')
        director.locator('[name=supporting_document]').set_input_files(
            dict(name='approval.pdf', mimeType='application/pdf', buffer=pdf.getvalue()))
        director.once('dialog', lambda dialog: dialog.accept())
        tap(director, 'Save document and approve masterlist')
        expect(director.locator('header .pill.good')).to_contain_text('Approved')
        expect(director.get_by_text('Finalized and read-only', exact=True)).to_be_visible()
        db.session.expire_all()
        assert masterlist.status == 'confirmed'
        approval = ApprovalRecord.query.filter_by(masterlist_id=masterlist.id, proposal_id=proposal_id).one()
        assert approval.covered_revision == 1 and approval.document
        measure('Approval', 2)
        other_campus = start('coordinator_b', '/workspaces/home')
        outside = other_campus.request.get(
            f'{server}/api/v1/workspaces/proposals?tab=masterlist&record={masterlist.id}')
        assert outside.status == 404 and masterlist.reference not in outside.text()
        tap(director, 'View completed reviews')
        history = director.get_by_text('Confirmed institutional approval', exact=False).first
        expect(history).to_be_visible()
        expect(director.locator('main')).to_contain_text(masterlist.reference)
        actions = WorkflowAction.query.filter_by(reference=masterlist.reference).all()
        assert {('endorsed', users['coordinator_a']), ('confirmed', users['director'])} <= {
            (row.stage, row.actor_id) for row in actions}
        measure('History', 1)

        coordinator.reload()
        tap(coordinator, 'Prepare activity')
        start_time = (local_now() + timedelta(days=4)).replace(second=0, microsecond=0)
        title = 'Reading workshop QA80'
        fields = dict(title=title, description='Help students read.', location='Campus library',
                      date=start_time.isoformat(timespec='minutes'),
                      end_date=(start_time + timedelta(hours=1)).isoformat(timespec='minutes'),
                      slots='12', target_participants='20')
        for name, value in fields.items():
            field = coordinator.locator(f'[name={name}]')
            if audit:
                audit.field(coordinator, field, name)
            field.fill(value)
        tap(coordinator, 'SDG', coordinator.locator('[name=sdg_ids]').nth(3))
        choices = ('category', 'participant_type', 'pr.partnership_status')
        for name in choices:
            field = coordinator.locator(f'.ac-compose-form select[name="{name}"]')
            if audit:
                audit.field(coordinator, field, name)
            field.select_option(index=1)
        print('Posting fields', len(fields), 'dropdowns', len(choices))
        tap(coordinator, 'Proposal reviewed', coordinator.locator('[name=proposal_reviewed]'))
        if via_listing:
            from PIL import Image
            stale = coordinator.context.new_page()
            stale.goto(coordinator.url)
            expect(stale.locator('.ac-compose-form')).to_be_visible()
            cover = BytesIO()
            extension = 'jpg' if cover_format == 'JPEG' else cover_format.lower()
            Image.effect_noise((1280, 720), 45).save(cover, cover_format)
            coordinator.get_by_text('Optional activity settings', exact=True).click()
            coordinator.locator('[name=cover_image]').set_input_files(
                dict(name='bad.png', mimeType='image/png', buffer=b'not an image'))
            coordinator.get_by_role('button', name='Save and review activity').click()
            expect(coordinator.locator('.ac-compose-form [role=alert]')).to_contain_text('valid cover image')
            coordinator.locator('[name=cover_image]').set_input_files(
                dict(name=f'🌱.{extension}', mimeType=f'image/{cover_format.lower()}', buffer=cover.getvalue()))
            with coordinator.expect_navigation():
                coordinator.get_by_role('button', name='Save and finish later').click()
            expect(coordinator.locator('.ac-compose-form')).to_contain_text(f'Saved cover: cover.{extension}')
            expect(coordinator.locator('[name=title]')).to_have_value(title)
            coordinator.locator('[name=proposal_reviewed]').check()
            from app.routes import coordinator as coordinator_routes
            save_cover = coordinator_routes._save_event_cover

            def save_test_cover(file):
                with monkeypatch.context() as patch:
                    patch.setattr(app, 'static_folder', app.config['PRIVATE_UPLOAD_FOLDER'])
                    return save_cover(file)

            monkeypatch.setattr(coordinator_routes, '_save_event_cover', save_test_cover)
        with coordinator.expect_response('**/hub/activities/new') as review:
            tap(coordinator, 'Save and review activity')
        assert review.value.status == 200
        expect(coordinator.get_by_text('Post activity for volunteers', exact=True).first).to_be_visible()
        assert not Event.query.filter_by(title=title, lifecycle_status='approved').count()
        tap(coordinator, 'Post activity for volunteers')
        coordinator.wait_for_url('**/*detail=documents*')
        db.session.expire_all()
        event = Event.query.filter_by(title=title).one()
        assert event.lifecycle_status == 'approved'
        if via_listing:
            assert (Path(app.config['PRIVATE_UPLOAD_FOLDER']) / event.cover_image_path).read_bytes() == cover.getvalue()
            with stale.expect_response('**/hub/activities/new') as attempt:
                stale.get_by_role('button', name='Save and finish later').click()
            assert attempt.value.status == 409
            expect(stale.locator('.ac-compose-form [role=alert]')).to_contain_text('already posted')
            assert HubActivityLink.query.filter_by(proposal_id=proposal_id, proposal_version=1).count() == 1
            stale.close(run_before_unload=False)
        link = HubActivityLink.query.filter_by(event_id=event.id).one()
        assert (link.proposal_id, link.proposal_version) == (proposal_id, 1)
        measure('Posting', 5)
        if via_listing and not audit:
            from app.services.hub_tracking import cycle_for
            year = cycle_for(db.session.get(ProposalCall, call_id))
            response = coordinator.request.get(
                f'{server}/api/v1/workspaces/proposals?tab=submissions&year={year}&record={proposal_id}')
            proposal = response.json()['selected']
            assert proposal['activity_url'] and not proposal['compose_url'] and not proposal['prepare_activity']
            for page in (director, coordinator):
                page.goto(f'{server}/workspaces/calendar')
                expect(page.locator('.cy-board')).to_be_visible()
                expect(page.locator('.cy-head .cy-primary')).to_have_count(int(page is coordinator))
            director.set_viewport_size({'width': 390, 'height': 844})
            for label, view in [('Documents', 'documents'), ('Open record', 'summary')]:
                director.goto(f'{server}/workspaces/activities?year={event.date.year}')
                director.get_by_role('searchbox', name='Search activities').fill(title)
                expect(director.locator('.ac-table-wrap')).to_contain_text(title)
                row = director.locator('.ac-table-wrap tr').filter(has_text=title)
                row.get_by_role('link', name=label, exact=True).click()
                heading = director.locator('.av-head h2')
                expect(heading).to_have_text(title)
                expect(heading).to_be_focused()
                expect(heading).to_be_in_viewport()
                assert f'detail={view}' in director.url or view == 'summary'

        volunteer = start('volunteer', '/volunteer_dash')
        signup = volunteer.locator(f'.v-choices a[href*="/register/{event.id}?"]')
        if via_listing:
            tap(volunteer, 'Find activities', volunteer.locator('[data-tour-id=opportunities]'))
            signup = volunteer.get_by_role('link', name='Review before signing up ' + title)
        tap(volunteer, 'Review before signing up', signup)
        expect(volunteer.locator('#accept_agreement')).not_to_be_checked()
        tap(volunteer, 'Accept agreement', volunteer.locator('#accept_agreement'))
        tap(volunteer, 'Confirm my registration')
        expect(volunteer.get_by_text('Registration confirmed', exact=True)).to_be_visible()
        db.session.expire_all()
        reg = Registration.query.filter_by(event_id=event.id, user_id=users['volunteer']).one()
        assert reg.status == 'confirmed' and reg.policy_accepted_at
        measure('Signup', 4 if via_listing else 3)
        tap(volunteer, 'Cancel my registration')
        db.session.refresh(reg)
        assert reg.status == 'confirmed'
        with volunteer.expect_response(lambda response: response.request.method == 'POST'
                                       and f'/registrations/{reg.id}/cancel' in response.url) as withdrawal:
            tap(volunteer, 'Yes, cancel my registration')
        assert withdrawal.value.status == 302
        volunteer.wait_for_url(server + withdrawal.value.headers['location'], wait_until='networkidle')
        db.session.refresh(reg)
        assert reg.status == 'cancelled'
        logs = AuditLog.query.filter_by(actor_id=users['volunteer'], target_id=reg.id).all()
        assert {'participation_agreement_accepted', 'volunteer_withdrawn'} <= {log.action for log in logs}
        measure('Withdrawal', 2)
        if audit:
            audit.layout(volunteer, 'Withdrawal confirmed')
        if not via_listing:
            nda_event = Event(title='Confidential workshop', description='Check both agreements.',
                              date=start_time, end_date=start_time + timedelta(hours=1),
                              campus_id=event.campus_id, lifecycle_status='approved', slots=5,
                              nda_required=True, nda_text='Keep participant details confidential.', nda_version='N1')
            db.session.add(nda_event)
            db.session.commit()
            volunteer.goto(f'{server}/opportunities/register/{nda_event.id}')
            tap(volunteer, 'Accept agreement', volunteer.locator('#accept_agreement'))
            nda = volunteer.locator('#accept_nda')
            expect(nda).not_to_be_checked()
            assert not nda.evaluate('input => input.form.checkValidity()')
            tap(volunteer, 'Accept NDA', nda)
            tap(volunteer, 'Confirm my registration')
            expect(volunteer.get_by_text('Registration confirmed', exact=True)).to_be_visible()
            db.session.expire_all()
            signed = Registration.query.filter_by(event_id=nda_event.id, user_id=users['volunteer']).one()
            assert signed.status == 'confirmed' and signed.nda_accepted_at and signed.nda_version == 'N1'
            measure('NDA review page to registration (separate check)', 3)
            check_reporting(app, coordinator, server, pdf.getvalue(), monkeypatch)
        assert not errors
        browser.close()


def check_reporting(app, page, server, pdf, monkeypatch):
    # A separate delivered activity keeps the measured signup and cancellation intact.
    for module in ('app.routes.coordinator', 'app.routes.api_v1_reports', 'app.routes.api_v1_activities',
                   'app.services.activity_workflow'):
        monkeypatch.setattr(module + '.local_now', lambda: datetime(2026, 11, 11, 18))
    activity = make_event(app, 'Coastal workshop', attendance=False, evidence=False)
    page.goto(server + '/workspaces/reports?tab=reports&year=2026&quarter=4', wait_until='networkidle')
    page.locator('.cr-incomplete summary').click()
    page.locator(f'.cr-incomplete a[href*="detail=attendance"][href*="record={activity.id}"]').click()
    expect(page.locator('.attendance-tools select').nth(1)).to_have_value('unmarked')
    page.locator('button[data-mark=present]').first.press('Enter')
    expect(page.locator('.attendance-save button[type=submit]')).to_be_focused()
    page.get_by_text('Save attendance', exact=True).click()
    page.wait_for_url('**/*detail=documents*')
    db.session.expire_all()
    assert Attendance.query.filter_by(event_id=activity.id).one().status == 'present'
    page.locator('[data-evidence-kind=terminal_report] input[type=file]').first.set_input_files(
        dict(name='terminal_report.pdf', mimeType='application/pdf', buffer=pdf))
    page.get_by_text('Verify Document', exact=True).click()
    page.get_by_text('Prepare quarterly report', exact=True).first.click()
    page.get_by_text('Create Q4 report draft', exact=True).click()
    page.locator('.cr-detail').wait_for()
    db.session.expire_all()
    report = HubReport.query.one()
    assert report.status == 'draft' and report.campus_id == activity.campus_id
    assert activity.id in [item.activity_id for item in report.items]
    print('Verified attendance, terminal document and private quarterly draft')
