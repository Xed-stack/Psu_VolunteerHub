"""
Flask Application Factory for PSU Volunteer Hub
=================================================
Creates and configures the Flask application instance.
"""
import os
from time import monotonic, sleep
from flask import Flask, request, redirect, url_for, session, send_from_directory
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.local import LocalProxy
from werkzeug.exceptions import ServiceUnavailable
from sqlalchemy import event as sqlalchemy_event
from sqlalchemy.orm import joinedload, selectinload
from sqlalchemy.exc import OperationalError
from app.models import db
from app.models.user import User, SystemSetting
from app.models.event import (Event, Registration, Attendance, Milestone,
                              Campus, ExternalParticipant, ActivityCategory, SdgGoal)
from app.models.notification import Notification
from app.models.audit import AuditLog
from app.models.workspace import FormDraft, PartnerAgency, PartnerAgreement, ExternalGroup
from app.models import simple_hub  # noqa: F401  (registers additive Simple Hub tables)
from app.models.policy import (TermsRevision, TermsAcceptance, PrivacyRevision,
                               PrivacyAcknowledgement, ParticipationAgreementRevision)
from app.models.annual_plan import (AnnualPlan, AnnualIndicator, AnnualTarget, AnnualResult,
                                  AnnualActivityMapping, AnnualGoalProposal)
from config import config
from app.services.session_idle import check_inactivity, end_session, session_status


MYSQL_CONNECTION_ERRORS = (2002, 2003, 2006, 2013)


def _connect_after_wake(dialect, connection_record, args, kwargs):
    """Retry only a fresh MySQL connection, before any transaction or query."""
    if dialect.name != 'mysql':
        return None
    deadline = monotonic() + 10
    for attempt in range(1, 6):
        try:
            return dialect.connect(*args, **kwargs)
        except dialect.dbapi.OperationalError as exc:
            code = exc.args[0] if exc.args else None
            if code not in MYSQL_CONNECTION_ERRORS:
                raise
            if attempt == 5 or monotonic() + 2 >= deadline:
                raise ServiceUnavailable(retry_after=5) from exc
            sleep(2)


