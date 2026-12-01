"""Flask CLI commands for importing institutional historical data."""
import csv
from pathlib import Path

import click
from flask import current_app
from flask.cli import with_appcontext
from email_validator import validate_email, EmailNotValidError
from sqlalchemy import inspect
from sqlalchemy.exc import SQLAlchemyError
from datetime import datetime, timedelta

from app.models import db
from app.models.event import (Campus, HistoricalActivity, Event, Registration,
                              Attendance, ExternalParticipant, SdgGoal)
from app.models.user import User


@click.command('init-production')
@click.option('--database', required=True, help='Exact name of the empty database already created by the operator.')
@with_appcontext
def init_production(database):
    """Initialize an EMPTY database with reference data and one administrator."""
    if current_app.config.get('APP_ENV') != 'production':
        raise click.ClickException('Use production configuration: flask --app wsgi:app init-production.')
    if not database or database != db.engine.url.database:
        raise click.ClickException('Database name does not match the configured target; no changes made.')
    inspector = inspect(db.engine)
    if inspector.get_table_names() or inspector.get_view_names():
        raise click.ClickException('Database is not empty. Refusing initialization; use reviewed migrations for existing databases.')
    click.echo(f'Target: {db.engine.url.host or "local"} / {database}')
    click.confirm('Create the schema, reference data, and first Director in this empty database?', abort=True)
    name = click.prompt('Director name').strip()
    email = click.prompt('Director email').strip()
    if not name or len(name) > 100:
        raise click.ClickException('Admin name must contain 1 to 100 characters.')
    try:
        email = validate_email(email, check_deliverability=False).normalized
    except EmailNotValidError:
        raise click.ClickException('Enter a valid administrator email address.') from None
    if len(email) > 120:
        raise click.ClickException('Admin email must be at most 120 characters.')
    password = click.prompt('Admin password (at least 12 characters)', hide_input=True, confirmation_prompt=True)
    if len(password) < 12 or not password.strip():
        raise click.ClickException('Administrator password must contain at least 12 characters.')
    administrator = User(name=name, email=email, role='director')
    administrator.set_password(password)
    # Only run once, offline: MariaDB/MySQL schema DDL cannot be rolled back.
    from app import _seed_campuses, _seed_interests_skills, _seed_sdgs
    try:
        db.create_all()
        _seed_campuses(current_app, commit=False)
        _seed_interests_skills(current_app, commit=False)
        _seed_sdgs(current_app, commit=False)
        db.session.add(administrator)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise click.ClickException('Initialization failed. Schema may remain; inspect it manually before any recovery. No automatic retry or table deletion performed.') from None
    click.echo('Production initialized: reference data and one Director; no demo users or activities.')


def _optional_int(value, field, line_number):
    value = (value or '').strip()
    if not value:
        return None
    try:
        return int(value)
    except ValueError as exc:
        raise click.ClickException(
            f'Invalid {field} on CSV line {line_number}: {value!r}') from exc


@click.command('import-historical-activities')
@click.argument('csv_path', type=click.Path(exists=True, dir_okay=False,
                                             path_type=Path))
@click.option('--dry-run', is_flag=True,
              help='Validate and report changes without committing them.')
@with_appcontext
def import_historical_activities(csv_path, dry_run):
    """Idempotently import aggregate historical activities from CSV."""
    required = {
        'source_key', 'source_document', 'source_page', 'source_row',
        'unit_name', 'title', 'activity_type', 'partners',
        'participant_categories', 'volunteer_count', 'year_conducted',
    }
    from app.campuses import campus_query
    campuses = {c.name.casefold(): c for c in campus_query().all()}
    aliases = {'sta. maria': 'santa maria'}
    created = updated = unchanged = 0

    with csv_path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise click.ClickException(
                f'Missing CSV columns: {", ".join(sorted(missing))}')

        for line_number, row in enumerate(reader, start=2):
            source_key = row['source_key'].strip()
            title = row['title'].strip()
            unit_name = row['unit_name'].strip()
            if not source_key or not title or not unit_name:
                raise click.ClickException(
                    f'CSV line {line_number} requires source_key, unit_name, and title')

            campus_key = unit_name.removesuffix(' Campus').strip().casefold()
            campus = campuses.get(aliases.get(campus_key, campus_key))
            values = {
                'source_document': row['source_document'].strip(),
                'source_page': _optional_int(row['source_page'], 'source_page', line_number),
                'source_row': _optional_int(row['source_row'], 'source_row', line_number),
                'unit_name': unit_name,
                'campus_id': campus.id if campus else None,
                'title': title,
                'activity_type': row['activity_type'].strip() or None,
                'partners': row['partners'].strip() or None,
                'participant_categories': row['participant_categories'].strip() or None,
                'volunteer_count': _optional_int(row['volunteer_count'], 'volunteer_count', line_number),
                'year_conducted': _optional_int(row['year_conducted'], 'year_conducted', line_number),
            }
            item = HistoricalActivity.query.filter_by(source_key=source_key).first()
            if item is None:
                db.session.add(HistoricalActivity(source_key=source_key, **values))
                created += 1
            elif any(getattr(item, key) != value for key, value in values.items()):
                for key, value in values.items():
                    setattr(item, key, value)
                updated += 1
            else:
                unchanged += 1

    if dry_run:
        db.session.rollback()
    else:
        db.session.commit()
    click.echo(
        f'{"Dry run: " if dry_run else ""}{created} created, '
        f'{updated} updated, {unchanged} unchanged.')


