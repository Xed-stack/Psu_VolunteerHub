"""A 2026 reporting cycle for local installations.

Running this on an empty database builds reference catalogues, staff and
volunteer accounts, the released annual call with campus commitments, verified
proposal units, endorsed campus masterlists with institutional approval
records, published activities with attendance and evidence, quarterly campus
reports, a university consolidation, OVPREI submission and receipts, reporting
deadlines and campus AOP commitments.

The records use the same references, statuses and services as normal use, so
every workspace reads real data. The seeder refuses any database that already
holds hub reporting records and never runs against production configuration.
"""
import io
import random
import secrets
from datetime import date, datetime, time, timedelta
from pathlib import Path

from flask import current_app
from sqlalchemy import select

from app.models import db
from app.models.annual_plan import (AnnualActivityMapping, AnnualGoalProposal,
                                    AnnualIndicator, AnnualPlan, AnnualTarget)
from app.models.event import (Attendance, Campus, Event, EventAnnouncement,
                              ExternalParticipant, HistoricalActivity, Milestone, Registration)
from app.models.notification import Notification
from app.models.simple_hub import (ActivityEvidenceDecision, ApprovalRecord, CallMemorandum,
                                   ConsolidatedReport, DepartmentProposal, EvidenceTemplate,
                                   HubActivityCategory, HubActivityLink, HubReport,
                                   HubReportItem, ImplementingUnit, OvpreiReceipt,
                                   ProposalCall, ProposalMasterlist,
                                   ProposalMasterlistItem, ReportingDeadline)
from app.models.user import Interest, Skill, User, VolunteerProfile
from app.models.workspace import FormDraft, PartnerAgency, PartnerAgreement
from app.services import hub_categories, hub_reports, hub_tracking

YEAR = 2026
PASSWORD = 'password'
DIRECTOR = ('Ma. Teresa R. Fernandez', 'director@psu.edu', 'female')
LINGAYEN_COORDINATOR = ('Rowena B. Aquino', 'coordinator@psu.edu', 'female')
STUDENT = ('Mark Angelo D. Soriano', 'student@psu.edu', 'male')
OTHER_COORDINATORS = {
    'Alaminos': ('Cristina L. Bautista', 'extension.alaminos@psu.edu', 'female'),
    'Asingan': ('Fernando M. Valdez', 'extension.asingan@psu.edu', 'male'),
    'Bayambang': ('Lorna P. Manalo', 'extension.bayambang@psu.edu', 'female'),
    'Binmaley': ('Ariel S. Fernandez', 'extension.binmaley@psu.edu', 'male'),
    'Infanta': ('Maribel C. Dela Cruz', 'extension.infanta@psu.edu', 'female'),
    'San Carlos': ('Jonathan R. Padilla', 'extension.sancarlos@psu.edu', 'male'),
    'Santa Maria': ('Grace E. Villanueva', 'extension.santamaria@psu.edu', 'female'),
    'Urdaneta': ('Rodel B. Aquino', 'extension.urdaneta@psu.edu', 'male'),
}
COMMITMENTS = {
    'Lingayen': 10, 'Urdaneta': 10, 'Bayambang': 9, 'San Carlos': 9,
    'Alaminos': 8, 'Binmaley': 8, 'Infanta': 8, 'Santa Maria': 8,
    'Asingan': 8,
}
ENDORSED_MASTERLISTS = ('Lingayen', 'Bayambang', 'Urdaneta')
PROGRAMS = (
    ('Community Reading Partners', 'Education & Literacy', ('69-2',), 18),
    ('Coastal Habitat Cleanup', 'Environment', ('82-1',), 20),
    ('Community Wellness Outreach', 'Health & Wellness', ('69-1', '82-3'), 16),
    ('Digital Literacy Workshop', 'Technology & Digital', ('69-2',), 15),
    ('Community Garden Project', 'Community Development', ('82-2',), 22),
    ('Disaster Preparedness Workshop', 'Disaster Response', ('82-2',), 24),
    ('Local Heritage Learning Day', 'Arts & Culture', ('69-2', '69-3'), 14),
    ('Youth Sports and Wellness', 'Sports & Recreation', ('69-1', '82-3'), 26),
    ('Riverbank Restoration', 'Environment', ('82-1',), 21),
    ('Numeracy Mentoring Circle', 'Education & Literacy', ('69-2',), 17),
)
VOLUNTEER_FIRST = ('Andrea', 'Miguel', 'Camille', 'Paolo', 'Nicole', 'Rafael',
                   'Bianca', 'Gabriel', 'Sofia', 'Adrian', 'Isabel', 'Marco',
                   'Alyssa', 'Daniel', 'Patricia', 'Luis', 'Ana', 'Jose',
                   'Karla', 'Ramon', 'Erika', 'Noel', 'Tricia', 'Jomar')
VOLUNTEER_LAST = ('Reyes', 'Santos', 'Cruz', 'Garcia', 'Mendoza', 'Ramos', 'Torres',
                  'Flores', 'Rivera', 'Aquino', 'Castillo', 'Navarro', 'Villanueva',
                  'Bautista', 'Dela Cruz', 'Gonzales', 'Fernandez', 'Lopez', 'Perez',
                  'Santiago', 'Domingo', 'Valdez', 'Aguilar', 'Mercado', 'Rosales')
PROPOSAL_TITLES = (
    'Barangay Literacy Support Program',
    'Community Health and Nutrition Caravan',
    'Coastal and River Clean-Up Drive',
    'Digital Skills for Senior Citizens',
    'School Learning Recovery Assistance',
    'Urban Gardening and Food Security Project',
    'Disaster Preparedness Orientation Series',
    'Youth Leadership and Sports Clinic',
    'Heritage and Culture Documentation Project',
    "Women's Livelihood Skills Training",
)
EXTERNAL_NAMES = ('Alexis Marie Ramos', 'Benjie Dela Fuente', 'Carla Mendoza',
                  'Dennis Salazar', 'Elena Bautista', 'Ferdinand Lim',
                  'Gina Tolentino', 'Hector Villamor', 'Irene Pascual',
                  'Julius Marquez')


class SeedRefused(Exception):
    """Raised when the target database must not receive this dataset."""


