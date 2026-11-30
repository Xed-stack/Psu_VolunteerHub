"""Explicit additive external-group agency storage; never run on ordinary startup."""
from sqlalchemy import inspect


def migrate_external_agency(engine, database, dry_run=False):
    """Add nullable agency fields to existing external roster groups.

    Existing groups stay untouched and read as 'Unassigned' until an agency is
    selected. The caller must supply the exact configured database name.
    """
    if not database or database != engine.url.database:
        raise ValueError('The exact configured database name is required.')
    if engine.dialect.name not in ('sqlite', 'mysql', 'mariadb'):
        raise ValueError('Only SQLite, MySQL and MariaDB are supported.')
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if not {'external_groups', 'partner_agencies', 'events'} <= tables:
        raise ValueError('The existing external roster and agency schema is required.')
    columns = {column['name'] for column in inspector.get_columns('external_groups')}
    if columns & {'agency_id', 'unaffiliated'}:
        if not {'agency_id', 'unaffiliated'} <= columns:
            raise ValueError('Existing external agency storage is incomplete. Inspect it before retrying; no data was changed.')
        return []
    id_type = next(column['type'] for column in inspector.get_columns('partner_agencies')
                   if column['name'] == 'id')
    agency_type = id_type.compile(dialect=engine.dialect)
    statements = [
        f'ALTER TABLE external_groups ADD COLUMN agency_id {agency_type} NULL',
        'ALTER TABLE external_groups ADD COLUMN unaffiliated BOOLEAN NOT NULL DEFAULT 0',
        'CREATE INDEX ix_external_groups_agency_id ON external_groups (agency_id)',
    ]
    if engine.dialect.name in ('mysql', 'mariadb'):
        statements.append('ALTER TABLE external_groups ADD CONSTRAINT fk_external_groups_agency_id '
                          'FOREIGN KEY (agency_id) REFERENCES partner_agencies (id) ON DELETE SET NULL')
    if not dry_run:
        with engine.begin() as connection:
            for statement in statements:
                connection.exec_driver_sql(statement)
    return statements