@click.command('import-annual-plans')
@click.argument('csv_path', type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option('--dry-run', is_flag=True, help='Validate and report changes without committing them.')
@with_appcontext
def import_annual_plans(csv_path, dry_run):
    """Idempotently import historical AOP definitions and results."""
    from app.annual_import import import_file
    from app.reports import ReportError
    try:
        created, unchanged = import_file(csv_path, dry_run)
    except (ReportError, SQLAlchemyError) as exc:
        db.session.rollback()
        raise click.ClickException(str(exc) if isinstance(exc, ReportError) else 'Import failed; no records committed.') from None
    click.echo(f'{"Dry run: " if dry_run else ""}{created} created, {unchanged} unchanged.')


@click.command('seed-demo-analytics')
@with_appcontext
def seed_demo_analytics():
    """Create idempotent demo registrations and attendance for presentations."""
    prefix = '[Demo Analytics]'
    volunteers = User.query.filter_by(role='volunteer').order_by(User.id).all()
    campuses = Campus.query.order_by(Campus.id).limit(4).all()
    if not volunteers or not campuses:
        raise click.ClickException('Seed campuses and volunteer users first.')

    now = datetime.now()
    definitions = [
        ('Community Food Drive', 'Community', 1, 7, 4),
        ('Green Campus Initiative', 'Environment', 2, 6, 5),
        ('Youth Coding Mentor', 'Technology', 3, 5, 3),
        ('Rural Literacy Program', 'Education', 4, 4, 2),
        ('Coastal Cleanup Drive', 'Environment', 5, 8, 7),
        ('Community Wellness Fair', 'Health', 6, 3, 2),
    ]
    extra_categories = [
        ('Tree Growing Day', 'Environment'),
        ('Reading Buddies', 'Education'),
        ('Digital Skills Clinic', 'Technology'),
        ('Barangay Health Caravan', 'Health'),
        ('Nutrition Pack Distribution', 'Community'),
        ('Riverbank Restoration', 'Environment'),
        ('Math Mentoring Day', 'Education'),
        ('Computer Basics Workshop', 'Technology'),
        ('Wellness Screening', 'Health'),
        ('Relief Goods Packing', 'Community'),
        ('Coastal Habitat Survey', 'Environment'),
        ('Youth Tutoring Circle', 'Education'),
        ('Online Safety Seminar', 'Technology'),
        ('First Aid Orientation', 'Health'),
        ('Community Garden Build', 'Community'),
        ('Mangrove Stewardship', 'Environment'),
        ('Library Learning Lab', 'Education'),
        ('Device Repair Clinic', 'Technology'),
    ]
    definitions.extend(
        (title, category, index + 1, 10 + index * 8,
         3 + (index * 3) % 10)
        for index, (title, category) in enumerate(extra_categories)
    )
    created_events = created_registrations = created_attendance = 0
    created_external = created_external_registrations = 0
    for title, category, campus_offset, days_ago, registration_count in definitions:
        campus = campuses[(campus_offset - 1) % len(campuses)]
        event = Event.query.filter_by(title=f'{prefix} {title}').first()
        if event is None:
            event = Event(
                title=f'{prefix} {title}',
                description='Presentation data for PSU Volunteer Hub analytics.',
                date=now - timedelta(days=days_ago),
                category=category,
                required_skills='Communication, Teamwork',
                slots=max(registration_count, 10),
                campus_id=campus.id)
            db.session.add(event)
            db.session.flush()
            created_events += 1
        sdgs = SdgGoal.query.order_by(SdgGoal.number).all()
        if sdgs:
            event.sdgs = [sdgs[event.id % len(sdgs)], sdgs[(event.id + 4) % len(sdgs)]]
        for index in range(registration_count):
            volunteer = volunteers[index % len(volunteers)]
            registration = Registration.query.filter_by(
                user_id=volunteer.id, event_id=event.id).first()
            if registration is None:
                registration = Registration(
                    user_id=volunteer.id, event_id=event.id, status='confirmed')
                db.session.add(registration)
                db.session.flush()
                created_registrations += 1
            if index < max(1, registration_count - 1):
                attendance = Attendance.query.filter_by(
                    registration_id=registration.id).first()
                if attendance is None:
                    db.session.add(Attendance(
                        registration_id=registration.id,
                        user_id=volunteer.id,
                        event_id=event.id,
                        status='present'))
                    registration.status = 'completed'
                    created_attendance += 1

    external_data = [
        ('DEMO-EXT-001', 'Alex Reyes', 'male'),
        ('DEMO-EXT-002', 'Maria Santos', 'female'),
        ('DEMO-EXT-003', 'Jordan Cruz', 'prefer_not_to_say'),
        ('DEMO-EXT-004', 'Lea Garcia', 'female'),
    ]
    external_participants = []
    for id_number, name, sex in external_data:
        participant = ExternalParticipant.query.filter_by(id_number=id_number).first()
        if participant is None:
            participant = ExternalParticipant(
                id_number=id_number, name=name,
                email=f'{id_number.lower()}@demo.invalid', sex=sex)
            db.session.add(participant)
            db.session.flush()
            created_external += 1
        external_participants.append(participant)

    for index, participant in enumerate(external_participants):
        event = Event.query.filter_by(title=f'{prefix} {definitions[index][0]}').first()
        registration = Registration.query.filter_by(
            external_participant_id=participant.id, event_id=event.id).first()
        if registration is None:
            registration = Registration(
                external_participant_id=participant.id,
                event_id=event.id, status='confirmed')
            db.session.add(registration)
            db.session.flush()
            created_external_registrations += 1
        if index < 3 and not Attendance.query.filter_by(registration_id=registration.id).first():
            db.session.add(Attendance(
                registration_id=registration.id, event_id=event.id,
                status='present' if index != 2 else 'excused'))
            registration.status = 'completed'
            created_attendance += 1
    db.session.commit()
    click.echo(
        f'{created_events} events, {created_registrations} registrations, '
        f'{created_attendance} attendance records, {created_external} external '
        f'participants, and {created_external_registrations} external registrations created.')


@click.command('migrate-proposals')
@click.option('--database', required=True, help='Exact configured database name.')
@click.option('--dry-run', is_flag=True, help='Inspect without changing schema or data.')
@with_appcontext
def migrate_proposals_command(database, dry_run):
    """Add staff proposal storage without changing existing activities."""
    from app.proposal_migration import migrate_proposals
    try:
        plan = migrate_proposals(db.engine, database, dry_run)
    except (ValueError, SQLAlchemyError) as exc:
        raise click.ClickException(str(exc) if isinstance(exc, ValueError) else 'Migration interrupted. Inspect the schema before retrying.') from None
    for statement in plan:
        click.echo(statement)
    click.echo(f'{"Dry run" if dry_run else "Applied"}: {len(plan)} schema changes.')


@click.command('migrate-finding-reviews')
@click.option('--database', required=True, help='Exact configured database name.')
@click.option('--dry-run', is_flag=True, help='Inspect without changing schema or data.')
@with_appcontext
def migrate_finding_reviews_command(database, dry_run):
    from app.finding_review_migration import migrate_finding_reviews
    try:
        changes = migrate_finding_reviews(db.engine, database, dry_run)
    except (ValueError, SQLAlchemyError) as exc:
        raise click.ClickException(str(exc) if isinstance(exc, ValueError) else 'Migration interrupted; inspect the schema before retrying.') from None
    for change in changes:click.echo(change)
    click.echo(f'{"Dry run" if dry_run else "Applied"}: {len(changes)} schema changes.')


@click.command('migrate-external-agency')
@click.option('--database', required=True, help='Exact configured database name.')
@click.option('--dry-run', is_flag=True, help='Inspect without changing schema or data.')
@with_appcontext
def migrate_external_agency_command(database, dry_run):
    """Add agency fields to external roster groups without changing records."""
    from app.external_agency_migration import migrate_external_agency
    try:
        changes = migrate_external_agency(db.engine, database, dry_run)
    except (ValueError, SQLAlchemyError) as exc:
        raise click.ClickException(str(exc) if isinstance(exc, ValueError) else 'Migration interrupted; inspect the schema before retrying.') from None
    for change in changes:
        click.echo(change)
    click.echo(f'{"Dry run" if dry_run else "Applied"}: {len(changes)} schema changes.')


@click.command('migrate-simple-hub')
@click.option('--database', required=True, help='Exact configured database name.')
@click.option('--dry-run', is_flag=True, help='Inspect without changing schema or data.')
@with_appcontext
def migrate_simple_hub_command(database, dry_run):
    """Add Simple Hub proposal tables without touching existing activities."""
    from app.simple_hub_migration import migrate_simple_hub
    try:
        plan = migrate_simple_hub(db.engine, database, dry_run)
    except (ValueError, SQLAlchemyError) as exc:
        raise click.ClickException(str(exc) if isinstance(exc, ValueError) else
                                   'Migration interrupted. Inspect the schema before retrying.') from None
    for statement in plan:
        click.echo(statement)
    click.echo(f'{"Dry run" if dry_run else "Applied"}: {len(plan)} schema changes.')


@click.command('migrate-consolidated-design')
@click.option('--database', required=True, help='Exact configured database name.')
@click.option('--dry-run', is_flag=True, help='Inspect and list changes without applying them.')
@with_appcontext
def migrate_consolidated_design_command(database, dry_run):
    """Add consolidated design fields without changing existing records."""
    from app.simple_hub_migration import migrate_consolidated_design
    try:
        plan = migrate_consolidated_design(db.engine, database, dry_run)
    except (ValueError, SQLAlchemyError) as exc:
        raise click.ClickException(str(exc) if isinstance(exc, ValueError) else
                                   'Migration interrupted. Inspect the schema before retrying.') from None
    for statement in plan:
        click.echo(statement)
    click.echo(f'{"Dry run" if dry_run else "Applied"}: {len(plan)} schema changes.')


@click.command('seed-simple-hub-demo')
@click.option('--database', required=True, help='Approved throwaway SQLite path.')
@with_appcontext
def seed_simple_hub_demo_command(database):
    """Seed the disposable local hub only. Refuses every other database."""
    from app.simple_hub_demo import SeedRefused, seed_simple_hub_demo
    try:
        result = seed_simple_hub_demo(database)
    except SeedRefused as exc:
        raise click.ClickException(str(exc)) from None
    except SQLAlchemyError:
        db.session.rollback()
        raise click.ClickException('Seed failed; no demo changes were committed.') from None
    click.echo(f'Simple Hub demo: {result}.')


@click.command('seed-2026')
@click.option('--database', help='Database name or SQLite path already configured in DATABASE_URL.')
@click.option('--yes', 'confirmed', is_flag=True, help='Skip the confirmation prompt.')
@with_appcontext
def seed_2026_command(database, confirmed):
    """Load the complete 2026 annual cycle into an empty local database."""
    from app.seed_2026 import SeedRefused, seed_year_2026
    database = database or db.engine.url.database
    if not confirmed and not click.confirm(
            f'Create 2026 accounts, proposals, activities and reports in {database}?'):
        raise click.ClickException('No changes made.')
    try:
        result = seed_year_2026(database)
    except SeedRefused as exc:
        raise click.ClickException(str(exc)) from None
    except SQLAlchemyError:
        db.session.rollback()
        raise click.ClickException('Seeding failed; no records were committed.') from None
    click.echo(f'2026 dataset ready: {result}. Sign in with director@psu.edu, '
               'coordinator@psu.edu or student@psu.edu and password "password".')


@click.command('seed-home-demo')
@click.option('--database', required=True, help='Approved isolated React preview SQLite path.')
@with_appcontext
def seed_home_demo_command(database):
    """Fill Home verification figures in the isolated React preview only."""
    from app.home_demo import SeedRefused, seed_home_demo
    try:
        result = seed_home_demo(database)
    except SeedRefused as exc:
        raise click.ClickException(str(exc)) from None
    except SQLAlchemyError:
        db.session.rollback()
        raise click.ClickException('Home seed failed; no changes were committed.') from None
    click.echo(f'Home demo: {result}.')


def register_commands(app):
    from app.demo_dataset import reset_and_seed_demo
    from app.presentation_dataset import reset_and_seed_presentation
    from app.railway_year_dataset import seed_railway_year
    from app.performance_indexes import migrate_performance_indexes

    app.cli.add_command(init_production)
    app.cli.add_command(import_historical_activities)
    app.cli.add_command(import_annual_plans)
    app.cli.add_command(seed_demo_analytics)
    app.cli.add_command(reset_and_seed_demo)
    app.cli.add_command(reset_and_seed_presentation)
    app.cli.add_command(seed_railway_year)
    app.cli.add_command(migrate_performance_indexes)
    app.cli.add_command(migrate_annual_goals_command)
    app.cli.add_command(migrate_aop_command)
    app.cli.add_command(sync_campuses)
    app.cli.add_command(migrate_workspace_command)
    app.cli.add_command(migrate_proposals_command)
    app.cli.add_command(migrate_finding_reviews_command)
    app.cli.add_command(migrate_external_agency_command)
    app.cli.add_command(migrate_simple_hub_command)
    app.cli.add_command(migrate_consolidated_design_command)
    app.cli.add_command(seed_simple_hub_demo_command)
    app.cli.add_command(seed_home_demo_command)
    app.cli.add_command(seed_2026_command)


@click.command('sync-campus-catalogue')
@with_appcontext
def sync_campuses():
    """Add missing official campuses without changing existing IDs or references."""
    from app.campuses import seed_catalogue
    try:
        seed_catalogue()
    except ValueError as exc:
        db.session.rollback()
        raise click.ClickException(str(exc)) from exc
    click.echo('The nine official PSU campuses are configured.')


@click.command('migrate-annual-goals')
@click.option('--database', required=True, help='Exact configured database name to upgrade.')
@click.option('--dry-run', is_flag=True, help='Inspect and list missing schema changes without applying them.')
@with_appcontext
def migrate_annual_goals_command(database, dry_run):
    """Upgrade existing annual-plan tables without deleting their records."""
    from app.annual_migration import migrate_annual_goals
    try:
        statements = migrate_annual_goals(db.engine, database, dry_run)
    except (ValueError, SQLAlchemyError) as exc:
        raise click.ClickException(str(exc) if isinstance(exc, ValueError) else
                                   'Migration failed. MySQL DDL may be partially applied; inspect and rerun this command.') from None
    for statement in statements:
        click.echo(statement)
    click.echo(f'{"Dry run: " if dry_run else "Applied: "}{len(statements)} schema changes.')


@click.command('migrate-workspace')
@click.option('--database', required=True, help='Exact configured database name.')
@click.option('--dry-run', is_flag=True, help='Inspect without changing schema or data.')
@with_appcontext
def migrate_workspace_command(database, dry_run):
    """Add workspace tables/fields and consolidate existing Admins into Directors."""
    from app.workspace_migration import migrate_workspace
    try:
        statements = migrate_workspace(db.engine, database, dry_run)
    except (ValueError, SQLAlchemyError) as exc:
        raise click.ClickException(str(exc) if isinstance(exc, ValueError) else
                                   'Migration interrupted. Inspect schema and rerun; MySQL DDL commits independently.') from None
    for statement in statements:
        click.echo(statement)


@click.command('migrate-aop-commitments')
@click.option('--database', required=True, help='Exact configured database name.')
@click.option('--apply', is_flag=True, help='Apply the reviewed migration; defaults to read-only dry run.')
@with_appcontext
def migrate_aop_command(database, apply):
    """Archive retired plans and add dated goals. Requires an offline backed-up target."""
    import json
    from app.aop_migration import migrate_aop
    try:
        report = migrate_aop(db.engine, database, dry_run=not apply)
    except (ValueError, SQLAlchemyError) as exc:
        raise click.ClickException(str(exc) if isinstance(exc, ValueError) else
            'Migration failed; inspect schema/archive state before rerunning. DDL may already be applied.') from None
    click.echo(json.dumps(report, indent=2))