def _pdf(title, lines):
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    stream = io.BytesIO()
    page = canvas.Canvas(stream, pagesize=letter)
    page.setTitle(title)
    page.setFont('Helvetica-Bold', 13)
    page.drawString(48, 742, 'Pangasinan State University')
    page.setFont('Helvetica', 11)
    page.drawString(48, 724, 'Extension Services Office')
    page.setFont('Helvetica-Bold', 12)
    y = 690
    for index, line in enumerate([title, *lines]):
        page.setFont('Helvetica-Bold' if index == 0 else 'Helvetica', 11)
        page.drawString(48, y, str(line)[:96])
        y -= 20
    page.showPage()
    page.save()
    return stream.getvalue()


def _store(title, lines, folder):
    target = Path(current_app.config['PRIVATE_UPLOAD_FOLDER']) / folder
    target.mkdir(parents=True, exist_ok=True)
    name = secrets.token_hex(16) + '.pdf'
    (target / name).write_bytes(_pdf(title, lines))
    return {'path': name, 'name': title + '.pdf'}


def _target(database):
    if not database:
        raise SeedRefused('Pass --database with the configured database name.')
    bound = db.engine.url.database
    if not bound:
        raise SeedRefused('The configured database has no name.')
    if db.engine.dialect.name == 'sqlite':
        configured = Path(str(bound)).resolve()
        supplied = Path(str(database)).resolve()
        if configured != supplied:
            raise SeedRefused('The path does not match the configured SQLite database.')
        return configured
    if str(database) != str(bound):
        raise SeedRefused('The database name does not match the configured target.')
    if db.engine.dialect.name not in ('mysql', 'mariadb'):
        raise SeedRefused('Use a SQLite or MySQL database.')
    return str(bound)


def _existing(*models):
    for model in models:
        if db.session.scalar(select(db.func.count()).select_from(model)):
            return True
    return False


def _account(name, email, role, campus, sex, skill_names, interest_names, created):
    user = User.query.filter_by(email=email).first()
    if user is not None:
        # Keep seeded accounts aligned with the 2026 dataset even when the app's
        # first-run seeder created them first (e.g. missing sex / profile).
        if sex and not user.sex:
            user.sex = sex
        if campus is not None and not user.campus_id:
            user.campus_id = campus.id
        if role == 'volunteer' and user.profile is None:
            user.profile = VolunteerProfile()
            db.session.flush()
        return user
    user = User(name=name, email=email, role=role, campus=campus, sex=sex,
                id_number=None, volunteer_type='staff' if role != 'volunteer' else 'student',
                college_affiliation=None, created_at=created,
                first_use_guide_dismissed_at=created + timedelta(days=2))
    user.set_password(PASSWORD)
    db.session.add(user)
    if role == 'volunteer':
        user.profile = VolunteerProfile()
        if interest_names:
            user.interests = Interest.query.filter(Interest.name.in_(interest_names)).all()
        if skill_names:
            user.skills = Skill.query.filter(Skill.name.in_(skill_names)).all()
    db.session.flush()
    return user


SAMPLE_TITLES = (
    'Youth Coding Mentor', 'Green Campus Initiative', 'Community Food Drive',
    'Rural Literacy Program', 'Disaster Response Training',
    'Community IT Support Workshop', 'Coastal Cleanup Drive',
    'Community Wellness Fair', 'Sustainable Farming Demo')