def create_app(config_name=None):
    """Create and return a configured Flask application instance."""
    config_name = config_name or os.environ.get('APP_ENV', 'development')
    if config_name not in config:
        raise ValueError('APP_ENV must be development, production, or testing')
    app = Flask(
        __name__,
        template_folder='../templates',
        static_folder='../static',
        static_url_path='/static'
    )

    # App configuration
    app.config.from_object(config[config_name])
    app.config['APP_ENV'] = config_name

    # Ensure upload directories exist on a fresh deployment. Private uploads
    # (proposal PDFs, receipts) must be on persistent storage; the folder is
    # created here so a new container/host does not fail on first submission.
    from pathlib import Path
    for key in ('UPLOAD_FOLDER', 'PRIVATE_UPLOAD_FOLDER'):
        folder = app.config.get(key)
        if folder:
            Path(folder).mkdir(parents=True, exist_ok=True)

    if config_name in ('development', 'default'):
        app.config['DEV_ERROR_DEBUGGER'] = os.environ.get('DEV_ERROR_DEBUGGER', 'false').lower() == 'true'
        app.config['PROPAGATE_EXCEPTIONS'] = app.config['DEV_ERROR_DEBUGGER']
    elif config_name == 'production':
        app.config.update(DEV_ERROR_DEBUGGER=False, PROPAGATE_EXCEPTIONS=False)
    timeout = app.config['SESSION_IDLE_TIMEOUT_SECONDS']
    from app.services.attendance_state import activation_time, label as attendance_label
    with app.app_context():
        activation_time()
    from app.services.activity_workflow import attendance_start, attendance_close, attendance_open
    app.jinja_env.globals.update(attendance_start=attendance_start, attendance_close=attendance_close,
                                 attendance_open=attendance_open)
    app.jinja_env.globals['attendance_label']=attendance_label
    warning = app.config['SESSION_IDLE_WARNING_SECONDS']
    if not (isinstance(timeout, int) and isinstance(warning, int)
            and 0 < warning < timeout):
        raise ValueError('Session warning must be positive and shorter than the idle timeout')

    if config_name == 'production':
        if not app.config.get('SQLALCHEMY_DATABASE_URI'):
            raise ValueError('DATABASE_URL must be set in production')
        if not app.config.get('SECRET_KEY'):
            raise ValueError('SECRET_KEY must be set in production')
        proxy_count = app.config['TRUSTED_PROXY_COUNT']
        if type(proxy_count) is not int or not 1 <= proxy_count <= 10:
            raise ValueError('TRUSTED_PROXY_COUNT must be an integer between 1 and 10')
        app.wsgi_app = ProxyFix(
            app.wsgi_app, x_for=app.config['TRUSTED_PROXY_COUNT'],
            x_proto=app.config['TRUSTED_PROXY_COUNT'], x_host=0)

    # app.config['SECRET_KEY'] = 'dev-secret-key-change-in-production'
    # app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///psu_volunteer_hub.db'
    # app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    # app.config['UPLOAD_FOLDER'] = 'static/uploads'
    # app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

    # Initialize extensions
    db.init_app(app)
    from app.performance import init_performance
    init_performance(app, db)
    CSRFProtect(app)
    from app.errors import register_error_handlers
    register_error_handlers(app)

    @app.after_request
    def set_security_headers(response):
        public_asset = request.endpoint == 'favicon' or (
            request.endpoint == 'static' and
            (request.view_args or {}).get('filename', '').startswith(
                ('styles/', 'scripts/', 'assets/', 'build/assets/')))
        if response.status_code >= 400 or (not public_asset and session.get('_user_id')) or request.endpoint in (
                'auth.session_activity', 'auth.login', 'auth.forgot_password', 'auth.reset_password'):
            response.headers['Cache-Control'] = 'no-store'
        if config_name == 'production':
            response.headers.setdefault('Content-Security-Policy',
                "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; script-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
            response.headers.setdefault('Strict-Transport-Security',
                                        'max-age=31536000; includeSubDomains')
        response.headers.setdefault('X-Content-Type-Options', 'nosniff')
        response.headers.setdefault('X-Frame-Options', 'DENY')
        if request.endpoint == 'hub.document_file' or (
                request.endpoint == 'coordinator.download_milestone'
                and request.args.get('inline') == '1'):
            # Native inline PDF viewing needs same-origin framing on this response only.
            response.headers['X-Frame-Options'] = 'SAMEORIGIN'
            policy = response.headers.get('Content-Security-Policy')
            if policy:
                response.headers['Content-Security-Policy'] = policy.replace(
                    "frame-ancestors 'none'", "frame-ancestors 'self'")
        response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
        return response

    # Setup Flask-Login
    login_manager = LoginManager()
    login_manager.login_view = 'auth.login'
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        options = [joinedload(User.campus)]
        if request.endpoint in ('events.volunteer_dash', 'events.register_for_event'):
            options.extend((joinedload(User.skills), joinedload(User.interests)))
        if request.endpoint == 'events.volunteer_dash':
            options.append(joinedload(User.profile))
        return db.session.get(User, int(user_id), options=options)

    @app.before_request
    def require_current_terms():
        """Keep authenticated users on the active Terms revision."""
        if request.endpoint in ('static', 'favicon', 'prototype_app', 'prototype_session') or getattr(request.routing_exception, 'code', None) == 404:
            return None
        if current_user.is_authenticated and session.get('auth_version') != current_user.auth_version:
            return end_session('Your session expired because your password was changed. Sign in again.')
        if current_user.is_authenticated:
            expired = check_inactivity()
            if expired is not None:
                return expired
        if (not current_user.is_authenticated
                or request.endpoint in ('static', 'auth.accept_terms',
                                        'auth.accept_privacy', 'auth.complete_sex',
                                        'auth.logout', 'auth.session_activity',
                                        'auth.signup_meta', 'auth.register', 'auth.login',
                                        'auth.forgot_password', 'auth.reset_password',
                                        'auth.request_reactivation')):
            return None
        from app.models.policy import (TermsRevision, TermsAcceptance, PrivacyRevision,
                                       PrivacyAcknowledgement)
        terms_id = db.select(TermsRevision.id).where(TermsRevision.is_active.is_(True)).order_by(
            TermsRevision.published_at.desc()).limit(1).scalar_subquery()
        privacy_id = db.select(PrivacyRevision.id).where(PrivacyRevision.is_active.is_(True)).order_by(
            PrivacyRevision.published_at.desc()).limit(1).scalar_subquery()
        revision, terms_accepted, privacy, privacy_accepted = db.session.execute(db.select(
            terms_id, db.exists().where(TermsAcceptance.user_id == current_user.id,
                                       TermsAcceptance.revision_id == terms_id),
            privacy_id, db.exists().where(PrivacyAcknowledgement.user_id == current_user.id,
                                         PrivacyAcknowledgement.revision_id == privacy_id))).one()
        if revision and not terms_accepted:
            session['terms_next'] = request.full_path.rstrip('?')
            return redirect(url_for('auth.accept_terms'))
        if privacy and not privacy_accepted:
            session['privacy_next'] = request.full_path if request.query_string else request.path
            return redirect(url_for('auth.accept_privacy'))
        if current_user.role == 'volunteer' and not current_user.sex:
            session['sex_next'] = request.full_path.rstrip('?')
            return redirect(url_for('auth.complete_sex'))

    from app.campuses import official_campus, validate_catalogue

    @app.before_request
    def validate_campus_choices():
        if request.endpoint in ('static', 'favicon', 'prototype_app', 'prototype_session') or request.routing_exception:
            return None
        if request.endpoint in ('volunteer.change_name', 'volunteer.change_campus',
                                'volunteer.change_password'):
            return None
        from flask import abort
        for source in (request.args, request.form):
            for key in ('campus', 'campus_id', 'follow_up_campus_id'):
                if key == 'campus_id' and request.endpoint in (
                        'api_v1.workspace_overview', 'api_v1_proposals.workspace_proposals',
                        'api_v1_reports.workspace_reports', 'api_v1_reports.workspace_analytics',
                        'api_v1_activities.workspace_activities', 'api_v1_calendar.workspace_calendar'):
                    continue
                # These views already reject bad choices with field/filter feedback.
                if key == 'campus' and request.endpoint in (
                        'events.opportunities', 'auth.register', 'director.analytics',
                        'director.export_university_csv', 'director.export_university_pdf',
                        'api_v1_activities.workspace_activities',
                        'director.director_dash'):
                    continue
                for value in source.getlist(key):
                    if value in ('', 'all'):
                        continue
                    try:
                        valid = official_campus(int(value))
                    except (TypeError, ValueError):
                        valid = None
                    if valid is None:
                        abort(400, description='Select one of the nine official PSU campuses.')

    COMPACT_PAGES = {
        '/': '/home', '/dashboard': '/home', '/director_dash': '/home',
        '/coordinator_dash': '/home', '/volunteer_dash': '/volunteer',
        '/workspaces/home': '/home', '/workspaces/annual': '/proposals',
        '/workspaces/activities': '/activities', '/workspaces/reports': '/reports',
        '/workspaces/calendar': '/calendar', '/workspace/follow-up': '/attention',
        '/workspace/partners': '/partners', '/annual-goals/workspace': '/aop',
        '/workspace/management': '/management', '/help': '/help',
    }

    @app.before_request
    def compact_ui_switchover():
        """Route legacy page entry points to the approved compact prototype.

        API, authentication, document and mutation routes are untouched. Set
        COMPACT_UI_ENABLED=false to restore the legacy page routes.
        """
        if not app.config.get('COMPACT_UI_ENABLED'):
            return None
        if request.endpoint in ('static', 'favicon', 'prototype_app', 'prototype_session'):
            return None
        target = COMPACT_PAGES.get(request.path)
        if target is None and request.path.startswith('/workspaces/'):
            target = '/home'
        if target is None:
            return None
        query = request.query_string.decode('utf-8', 'replace')
        return redirect('/prototype/#' + target + (('?' + query) if query else ''))

    # Register blueprints
    from app.routes.auth import auth_bp
    app.register_blueprint(auth_bp)
    from app.routes.volunteer import volunteer_bp
    app.register_blueprint(volunteer_bp)
    from app.routes.coordinator import coordinator_bp
    app.register_blueprint(coordinator_bp)
    from app.routes.director import director_bp
    app.register_blueprint(director_bp)
    from app.routes.goals import goals_bp
    app.register_blueprint(goals_bp)
    from app.routes.admin import admin_bp
    app.register_blueprint(admin_bp)
    from app.routes.events import events_bp
    app.register_blueprint(events_bp)
    from app.routes.workspace import workspace_bp
    app.register_blueprint(workspace_bp)
    from app.routes.catalogue import catalogue_bp
    app.register_blueprint(catalogue_bp)
    from app.routes.notifications import notifications_bp
    app.register_blueprint(notifications_bp)
    from app.routes.proposal import proposal_bp
    app.register_blueprint(proposal_bp)
    from app.routes.simple_hub import hub_bp
    app.register_blueprint(hub_bp)
    from app.routes.hub_public import public_bp
    app.register_blueprint(public_bp)
    from app.routes.hub_reports import reports_bp
    app.register_blueprint(reports_bp)
    from app.routes.workspaces import workspaces_bp
    app.register_blueprint(workspaces_bp)
    from app.routes.api_v1 import api_v1_bp
    app.register_blueprint(api_v1_bp)
    from app.routes.api_v1_proposals import api_v1_proposals_bp
    app.register_blueprint(api_v1_proposals_bp)
    from app.routes.api_v1_public import api_v1_public_bp
    app.register_blueprint(api_v1_public_bp)
    from app.routes.api_v1_volunteer import api_v1_volunteer_bp
    app.register_blueprint(api_v1_volunteer_bp)
    from app.routes.api_v1_activities import api_v1_activities_bp
    app.register_blueprint(api_v1_activities_bp)
    from app.routes.api_v1_reports import api_v1_reports_bp
    app.register_blueprint(api_v1_reports_bp)
    from app.routes.api_v1_calendar import api_v1_calendar_bp, calendar_workspace_bp
    app.register_blueprint(api_v1_calendar_bp)
    app.register_blueprint(calendar_workspace_bp)
    from app.routes.api_v1_staff import api_v1_staff_bp
    app.register_blueprint(api_v1_staff_bp)
    from app.routes.api_v1_admin import api_v1_admin_bp
    app.register_blueprint(api_v1_admin_bp)
    from app.routes.api_v1_drafts import api_v1_drafts_bp
    app.register_blueprint(api_v1_drafts_bp)

    @app.route('/prototype/')
    @app.route('/prototype/<path:filename>')
    def prototype_app(filename='index.html'):
        """Serve the compact prototype from the same origin as the Flask APIs."""
        response = send_from_directory(os.path.join(app.static_folder, 'prototype'), filename)
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.route('/prototype/session')
    def prototype_session():
        """Anonymous-safe session/CSRF handshake for the prototype adapter."""
        from flask import jsonify
        from flask_wtf.csrf import generate_csrf
        identity = None
        if current_user.is_authenticated:
            role = current_user.role
            permissions = {
                'volunteer': ['opportunities', 'registrations', 'profile'],
                'coordinator': ['campus_workspaces', 'prepare_activity', 'campus_reports'],
                'director': ['university_workspaces', 'confirm_approval', 'consolidation',
                             'analytics', 'administrator'],
                'admin': ['administrator'],
            }.get(role, [])
            if role == 'coordinator' and not current_user.campus_id:
                permissions = []
            identity = {'id': current_user.id, 'name': current_user.name, 'role': role,
                        'campus_id': current_user.campus_id,
                        'campus_name': current_user.campus.name if current_user.campus else None,
                        'permissions': permissions}
        response = jsonify(backend=True, identity=identity,
                           csrf_token=generate_csrf(), sign_in_url=url_for('auth.login'))
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.context_processor
    def inject_session_idle():
        if current_user.is_authenticated and 'last_activity_at' in session:
            return {'idle_session': session_status()}
        return {'idle_session': None}

    @app.context_processor
    def inject_notifications():
        from flask_login import current_user
        if current_user.is_authenticated:
            def unread():
                try:
                    from app.performance import request_value
                    return request_value(('unread', current_user.id), lambda: Notification.query.filter_by(
                        user_id=current_user.id, is_read=False).count())
                except Exception:
                    return 0
            return {'unread_notifications': LocalProxy(unread)}
        return {'unread_notifications': 0}

    from app.pagination import page_url
    app.jinja_env.globals['page_url'] = page_url
    app.jinja_env.globals['int'] = int
    from app.ui import presentation_context
    app.context_processor(presentation_context)

    from app.routes.finding_reviews import finding_reviews_bp
    app.register_blueprint(finding_reviews_bp)

    from app.commands import register_commands
    register_commands(app)

    # Production schema and account provisioning are explicit deployment steps.
    if config_name != 'production' and not app.config.get('REPORT_DEMO_MODE'):
        with app.app_context():
            if config_name == 'testing':
                db.create_all()
            else:
                # Proposal storage requires its explicit migration outside isolated tests.
                db.metadata.create_all(db.engine, tables=[table for table in db.metadata.sorted_tables
                    if table.name not in ('activity_proposals','finding_reviews','finding_review_events')])
            _seed_campuses(app)
            _seed_interests_skills(app)
            _seed_sdgs(app)
            _seed_events(app)
            _seed_users(app)

    # Register root routes
    @app.route('/')
    def home():
        from flask import render_template
        from datetime import datetime
        from app.models.event import Event, HistoricalActivity, capacity_query

        from app.services.activity_workflow import local_now
        from app.services.hub_analytics import endorsed_metrics
        from app.models.event import Campus
        now = local_now()
        try:
            analytics_year = int(request.args.get('year', now.year))
        except (TypeError, ValueError):
            analytics_year = now.year
        if not 2000 <= analytics_year <= now.year:
            analytics_year = now.year
        try:
            analytics_campus = int(request.args.get('campus_id', ''))
        except (TypeError, ValueError):
            analytics_campus = None
        campus_options = Campus.query.order_by(Campus.name).all()
        if analytics_campus not in {campus.id for campus in campus_options}:
            analytics_campus = None
        public_analytics = endorsed_metrics(dict(year=analytics_year, quarter=0,
            campus_id=analytics_campus, category=None, start=None, end=None))
        featured_events = capacity_query(Event.query).filter(
            Event.date > now,
            Event.slots > 0,
            Event.lifecycle_status == 'approved',
        ).options(joinedload(Event.campus)
        ).order_by(Event.date.asc()).limit(6).all()
        completed_at = db.func.coalesce(Event.end_date, Event.date)
        completed_events = Event.query.filter(
            Event.lifecycle_status == 'approved', Event.end_date.isnot(None), Event.end_date <= now,
        ).options(joinedload(Event.campus)).order_by(completed_at.desc(), Event.id.desc()).limit(3).all()
        historical_count, reported, known = db.session.query(db.func.count(HistoricalActivity.id),
            db.func.sum(HistoricalActivity.volunteer_count),db.func.count(HistoricalActivity.volunteer_count)).one()
        historical_summary = {'activities':historical_count,'participants':int(reported) if reported is not None else None,
                              'known_counts':known}
        return render_template(
            'workspace/home.html',
            featured_events=featured_events,
            completed_events=completed_events,
            historical_summary=historical_summary,
            public_analytics=public_analytics,
            analytics_year=analytics_year,
            analytics_campus=analytics_campus,
            campus_options=campus_options,
            footer_year=now.year,
        )

    @app.route('/historical-activities')
    def historical_activities():
        from flask import render_template, request
        from app.models.event import HistoricalActivity

        page = request.args.get('page', 1, type=int)
        pagination = HistoricalActivity.query.order_by(
            HistoricalActivity.year_conducted.desc(),
            HistoricalActivity.unit_name.asc(),
            HistoricalActivity.title.asc(),
        ).paginate(page=page, per_page=20, error_out=False)
        return render_template(
            'historical_activities.html',
            activities=pagination.items,
            current_page=pagination.page,
            total_pages=pagination.pages,
            total_count=pagination.total,
        )

    @app.route('/help')
    @app.route('/help/<slug>')
    def help_page(slug=None):
        from flask import render_template
        from app.help_center import help_context
        if current_user.is_authenticated and current_user.role in ('coordinator', 'director', 'admin'):
            from app.ui import staff_vite_entry
            if slug:
                help_context(slug)
            return render_template('workspaces/react_staff.html', staff_screen='help',
                staff_title='How to use the Hub', staff_api_url=url_for('api_v1_staff.help_workspace'),
                staff_slug=slug or '', vite_entry=staff_vite_entry('ui/staff/main.tsx'))
        return render_template('workspace/help.html', **help_context(slug))

    @app.route('/favicon.ico')
    def favicon():
        """Use the bundled PSU mark for the browser tab icon."""
        from flask import send_from_directory
        return send_from_directory(
            app.static_folder,
            'assets/PSU-logo.png',
            mimetype='image/png',
        )

    @app.route('/dashboard')
    def dashboard():
        """Central dashboard router based on user role."""
        from flask import render_template, redirect, url_for
        from flask_login import current_user

        if not current_user.is_authenticated:
            return redirect(url_for('auth.login'))

        role_routes = {
            'volunteer': 'events.volunteer_dash',
            'coordinator': 'coordinator.coordinator_dash',
            'director': 'director.director_dash',
            'admin': 'admin.admin_dash',
        }
        route = role_routes.get(current_user.role, 'volunteer_dash')
        return redirect(url_for(route))

    if config_name == 'production':
        with app.app_context():
            # Database can wake after the web worker; retry reads, never skip validation.
            for attempt in range(1, 6):
                try:
                    if db.inspect(db.engine).has_table('campuses'):
                        validate_catalogue()
                    break
                except OperationalError as exc:
                    db.session.remove()
                    code = exc.orig.args[0] if exc.orig.args else None
                    if code not in MYSQL_CONNECTION_ERRORS or attempt == 5:
                        raise
                    db.engine.dispose()
                    app.logger.warning(
                        'Startup database connection unavailable (MySQL code %s, '
                        'attempt %s/5); retrying in 2 seconds.', code, attempt)
                    sleep(2)
            sqlalchemy_event.listen(db.engine, 'do_connect', _connect_after_wake)
    return app


def _seed_interests_skills(app, commit=True):
    """Seed interest and skill lookup tables from config category lists."""
    from app.models.user import Interest, Skill
    from app.models.event import ActivityCategory
    from config import Config
    for name in getattr(Config, 'EVENT_CATEGORIES', []):
        if name and not Interest.query.filter_by(name=name).first():
            db.session.add(Interest(name=name))
        if name and not ActivityCategory.query.filter_by(name=name).first():
            db.session.add(ActivityCategory(name=name))
    if not ActivityCategory.query.filter_by(name='General').first():
        db.session.add(ActivityCategory(name='General'))
    for name in getattr(Config, 'SKILL_CATEGORIES', []):
        if name and not Skill.query.filter_by(name=name).first():
            db.session.add(Skill(name=name))
    db.session.flush()
    from app.catalogue import seed_skill_links
    seed_skill_links(Config.INTEREST_SKILL_MAP)
    if commit:
        db.session.commit()


def _seed_sdgs(app, commit=True):
    """Seed the fixed UN SDG catalogue used by activity forms and reports."""
    goals = (
        'No Poverty', 'Zero Hunger', 'Good Health and Well-Being',
        'Quality Education', 'Gender Equality', 'Clean Water and Sanitation',
        'Affordable and Clean Energy', 'Decent Work and Economic Growth',
        'Industry, Innovation and Infrastructure', 'Reduced Inequalities',
        'Sustainable Cities and Communities',
        'Responsible Consumption and Production', 'Climate Action',
        'Life Below Water', 'Life on Land',
        'Peace, Justice and Strong Institutions', 'Partnerships for the Goals',
    )
    for number, name in enumerate(goals, start=1):
        goal = SdgGoal.query.filter_by(number=number).first()
        if goal is None:
            db.session.add(SdgGoal(number=number, name=name))
        elif goal.name != name:
            goal.name = name
    if commit:
        db.session.commit()


def _seed_campuses(app, commit=True):
    """Validate existing campus references and add missing official campuses."""
    from app.campuses import seed_catalogue
    seed_catalogue(commit=commit)


def _seed_events(app):
    """Seed sample events for testing recommendations."""
    from app.models.event import Event
    if Event.query.count() == 0:
        from datetime import datetime, timedelta
        from app.models import db

        events = [
            Event(title='Youth Coding Mentor',
                  description='Help Grade 6 students at San Carlos Central School learn basic Python and logic.',
                  date=datetime.now() + timedelta(days=7),
                  category='Technology',
                  required_skills='Teaching, Python, Communication, Public Speaking',
                  slots=20, campus_id=1),
            Event(title='Green Campus Initiative',
                  description='Participate in our monthly tree planting and sustainable landscaping project.',
                  date=datetime.now() + timedelta(days=14),
                  category='Environment',
                  required_skills='Environmental Conservation, Agriculture, Leadership',
                  slots=50, campus_id=1),
            Event(title='Community Food Drive',
                  description='Help organize and distribute relief packages to affected local barangays.',
                  date=datetime.now() + timedelta(days=10),
                  category='Community',
                  required_skills='Organizational, Communication, Physical Fitness',
                  slots=30, campus_id=2),
            Event(title='Rural Literacy Program',
                  description='Teach foundational reading and mathematics to children in remote communities.',
                  date=datetime.now() + timedelta(days=21),
                  category='Education',
                  required_skills='Teaching, Tutoring, Communication, Patience',
                  slots=15, campus_id=1),
            Event(title='Disaster Response Training',
                  description='Participate in basic first aid and disaster preparedness workshop.',
                  date=datetime.now() + timedelta(days=5),
                  category='Health',
                  required_skills='Medical, First Aid, Disaster Response, Teamwork',
                  slots=40, campus_id=3),
            Event(title='Community IT Support Workshop',
                  description='Help bridge the digital divide by teaching elderly residents how to use modern tools.',
                  date=datetime.now() + timedelta(days=30),
                  category='Technology',
                  required_skills='IT, Computer Skills, Teaching, Patience, Communication',
                  slots=25, campus_id=4),
            Event(title='Coastal Cleanup Drive',
                  description='Monthly environmental drive to preserve the Lingayen coastline.',
                  date=datetime.now() + timedelta(days=3),
                  category='Environment',
                  required_skills='Environmental Conservation, Teamwork, Physical Fitness',
                  slots=100, campus_id=1),
            Event(title='Community Wellness Fair',
                  description='Assist medical personnel in organizing a free health mission.',
                  date=datetime.now() + timedelta(days=45),
                  category='Health',
                  required_skills='Medical, First Aid, Organizational, Communication',
                  slots=60, campus_id=7),
            Event(title='Sustainable Farming Demo',
                  description='Learn about organic cultivation and irrigation management.',
                  date=datetime.now() + timedelta(days=60),
                  category='Environment',
                  required_skills='Agriculture, Environmental Conservation, Teaching',
                  slots=30, campus_id=8),
        ]
        for event in events:
            db.session.add(event)
        db.session.commit()


def _seed_users(app):
    """Seed example users for all roles."""
    from app.models.user import User, VolunteerProfile, Skill, Interest
    from app.models import db

    if User.query.count() == 0:
        seed_users_data = [
            dict(name='Student Volunteer', email='student@psu.edu',
                 role='volunteer', campus_id=1),
            dict(name='Faculty Volunteer', email='faculty@psu.edu',
                 role='volunteer', campus_id=2),
            dict(name='Staff Volunteer', email='staff@psu.edu',
                 role='volunteer', campus_id=3),
            dict(name='Coordinator User', email='coordinator@psu.edu',
                 role='coordinator', campus_id=1),
            dict(name='Director User', email='director@psu.edu',
                 role='director', campus_id=1),
            dict(name='Admin User', email='admin@psu.edu',
                 role='director', campus_id=1),
        ]
        for data in seed_users_data:
            u = User(name=data['name'], email=data['email'],
                     role=data['role'], campus_id=data['campus_id'])
            u.set_password('password')
            db.session.add(u)
            db.session.flush()

            if u.role == 'volunteer':
                # Instantiate VolunteerProfile without skills/interests kwargs
                profile = VolunteerProfile(user_id=u.id)
                db.session.add(profile)

                # Attach skills/interests directly to the user
                default_skills = [
                    'Teaching/Tutoring', 'Communication/Public Speaking',
                    'IT/Computer Skills']
                default_interests = [
                    'Education & Literacy', 'Technology & Digital',
                    'Environment']

                for sk_name in default_skills:
                    sk = Skill.query.filter_by(name=sk_name).first()
                    if not sk:
                        sk = Skill(name=sk_name)
                        db.session.add(sk)
                    u.skills.append(sk)

                for int_name in default_interests:
                    it = Interest.query.filter_by(name=int_name).first()
                    if not it:
                        it = Interest(name=int_name)
                        db.session.add(it)
                    u.interests.append(it)

        db.session.commit()
