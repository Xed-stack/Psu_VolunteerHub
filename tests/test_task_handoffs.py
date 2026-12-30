import pytest

from app.models import db
from app.models.simple_hub import ProposalMasterlist
from tests.test_consolidated_workflow import app, login, make_masterlist, make_proposal


@pytest.mark.parametrize('enabled', [False, True])
def test_return_waits_for_endorsed_revision_and_stays_campus_scoped(app, enabled):
    app.config['FINDING_REVIEWS_ENABLED'] = enabled
    master = make_masterlist(app, [make_proposal(app, status='endorsed')], status='endorsed')
    client = app.test_client()
    path = '/workspace/follow-up?period=all&year=2026&'
    waiting = path + 'queue_tab=waiting'
    completed = path + 'review_tab=reviewed'

    def view(role, url):
        login(client, app, role)
        result = client.get(url)
        assert result.status_code == 200
        assert 'My tasks' not in result.text
        return result.text

    assert master.reference in view('coordinator_a', waiting)
    assert master.reference not in view('coordinator_b', waiting)
    login(client, app, 'director')
    result = client.post(f'/hub/masterlists/{master.id}/return', data={'note': 'Please correct the title.'})
    assert result.status_code == 302
    assert 'Masterlist returned for correction' in view('director', waiting)
    assert 'Returned masterlist for correction' not in view('director', completed)
    assert master.reference in view('coordinator_a', completed)
    assert master.reference not in view('coordinator_b', completed)
    revision = ProposalMasterlist.query.filter_by(replaces_id=master.id).one()
    revision.status = 'endorsed'
    db.session.commit()
    assert 'Masterlist returned for correction' not in view('director', waiting)
    assert 'Returned masterlist for correction' in view('director', completed)


def test_new_evidence_completes_request_and_waits_for_verification(app):
    from datetime import datetime
    from app.models.simple_hub import ActivityEvidenceDecision
    from app.models.event import Event

    activity = Event(title='Document check', description='Campus event', campus_id=app.extra['campus_a'],
                     date=datetime(2026, 11, 1), end_date=datetime(2026, 11, 2), lifecycle_status='approved')
    db.session.add(activity)
    db.session.flush()
    decision = ActivityEvidenceDecision(activity_id=activity.id, kind='terminal_report', status='required',
        document=dict(correction_requested_at=datetime.utcnow().isoformat()))
    db.session.add(decision)
    db.session.commit()
    path = '/workspace/follow-up?period=all&year=2026&'
    client = login(app.test_client(), app, 'director')
    assert 'Correction requested' in client.get(path + 'queue_tab=waiting').text
    decision.document = dict(replaces_milestone_id=1)
    db.session.commit()
    assert 'Replacement received' in client.get(path + 'review_tab=reviewed').text
    login(client, app, 'coordinator_a')
    assert 'Replacement uploaded' in client.get(path + 'queue_tab=waiting').text
    decision.document = dict(replaces_milestone_id=1, verified_at=datetime.utcnow().isoformat())
    db.session.commit()
    assert 'Replacement uploaded' not in client.get(path + 'queue_tab=waiting').text
    assert 'Document verified' in client.get(path + 'review_tab=reviewed').text


def test_returned_report_waits_for_endorsement_not_draft(app):
    from app.models.simple_hub import HubReport
    from tests.test_director_home import report

    original = report(app.extra['campus_a'], 'CAMPUS-RETURN')
    original.status = 'returned'
    original.return_reason = 'Please correct the totals.'
    replacement = HubReport(reference=original.reference, version=2, title='Corrected',
        campus_id=original.campus_id, year=2026, quarter=4, scope='quarterly', status='draft',
        replaces_id=original.id, supersedes_id=original.id)
    db.session.add(replacement)
    db.session.commit()
    path = '/workspace/follow-up?period=all&year=2026&'
    client = login(app.test_client(), app, 'director')
    assert 'Report returned for correction' in client.get(path + 'queue_tab=waiting').text
    original.status = 'superseded'
    replacement.status = 'endorsed'
    replacement.frozen = original.frozen
    db.session.commit()
    assert 'Report returned for correction' not in client.get(path + 'queue_tab=waiting').text
    assert 'Revised report received' in client.get(path + 'review_tab=reviewed').text
    login(client, app, 'coordinator_a')
    assert 'CAMPUS-RETURN v2' in client.get(path + 'queue_tab=waiting').text


def test_coordinator_waits_for_department_revision_and_finishes_acceptance(app):
    from datetime import datetime

    first = make_proposal(app, status='returned', decided_at=datetime.utcnow())
    client = login(app.test_client(), app, 'coordinator_a')
    path = '/workspace/follow-up?period=all&year=2026&'
    assert 'Proposal returned for correction' in client.get(path + 'queue_tab=waiting').text
    make_proposal(app, status='accepted', version=2, reference=first.reference,
                  replaces_id=first.id, decided_at=datetime.utcnow())
    assert 'Proposal returned for correction' not in client.get(path + 'queue_tab=waiting').text
    page = client.get(path + 'review_tab=reviewed').text
    assert 'Revised proposal received' in page and 'Proposal accepted' in page