def seed_year_2026(database):
    year = YEAR
    if current_app.config.get('APP_ENV') == 'production':
        raise SeedRefused('Refusing to write seeded records to production configuration.')
    _target(database)

    from app import _seed_interests_skills, _seed_sdgs
    from app.campuses import campus_affiliations, seed_catalogue

    db.create_all()
    if _existing(CallMemorandum, HubReport):
        raise SeedRefused('Hub reporting records already exist. Use a new database file.')
    # First-run sample events are inserted by the app before this command runs;
    # they carry no activity link and would read as unfinished records.
    for event in Event.query.filter(Event.title.in_(SAMPLE_TITLES)).all():
        if not HubActivityLink.query.filter_by(event_id=event.id).first():
            db.session.delete(event)
    db.session.flush()
    seed_catalogue(commit=False)
    _seed_interests_skills(current_app, commit=False)
    _seed_sdgs(current_app, commit=False)
    campuses = Campus.query.order_by(Campus.name).all()
    if len(campuses) < 9:
        raise SeedRefused('The nine official campuses could not be prepared.')
    by_name = {campus.name: campus for campus in campuses}
    skills = {row.name: row for row in Skill.query.all()}
    interests = {row.name: row for row in Interest.query.all()}
    rng = random.Random(year * 10000 + 112)
    joined = datetime(year, 1, 5, 9, 0)

    director = _account(DIRECTOR[0], DIRECTOR[1], 'director', by_name['Lingayen'],
                        DIRECTOR[2], None, None, joined)
    if director.campus_id != by_name['Lingayen'].id:
        director.campus_id = by_name['Lingayen'].id
    coordinators = {}
    for campus in campuses:
        name, email, sex = (LINGAYEN_COORDINATOR if campus.name == 'Lingayen'
                            else OTHER_COORDINATORS[campus.name])
        coordinators[campus.name] = _account(name, email, 'coordinator', campus, sex,
                                             None, None, joined)

    # Ten volunteers per campus keep rosters and attendance distinct per activity.
    volunteers = {campus.name: [] for campus in campuses}
    student_campus = by_name['Lingayen']
    student = _account(STUDENT[0], STUDENT[1], 'volunteer', student_campus, STUDENT[2],
                       ['Communication/Public Speaking'], ['Education & Literacy'], joined)
    volunteers[student.campus.name].append(student)
    for index in range(90):
        campus = campuses[index % len(campuses)]
        if campus.id == student.campus_id and index < len(campuses):
            continue
        first = VOLUNTEER_FIRST[index % len(VOLUNTEER_FIRST)]
        last = VOLUNTEER_LAST[(index * 7) % len(VOLUNTEER_LAST)]
        email = f'{first.lower()}.{last.lower().replace(" ", "")}@psu.edu.ph'
        serial = 1
        candidate = email
        while User.query.filter_by(email=candidate).first():
            serial += 1
            candidate = email.replace('@', f'{serial}@')
        category = PROGRAMS[index % len(PROGRAMS)][1]
        user = _account(f'{first} {last[0]}. {last}', candidate, 'volunteer', campus,
                        ('female', 'male', 'prefer_not_to_say')[index % 3],
                        None, [category], joined + timedelta(days=index % 20))
        volunteers[campus.name].append(user)

    external = []
    for index in range(36):
        person = ExternalParticipant.query.filter_by(
            id_number=f'EXT-{year}-{index + 1:03d}').first()
        if person is None:
            person = ExternalParticipant(
                id_number=f'EXT-{year}-{index + 1:03d}',
                name=EXTERNAL_NAMES[index % len(EXTERNAL_NAMES)],
                email=f'community.partner.{index + 1}@gmail.com',
                sex=('female', 'male', None)[index % 3], created_at=joined)
            db.session.add(person)
            db.session.flush()
        external.append(person)

    # Annual call and campus submission periods.
    planning_document = _store(f'PSU Extension Agenda {year}-{year + 4}',
                              [f'Extension Agenda reference: EA-{year}-{year + 4}',
                               f'Planning years: {year}-{year + 4}',
                               'Verified against the released annual call.'],
                              'proposals')
    memo = CallMemorandum(
        reference=hub_tracking.next_reference(CallMemorandum, 'MEM', year),
        version=1, year=year, title=f'{year} Annual Extension and Volunteerism Call',
        target_campuses=[campus.id for campus in campuses], status='released',
        released_at=datetime(year, 1, 12, 10, 0), released_by_id=director.id,
        created_at=datetime(year, 1, 9, 9, 0),
        university_target=sum(COMMITMENTS.values()), planning_verified=True,
        planning_reference_id=f'EA-{year}-{year + 4}',
        planning_reference_document=planning_document,
        planning_reference={'title': f'PSU Extension Agenda {year}-{year + 4}',
                            'identifier': f'EA-{year}-{year + 4}',
                            'year': year},
        priority_summary=('Community learning recovery, health and nutrition, '
                          'environmental stewardship and digital inclusion.'),
        document=_store(f'{year} Annual Extension and Volunteerism Call',
                        [f'Released 12 January {year}',
                         'University activity target: ' + str(sum(COMMITMENTS.values())),
                         f'Submission of campus masterlists: on or before 31 March {year}'],
                        'proposals'))
    db.session.add(memo)
    db.session.flush()
    hub_tracking.record_action(memo.reference, 1, 'released', 'Released annual call',
                               actor_id=director.id, actor_label=director.name)

    calls = {}
    for offset, campus in enumerate(campuses):
        call = ProposalCall(
            reference=hub_tracking.next_reference(ProposalCall, 'CALL', year),
            version=1, year=year, memorandum_id=memo.id, campus_id=campus.id,
            opens_at=datetime(year, 1, 15, 8, 0),
            deadline_at=datetime(year, 3, 31, 17, 0),
            is_open=False, created_by_id=coordinators[campus.name].id,
            created_at=datetime(year, 1, 14, 9, 0),
            public_token=secrets.token_urlsafe(24), received_memorandum=True,
            campus_memorandum={'reference': memo.reference,
                               'received_at': f'{year}-01-14'},
            campus_commitment=COMMITMENTS[campus.name],
            commitment_submitted_at=datetime(year, 2, 10 + offset, 14, 0))
        db.session.add(call)
        db.session.flush()
        hub_tracking.record_action(call.reference, 1, 'closed',
                                   'Submission period closed',
                                   actor_id=coordinators[campus.name].id,
                                   actor_label=coordinators[campus.name].name)
        calls[campus.name] = call

    db.session.add(ReportingDeadline(
        campus_id=None, year=year, quarter=None,
        endorsement_due=datetime(year + 1, 1, 15),
        submission_due=datetime(year + 1, 1, 30),
        reference=f'OVPREI Memorandum Circular No. 03, s. {year}'))
    for quarter in (1, 2, 3, 4):
        month = 3 * quarter
        db.session.add(ReportingDeadline(
            campus_id=None, year=year, quarter=quarter,
            endorsement_due=datetime(year, month, 15),
            submission_due=datetime(year, month, 28),
            reference=f'OVPREI Memorandum Circular No. 03, s. {year}'))

    # Verified implementing units and the proposal pipeline.
    units = {}
    for campus in campuses:
        college_name = campus_affiliations(campus)[0]
        unit = ImplementingUnit(campus_id=campus.id, kind='college', name=college_name,
                                is_verified=True, source='Verified campus directory',
                                created_by_id=coordinators[campus.name].id,
                                created_at=datetime(year, 1, 16, 9, 0))
        db.session.add(unit)
        db.session.flush()
        units[campus.name] = unit

    proposals = {}
    sequence = 0
    for campus in campuses:
        made = []
        for state, title_index in (('confirmed', 0), ('accepted', 1), ('submitted', 2)):
            sequence += 1
            title = PROPOSAL_TITLES[(title_index + campuses.index(campus)) % len(PROPOSAL_TITLES)]
            body = _store(f'{title} — {campus.name}',
                          ['Implementing unit: ' + units[campus.name].name,
                           f'Annual cycle: {year}',
                           'Proposed implementation: ' + campus.name + ' service area'],
                          'proposals')
            proposal = DepartmentProposal(
                reference=hub_tracking.next_reference(DepartmentProposal, 'DP', year),
                version=1, call_id=calls[campus.name].id, campus_id=campus.id,
                department_name=units[campus.name].name,
                proponent=coordinators[campus.name].name,
                contact='Extension Services Office',
                email=coordinators[campus.name].email,
                document=body, title=title,
                planning_alignment=f'PSU Extension Agenda {year}-{year + 4}: community learning and stewardship',
                college=units[campus.name].name, unit_id=units[campus.name].id,
                unit_verified=state != 'submitted', status=state,
                submitted_at=datetime(year, 2, 2 + sequence % 20, 10, 30),
                receipt_token=secrets.token_urlsafe(24),
                decision_note=('Verified against the annual call.' if state != 'submitted' else None),
                review_findings=({'campus_owned': True, 'complete': True, 'aligned': True,
                                  'notes': 'Unit and completeness verified.'}
                                 if state != 'submitted' else None),
                decided_by_id=(coordinators[campus.name].id if state != 'submitted' else None),
                decided_at=(datetime(year, 2, 24, 11, 0) if state != 'submitted' else None))
            db.session.add(proposal)
            db.session.flush()
            hub_tracking.record_action(proposal.reference, 1, 'submitted',
                                       'Submitted by implementing unit',
                                       actor_id=coordinators[campus.name].id,
                                       actor_label=proposal.proponent)
            if state != 'submitted':
                hub_tracking.record_action(proposal.reference, 1, state,
                                           'Accepted for consolidation',
                                           actor_id=coordinators[campus.name].id,
                                           actor_label=coordinators[campus.name].name)
            made.append(proposal)
        proposals[campus.name] = made

    # A returned revision and a rejected submission keep the review queue realistic.
    returned = proposals['Asingan'][2]
    returned.status = 'returned'
    returned.return_deadline = datetime(year, 3, 20, 17, 0)
    returned.requires_new_pdf = True
    returned.decision_note = 'Attach the corrected budget annex and resubmit.'
    returned.decided_by_id = coordinators['Asingan'].id
    returned.decided_at = datetime(year, 3, 6, 10, 0)
    hub_tracking.record_action(returned.reference, 1, 'returned',
                               'Returned for correction',
                               reason=returned.decision_note,
                               actor_id=coordinators['Asingan'].id,
                               actor_label=coordinators['Asingan'].name)
    rejected = proposals['Alaminos'][2]
    rejected.status = 'rejected'
    rejected.rejection_reason = f'The proposed activities fall outside the {year} call priorities.'
    rejected.decided_by_id = coordinators['Alaminos'].id
    rejected.decided_at = datetime(year, 3, 6, 11, 0)
    hub_tracking.record_action(rejected.reference, 1, 'rejected',
                               'Rejected as outside the annual call',
                               reason=rejected.rejection_reason,
                               actor_id=coordinators['Alaminos'].id,
                               actor_label=coordinators['Alaminos'].name)

    for campus in campuses:
        items = [row for row in proposals[campus.name] if row.status in ('accepted', 'confirmed')]
        masterlist = ProposalMasterlist(
            reference=hub_tracking.next_reference(ProposalMasterlist, 'ML', year),
            version=1, call_id=calls[campus.name].id, campus_id=campus.id,
            status='draft', created_at=datetime(year, 3, 10, 9, 0))
        db.session.add(masterlist)
        db.session.flush()
        for proposal in items:
            db.session.add(ProposalMasterlistItem(
                masterlist_id=masterlist.id, proposal_id=proposal.id,
                proposal_version=proposal.version))
        hub_tracking.record_action(masterlist.reference, 1, 'draft',
                                   'Prepared campus masterlist',
                                   actor_id=coordinators[campus.name].id,
                                   actor_label=coordinators[campus.name].name)
        if campus.name in ENDORSED_MASTERLISTS:
            masterlist.status = 'endorsed'
            masterlist.endorsed_at = datetime(year, 3, 24 + campuses.index(campus) % 5, 15, 0)
            masterlist.endorsed_by_id = coordinators[campus.name].id
            hub_tracking.record_action(masterlist.reference, 1, 'endorsed',
                                       'Endorsed campus masterlist',
                                       actor_id=coordinators[campus.name].id,
                                       actor_label=coordinators[campus.name].name)
            if campus.name == 'Lingayen':
                masterlist.status = 'confirmed'
                masterlist.confirmed_at = datetime(year, 4, 8, 10, 0)
                masterlist.confirmed_by_id = director.id
                masterlist.confirmation_reference = f'BOR Res. No. {year}-118'
                hub_tracking.record_action(masterlist.reference, 1, 'confirmed',
                                           'Recorded institutional approval',
                                           actor_id=director.id,
                                           actor_label=director.name)
            for offset, proposal in enumerate(items):
                if campus.name == 'Urdaneta' and proposal.status == 'accepted':
                    # Preserve one outstanding authorization for Director review.
                    continue
                record_document = _store(
                    f'Institutional Approval — {campus.name} {year} Masterlist',
                    ['Approving authority: Board of Regents',
                     'Decision: Approved',
                     f'Covered revisions: {len(items)} proposal(s)'],
                    'proposals')
                db.session.add(ApprovalRecord(
                    masterlist_id=masterlist.id, proposal_id=proposal.id,
                    approval_identifier=f'BOR Res. No. {year}-{118 + campuses.index(campus) * 2 + offset}',
                    approving_authority='Board of Regents',
                    decision_date=date(year, 4, 8),
                    covered_revision=proposal.version,
                    document=record_document, recorded_by_id=director.id,
                    created_at=datetime(year, 4, 8, 11, 0)))

    # Partner agencies and agreements support the Partners workspace.
    for index, campus in enumerate(campuses):
        agency = PartnerAgency(campus_id=campus.id,
                               name=f'Municipal Government of {campus.name}',
                               contact_name=f'{campus.name} Community Affairs Office',
                               email=f'communityaffairs.{campus.code.lower()}@gmail.com')
        db.session.add(agency)
        db.session.flush()
        db.session.add(PartnerAgreement(
            agency_id=agency.id, reference=f'MOA-{year}-{index + 1:03d}',
            valid_from=date(year, 1, 1),
            valid_until=date(year, 11, 30) if index in (3, 7) else date(year + 1, 12, 31),
            document=_store(f'Memorandum of Agreement — {agency.name}',
                            ['Parties: Pangasinan State University and ' + agency.name,
                             f'Validity: {year} community extension partnership'],
                            'agreements')))

    # Published activities, rosters, attendance and evidence.
    events = {}
    quarter_plan = {1: (2, 3), 2: (4, 5, 6), 3: (7, 8, 9), 4: (10, 11)}
    for campus_index, campus in enumerate(campuses):
        campus_events = []
        confirmed = proposals[campus.name][0]
        program_offset = campus_index * 2
        for quarter in (1, 2, 3, 4):
            months = quarter_plan[quarter]
            if quarter in (2, 3) and rng.random() < .35:
                months = tuple(sorted(rng.sample(months, 2)))
            for slot, month in enumerate(months):
                title, category, codes, capacity = PROGRAMS[(program_offset + month) % len(PROGRAMS)]
                day = 5 + slot * 8 + rng.randint(0, 5)
                start = datetime(year, month, day, 8 + slot % 2, 0)
                event = Event(
                    title=f'{title} — {campus.name}',
                    description=(f'{campus.name} volunteers and community partners deliver '
                                 f'{title.lower()} through a short orientation, guided '
                                 'small-group work and a closing review with the barangay '
                                 'counterpart. Participants are advised to arrive fifteen '
                                 'minutes before the scheduled start.'),
                    date=start, end_date=start + timedelta(hours=4),
                    cancellation_deadline=start - timedelta(days=1),
                    category=category, location=f'{campus.name} community partner site',
                    slots=capacity + 10, target_participants=capacity,
                    lifecycle_status='approved', campus_id=campus.id,
                    created_by_id=coordinators[campus.name].id,
                    conducting_department=units[campus.name].name,
                    participant_type='Students, faculty, staff, and community participants',
                    audience={},
                    participation_agreement_text=('Participants follow the activity safety '
                                                  'briefing and respect community privacy.'),
                    participation_agreement_version=f'{year}.1')
                db.session.add(event)
                db.session.flush()
                hub_categories.set_categories(event.id, codes)
                link = HubActivityLink(
                    reference=hub_tracking.next_reference(HubActivityLink, 'ACT', year),
                    event_id=event.id, proposal_id=confirmed.id,
                    proposal_version=confirmed.version, campus_id=campus.id,
                    campus=campus.name, unit=units[campus.name].name,
                    unit_id=units[campus.name].id, annual_cycle=year,
                    planning_alignment=confirmed.planning_alignment,
                    presidential_approval_reference=f'BOR Res. No. {year}-118',
                    presidential_approval_date=date(year, 4, 8),
                    endorsement_reference=f'ML-{year}-endorsed',
                    report_deadline_days=5,
                    report_deadline_note='Five working days after activity completion',
                    created_at=start - timedelta(days=30))
                db.session.add(link)
                db.session.flush()
                campus_events.append(event)

                roster = list(volunteers[campus.name])
                rng.shuffle(roster)
                if campus.id == student.campus_id and quarter == 3 and slot == 0:
                    roster.remove(student)
                    roster.insert(0, student)
                count = rng.randint(5, len(roster))
                people = [(user, None) for user in roster[:count]]
                people += [(None, external[(campus_index + slot) % len(external)])]
                for seat, (user, person) in enumerate(people):
                    registered = start - timedelta(days=6 + seat % 10)
                    registration = Registration(
                        event=event, user=user, external_participant=person,
                        status='confirmed', registered_at=registered,
                        policy_accepted_at=registered, policy_version=f'{year}.1',
                        external_privacy_accepted_at=registered if person else None,
                        external_privacy_version=f'{year}.1' if person else None)
                    db.session.add(registration)
                    db.session.flush()
                    attendance = rng.choices(('present', 'absent', 'excused'), weights=(82, 11, 7))[0]
                    if user == student and quarter == 3 and slot == 0:
                        attendance = 'present'
                    db.session.add(Attendance(registration=registration, event=event,
                                              user_id=user.id if user else None,
                                              status=attendance))
                    if attendance == 'present':
                        registration.status = 'completed'
                evidence_name = f'Accomplishment and documentation — {title}'
                stored_evidence = _store(
                    evidence_name,
                    [f'Activity: {event.title}', f'Schedule: {start:%d %B %Y}',
                     'Attendance sheet, photo documentation and partner acknowledgment attached.'],
                    'evidence')
                milestone = Milestone(
                    event=event, filename=f'{link.reference}-completion-report.pdf',
                    upload_path='evidence/' + stored_evidence['path'],
                    category='terminal_report',
                    uploaded_by_id=coordinators[campus.name].id,
                    uploaded_at=start + timedelta(days=2))
                db.session.add(milestone)
                db.session.flush()
                db.session.add(ActivityEvidenceDecision(
                    activity_id=event.id, kind='terminal_report', status='required',
                    document={'name': milestone.filename, 'milestone_id': milestone.id},
                    decided_by_id=coordinators[campus.name].id))
        events[campus.name] = campus_events

    # Upcoming December activities keep the public and activity boards populated.
    upcoming = []
    for index, campus in enumerate(campuses):
        title, category, codes, capacity = PROGRAMS[(index + 3) % len(PROGRAMS)]
        start = datetime(year, 12, 19 if campus.id == student.campus_id else 3 + index * 2, 8, 0)
        event = Event(title=f'{title} — {campus.name}',
                      description=(f'Upcoming {campus.name} activity with community partners. '
                                   'Registration is open to students, faculty, staff and '
                                   'external volunteers.'),
                      date=start, end_date=start + timedelta(hours=4),
                      cancellation_deadline=start - timedelta(days=1),
                      category=category, location=f'{campus.name} community partner site',
                      slots=capacity, target_participants=capacity,
                      lifecycle_status='approved', campus_id=campus.id,
                      created_by_id=coordinators[campus.name].id,
                      conducting_department=units[campus.name].name,
                      participant_type='Students, faculty, staff, and community participants',
                      audience={},
                      participation_agreement_text='Follow the safety briefing and site instructions.',
                      participation_agreement_version=f'{year}.1')
        db.session.add(event)
        db.session.flush()
        hub_categories.set_categories(event.id, codes)
        db.session.add(HubActivityLink(
            reference=hub_tracking.next_reference(HubActivityLink, 'ACT', year),
            event_id=event.id, proposal_id=proposals[campus.name][0].id,
            proposal_version=1, campus_id=campus.id, campus=campus.name,
            unit=units[campus.name].name, unit_id=units[campus.name].id,
            annual_cycle=year, planning_alignment=proposals[campus.name][0].planning_alignment,
            endorsement_reference=f'ML-{year}-endorsed', report_deadline_days=5,
            created_at=datetime(year, 10, 20, 9, 0)))
        for seat, user in enumerate(volunteers[campus.name][:8]):
            db.session.add(Registration(event=event, user=user, status='confirmed',
                                        registered_at=datetime(year, 11, 20 + seat % 5, 9, 0),
                                        policy_accepted_at=datetime(year, 11, 20 + seat % 5, 9, 0),
                                        policy_version=f'{year}.1'))
        upcoming.append(event)

    _seed_open_opportunity(student, coordinators[student.campus.name],
                           proposals[student.campus.name][0])
    _seed_demo_workspaces(year, campuses, coordinators, volunteers, proposals, events, upcoming)

    # Keep completed reports for the full year and separate live follow-up work.
    reports = {}
    for campus_index, campus in enumerate(campuses):
        campus_reports = {}
        coordinator = coordinators[campus.name]
        for quarter in (1, 2, 3, 4):
            included = [event for event in events[campus.name]
                        if (event.date.month - 1) // 3 + 1 == quarter]
            if not included:
                continue
            report = HubReport(
                reference=hub_tracking.next_reference(HubReport, f'QR-Q{quarter}', year),
                version=1, scope='quarterly',
                title=f'{year} Q{quarter} campus accomplishments',
                campus_id=campus.id, year=year, quarter=quarter, status='draft',
                activity_ids=[event.id for event in included],
                created_at=(datetime(year, 11, 24, 10) if quarter == 4
                            else datetime(year, 3 * quarter, 25 + campus_index % 5, 10)),
                expected={'beneficiaries': 'Community residents in the partner barangays',
                          'volunteers': str(12 + campus_index),
                          'services': 'Community learning and stewardship sessions',
                          'outcomes': 'Participants report practical skills gained'},
                actual={'beneficiaries': 'Barangay households reached through the sessions',
                        'beneficiary_groups': 'Students, out-of-school youth, senior citizens',
                        'reported_volunteers': str(14 + campus_index),
                        'services': 'Reading support, clean-up and health orientation',
                        'outcomes': 'Improved participation in follow-up sessions',
                        'challenges': 'Weather interruptions during outdoor activities',
                        'recommendations': 'Schedule outdoor activities earlier in the day',
                        'survey_summary': 'Participants rated the sessions useful',
                        'documented_hours': str(4 + quarter % 2)},
                beneficiary_basis='Beneficiary encounters counted from registered participants',
                reporting_deadline_reference=f'OVPREI Memorandum Circular No. 03, s. {year}')
            db.session.add(report)
            db.session.flush()
            for event in included:
                codes = hub_categories.codes_for(event.id)
                item = HubReportItem(
                    report_id=report.id, activity_id=event.id,
                    category=event.category or 'General',
                    conducted=True, participated=True,
                    category_codes=[dict(group=code.split('-', 1)[0], code=code,
                                         label=hub_categories.LABELS[code]) for code in codes],
                    evidence_versions={'terminal_report': {'name': 'completion-report.pdf',
                                                           'version': 1}},
                    beneficiary_encounters=max(1, round(event.target_participants * rng.uniform(.6, 1.4))),
                    distinct_person_supported=False)
                db.session.add(item)
            form_document = _store(f'Moving Up documents — {campus.name} Q{quarter}',
                                   ['Outreach and Volunteer Evaluation',
                                    'Extension Terminal Report',
                                    'Photo documentation and attendance sheets'],
                                   'proposals')
            report.form_statuses = {
                'proposal': {'status': 'required', 'reason': 'Approved proposal for the activity',
                             'document': form_document},
                'post_evaluation': {'status': 'required',
                                    'reason': 'Post-activity evaluation is recorded',
                                    'document': form_document},
                'impact_analysis': {'status': 'not_applicable',
                                    'reason': 'No impact analysis is required for this activity type'},
                'terminal_report': {'status': 'required',
                                    'reason': 'Terminal report is the primary accomplishment record',
                                    'document': form_document},
                'client_survey': {'status': 'not_applicable',
                                  'reason': 'No external client engagement requires this survey'},
            }
            report.endorsed_at = (datetime(year, 11, 25 + campus_index % 2, 15) if quarter == 4
                                  else (datetime(year, 3 * quarter, 28, 15)
                                        + timedelta(days=14 + campus_index % 5)))
            report.endorsed_by_id = coordinator.id
            report.status = 'submitted'
            report.ovprei_reference = f'OVPREI-ARS-{year}-{report.id:04d}'
            report.ovprei_submitted_at = report.endorsed_at + timedelta(days=2 if quarter == 4 else 5)
            db.session.flush()
            db.session.add(OvpreiReceipt(
                submission_id=report.id,
                reference=f'OVPREI-RCPT-{year}-{report.id:04d}',
                received_at=report.ovprei_submitted_at + timedelta(days=2)))
            _freeze_seed_report(report)
            report.calculation_version = hub_reports.CALCULATION_VERSION
            hub_tracking.record_action(report.reference, 1, 'report_endorsed',
                                       'Endorsed campus quarterly report',
                                       actor_id=coordinator.id,
                                       actor_label=coordinator.name)
            hub_tracking.record_action(report.reference, 1, 'report_submitted',
                                       'Recorded onward submission to OVPREI',
                                       reason=report.ovprei_reference,
                                       actor_id=director.id,
                                       actor_label=director.name)
            campus_reports[quarter] = report
        reports[campus.name] = campus_reports

    for campus in campuses:
        sources = [report for report in reports[campus.name].values()
                   if report.status in ('endorsed', 'submitted')]
        if sources:
            annual = _seed_annual_report(year, campus, sources, coordinators[campus.name])
            if campus.name == 'Lingayen':
                _seed_report_revision(annual, coordinators[campus.name])

    # The completed cycle includes all quarterly packages.
    for quarter in (1, 2, 3, 4):
        sources = [report for campus in campuses if (report := reports[campus.name].get(quarter))
                   and report.status in ('endorsed', 'submitted') and report.frozen]
        if not sources:
            continue
        consolidation = hub_reports.build_consolidation(sources, year, quarter, actor_id=director.id)
        consolidation.status = 'endorsed'
        endorsement = max(report.endorsed_at for report in sources) + timedelta(days=1)
        consolidation.frozen = dict(consolidation.frozen, status='endorsed',
                                    endorsed_at=endorsement.isoformat())
        db.session.flush()
        hub_tracking.record_action(consolidation.reference, 1, 'report_endorsed',
                                   'Endorsed university consolidation',
                                   actor_id=director.id, actor_label=director.name)

    # AOP director goal with campus commitments, mapped to published activities.
    plan = AnnualPlan(source_key=f'aop-{year}', year=year, plan_type='AOP',
                      title=f'{year} Annual Operational Plan',
                      source_document=f'PSU Annual Operational Plan {year}',
                      approval_reference=f'AOP-{year}', approval_date=date(year, 1, 8))
    db.session.add(plan)
    db.session.flush()
    indicator = AnnualIndicator(
        source_key=f'aop-{year}-community', plan_id=plan.id, code=f'AOP-{year}-01',
        program='Extension and Community Engagement',
        name='Community engagement activities delivered',
        definition='Count of completed extension and volunteerism activities.',
        unit='activities', responsible_office='Extension Services Office',
        evidence_basis='activities')
    db.session.add(indicator)
    db.session.flush()
    goal = AnnualTarget(source_key=f'aop-{year}-goal', indicator_id=indicator.id,
                        target_value=sum(COMMITMENTS.values()), workflow_kind='director_goal',
                        start_date=date(year, 1, 1), end_date=date(year, 12, 31),
                        deadline=date(year, 12, 31))
    db.session.add(goal)
    db.session.flush()
    payload = dict(year=year, title=indicator.name, description=indicator.definition,
                   target_value=int(sum(COMMITMENTS.values())),
                   start_date=f'{year}-01-01', end_date=f'{year}-12-31')
    db.session.add(AnnualGoalProposal(
        workflow_kind='director_goal', proposed_by_id=director.id,
        published_target_id=goal.id, payload=payload, status='published',
        history=[dict(action='published', actor=director.id,
                      at=f'{year}-01-08T09:00:00', payload=payload)]))
    for campus in campuses:
        coordinator = coordinators[campus.name]
        commitment = COMMITMENTS[campus.name]
        child = AnnualTarget(
            source_key=f'aop-{year}-{campus.id}', indicator_id=indicator.id,
            campus_id=campus.id, director_target_id=goal.id,
            workflow_kind='campus_commitment', target_value=commitment,
            start_date=date(year, 1, 1), end_date=date(year, 12, 31),
            deadline=date(year, 12, 31))
        db.session.add(child)
        db.session.flush()
        campus_payload = dict(target_value=commitment,
                              note='Campus commitment submitted after the annual call.')
        db.session.add(AnnualGoalProposal(
            workflow_kind='campus_commitment', director_target_id=goal.id,
            campus_id=campus.id, proposed_by_id=coordinator.id,
            published_target_id=child.id, payload=campus_payload,
            status='submitted',
            history=[dict(action='commitment_submitted', actor=coordinator.id,
                          at=f'{year}-02-12T09:00:00', payload=campus_payload)]))
        for event in events[campus.name]:
            db.session.add(AnnualActivityMapping(target_id=child.id, event_id=event.id))

    # Historical register entries keep the documented-service view populated.
    for campus in campuses:
        for index in range(2):
            db.session.add(HistoricalActivity(
                source_key=f'historical-{year}-{campus.id}-{index}',
                source_document='PSU Extension accomplishment register',
                source_page=campus.id, source_row=index + 1,
                unit_name=campus.name, campus_id=campus.id,
                title=('Community Literacy and Numeracy Program'
                       if index == 0 else 'Coastal and River Stewardship Activity'),
                activity_type='Extension', partners=f'LGU {campus.name}',
                participant_categories='Community participants',
                volunteer_count=32 + campus.id * 3 + index * 6,
                year_conducted=year - 1, imported_by_id=director.id))

    # Notification cards for both offices.
    coordinator = coordinators['Lingayen']
    for title, message, created in (
            ('Quarterly report endorsed', 'Your Q3 campus report is ready for consolidation.',
             datetime(year, 10, 5, 9, 0)),
            ('Masterlist endorsed', 'The Lingayen campus masterlist has been endorsed.',
             datetime(year, 3, 25, 14, 0)),
            ('Activity evidence received', 'Completion documents for the riverbank restoration activity were recorded.',
             datetime(year, 9, 18, 10, 0))):
        db.session.add(Notification(user_id=coordinator.id, title=title, message=message,
                                    notification_type='workflow', created_at=created))
    for title, message, created in (
            ('Campus report endorsed', f'Lingayen endorsed its {year} Q4 campus report.',
             datetime(year, 11, 26, 15, 0)),
            ('Consolidation endorsed', 'The Q4 university consolidation is ready for review.',
             datetime(year, 11, 30, 9, 30))):
        db.session.add(Notification(user_id=director.id, title=title, message=message,
                                    notification_type='workflow', created_at=created))

    db.session.commit()
    return (f'{User.query.count()} accounts, {Event.query.count()} activities, '
            f'{HubReport.query.count()} campus reports, '
            f'{ProposalMasterlist.query.count()} masterlists, '
            f'{DepartmentProposal.query.count()} proposals')


def _seed_open_opportunity(student, coordinator, proposal):
    start = datetime(YEAR, 12, 23, 8)
    event = Event(
        title=f'Community reading circle — {student.campus.name}',
        description='Help small groups with reading practice at the community learning center.',
        date=start, end_date=start + timedelta(hours=3),
        cancellation_deadline=start - timedelta(days=1), slots=20,
        category='Education & Literacy', location='Community learning center',
        campus_id=student.campus_id, lifecycle_status='approved', created_by_id=coordinator.id)
    db.session.add(event)
    db.session.flush()
    hub_categories.set_categories(event.id, ('69-2',))
    db.session.add(HubActivityLink(
        reference=hub_tracking.next_reference(HubActivityLink, 'ACT', YEAR),
        event_id=event.id, campus_id=student.campus_id, campus=student.campus.name,
        proposal_id=proposal.id, proposal_version=proposal.version, annual_cycle=YEAR))


def _seed_demo_workspaces(year, campuses, coordinators, volunteers, proposals, events, upcoming):
    saved_at = datetime(year, 11, 27, 10)
    for kind, label in hub_reports.FORM_LABELS.items():
        if not EvidenceTemplate.query.filter_by(kind=kind).first():
            db.session.add(EvidenceTemplate(
                kind=kind, title=f'{label} working copy',
                document=_store(label, ['Working copy for activity documentation.'], 'proposals')))

    for campus, upcoming_event in zip(campuses, upcoming, strict=True):
        coordinator = coordinators[campus.name]
        proposal = proposals[campus.name][0]
        db.session.add(EventAnnouncement(
            event_id=upcoming_event.id, author_id=coordinator.id, announcement_type='event_update',
            message='Meet at the community partner site 30 minutes before the activity.',
            created_at=datetime(year, 12, 1, 9)))
        student = next((user for user in volunteers[campus.name] if user.email == STUDENT[1]), None)
        if student:
            db.session.add(Notification(
                user_id=student.id, title='Activity meeting point',
                message=f'Check the meeting instructions for {upcoming_event.title}.',
                notification_type='workflow', created_at=datetime(year, 12, 1, 9)))
        if not FormDraft.query.filter_by(user_id=coordinator.id, key='activity:new').first():
            db.session.add(FormDraft(
                user_id=coordinator.id, campus_id=campus.id, key='activity:new',
                payload={'_hub_proposal_id': proposal.id, '_hub_proposal_version': proposal.version,
                         '_hub_campus': campus.name, '_hub_annual_cycle': year,
                         'title': f'Community follow-up workshop — {campus.name}',
                         'description': 'Follow-up to review participant feedback and next steps.',
                         'category': upcoming_event.category},
                updated_at=saved_at))

        example = events[campus.name][-1]
        for kind, reason in (
            ('impact_analysis', 'This activity has no scheduled long-term impact study.'),
            ('client_survey', 'No client survey was required for this activity.'),
        ):
            db.session.add(ActivityEvidenceDecision(
                activity_id=example.id, kind=kind, status='not_applicable',
                reason=reason, decided_by_id=coordinator.id))

        proposal_copy = _store(
            f'Approved activity proposal — {campus.name}',
            [f'Activity: {example.title}', f'Proposal reference: {proposal.reference}'], 'evidence')
        milestone = Milestone(
            event_id=example.id, filename=f'{proposal.reference}-proposal.pdf', category='proposal',
            upload_path='evidence/' + proposal_copy['path'], uploaded_by_id=coordinator.id,
            uploaded_at=example.date - timedelta(days=7))
        db.session.add(milestone)
        db.session.flush()
        db.session.add(ActivityEvidenceDecision(
            activity_id=example.id, kind='proposal', status='required',
            document={'name': milestone.filename, 'milestone_id': milestone.id,
                      'verified_at': saved_at.isoformat(), 'verified_by_id': coordinator.id},
            decided_by_id=coordinator.id))

        if campus.name != 'Lingayen':
            continue
        # Keep this ended activity outside the frozen packages so its outstanding
        # records can be resolved live during the demonstration.
        for month, title in ((9, 'Barangay reading follow-up'), (11, 'Community reading clinic')):
            start = datetime(year, month, 24, 8)
            incomplete = Event(
                title=f'{title} — Lingayen', description='Community reading practice.',
                date=start, end_date=start + timedelta(hours=3), slots=16,
                category='Education & Literacy', location='Lingayen community learning center',
                lifecycle_status='approved', campus_id=campus.id, created_by_id=coordinator.id)
            db.session.add(incomplete)
            db.session.flush()
            db.session.add(HubActivityLink(
                reference=hub_tracking.next_reference(HubActivityLink, 'ACT', year),
                event_id=incomplete.id, campus_id=campus.id, campus=campus.name,
                proposal_id=proposal.id, proposal_version=proposal.version, annual_cycle=year))
            for user, outcome in zip(volunteers[campus.name],
                                     ('present', 'present', 'absent', 'excused') if month == 11 else (None,)):
                registration = Registration(
                    event_id=incomplete.id, user_id=user.id,
                    status='completed' if outcome == 'present' else 'confirmed',
                    registered_at=start - timedelta(days=2))
                db.session.add(registration)
                if outcome:
                    db.session.add(Attendance(registration=registration, event=incomplete,
                                              user_id=user.id, status=outcome))
            db.session.add(ActivityEvidenceDecision(
                activity_id=incomplete.id, kind='terminal_report', status='required',
                decided_by_id=coordinator.id))
            if month == 11:
                file = _store('Community reading clinic activity proposal',
                              [f'Proposal reference: {proposal.reference}', f'Activity: {incomplete.title}'],
                              'evidence')
                milestone = Milestone(
                    event_id=incomplete.id, filename='community-reading-clinic-proposal.pdf',
                    category='proposal', upload_path='evidence/' + file['path'],
                    uploaded_by_id=coordinator.id, uploaded_at=start - timedelta(days=7))
                db.session.add(milestone)
                db.session.flush()
                db.session.add(ActivityEvidenceDecision(
                    activity_id=incomplete.id, kind='proposal', status='required',
                    document={'name': milestone.filename, 'milestone_id': milestone.id},
                    decided_by_id=coordinator.id))


def _seed_annual_report(year, campus, sources, coordinator):
    activity_ids = hub_reports.reusable_activity_ids(sources)
    annual = HubReport(
        reference=hub_tracking.next_reference(HubReport, 'AR', year),
        campus_id=campus.id, year=year, scope='annual', status='draft',
        title=f'{year} annual campus accomplishments', activity_ids=activity_ids,
        created_at=datetime(year, 12, 1, 10))
    db.session.add(annual)
    db.session.flush()
    items = {}
    for source in sources:
        for item in source.items:
            items.setdefault(item.activity_id, item)
    for activity_id in activity_ids:
        item = items[activity_id]
        db.session.add(HubReportItem(
            report_id=annual.id, activity_id=activity_id, category=item.category,
            category_codes=item.category_codes, conducted=item.conducted,
            participated=item.participated, evidence_versions=item.evidence_versions,
            beneficiary_encounters=item.beneficiary_encounters,
            distinct_person_supported=item.distinct_person_supported))
    hub_tracking.record_action(annual.reference, annual.version, 'report_draft',
                               'Prepared annual report from quarterly records', actor_id=coordinator.id)
    annual.status = 'endorsed'
    annual.endorsed_at = annual.created_at
    annual.endorsed_by_id = coordinator.id
    annual.form_statuses = sources[-1].form_statuses
    annual.beneficiary_basis = sources[-1].beneficiary_basis
    annual.calculation_version = hub_reports.CALCULATION_VERSION
    _freeze_seed_report(annual)
    hub_tracking.record_action(annual.reference, annual.version, 'report_endorsed',
                               'Endorsed annual campus report', actor_id=coordinator.id)
    return annual


def _seed_report_revision(previous, coordinator):
    draft = HubReport(
        reference=previous.reference, version=previous.version + 1,
        scope=previous.scope, title=previous.title, campus_id=previous.campus_id,
        year=previous.year, quarter=previous.quarter, status='draft',
        replaces_id=previous.id, supersedes_id=previous.id,
        activity_ids=previous.activity_ids, form_statuses=previous.form_statuses,
        expected=previous.expected, actual=dict(previous.actual or {},
            recommendations='Offer a follow-up reading workshop with the partner school.'),
        exclusions=previous.exclusions, beneficiary_basis=previous.beneficiary_basis,
        reporting_deadline_reference=previous.reporting_deadline_reference,
        created_at=datetime(previous.year, 12, 2, 10))
    db.session.add(draft)
    db.session.flush()
    for item in previous.items:
        db.session.add(HubReportItem(
            report_id=draft.id, activity_id=item.activity_id, category=item.category,
            category_codes=item.category_codes, conducted=item.conducted,
            participated=item.participated, evidence_versions=item.evidence_versions,
            beneficiary_encounters=item.beneficiary_encounters,
            distinct_person_supported=item.distinct_person_supported))
    hub_tracking.record_action(draft.reference, draft.version, 'report_draft',
                               'Prepared a revised annual report', actor_id=coordinator.id)


def _freeze_seed_report(report):
    # Preserve each reported count across quarterly and annual snapshots.
    reported = {item.activity_id: random.Random(f'{report.year}:{item.activity_id}').randint(5, 14)
                for item in report.items}
    report.actual = dict(report.actual or {}, reported_volunteers=sum(reported.values()))
    frozen = hub_reports.build_frozen(report)
    for activity in frozen['activities']:
        activity['reported_volunteers'] = reported[activity['activity_id']]
    report.frozen = frozen


__all__ = ['SeedRefused', 'seed_year_2026']
