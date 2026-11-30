# Import the Catalogue and Proposal Storage Update

File: `migrations/20261122_catalogue_and_proposal_storage.sql`.

This incremental update repairs missing `skills.is_active` /
`activity_categories.is_active`, adds the interest-skill catalogue support tables,
and creates staff-only `activity_proposals` storage. It follows the existing Python
catalogue/proposal migrations, including the one-time reference links. It does not
replace the database, change passwords or roles, publish drafts, activate attendance
defaults, or rewrite activities, attendance, uploaded files, or saved drafts.

## XAMPP / phpMyAdmin

1. Back up the existing database with phpMyAdmin's Export tab.
2. Select the database used by the app, for example `psu_volunteer_hub`, in the
   left sidebar. Confirm its name against the app's connection settings.
3. Open Import, choose the SQL file, leave the format as SQL, and run the import.
4. Look for the result `Catalogue and proposal storage ready` and the correct
   database name. Stop if an error appears; retain the backup and error message.
5. Restart the app, reopen the saved activity draft, review it, and retry Publish.

The file has no hardcoded `USE`, credentials, accounts, or personal records. MySQL
8+ and MariaDB 10.4+ are the intended targets. Importing requires permission to
create/alter tables and create/execute/drop a temporary migration procedure.

## MySQL Client / Railway

Connect to the existing target database using your normal private connection and
select it before executing the SQL file. With the MySQL command-line client, use
`SOURCE /path/to/20261122_catalogue_and_proposal_storage.sql;` at the `mysql>`
prompt. This is a database-client command, not a PowerShell or Railway app-shell
command. The app container's Python migrations remain another supported route.
This local file has not been uploaded to or applied on Railway.

## Boundaries and Recovery

The update requires the existing workspace schema, including `events`,
`partner_agencies`, `skills`, `interests`, and `activity_categories`. It checks
parent tables/IDs before application-table changes. It is not a replacement for
all historical migrations; older/custom schemas may need separate review.

Reimporting adds only missing columns/tables. Existing archived choices and
manually edited interest-skill links remain unchanged once their catalogue revision
is recorded. It does not replace an existing proposal table. A partial/custom table
with missing required columns produces an error rather than a false success.

MySQL/MariaDB schema changes commit independently. If interrupted, some additions
may remain even after rollback. Inspect the error and schema before retrying; keep
the verified backup. Restoring a backup requires a separate deliberate operation.

## Verification — 22 November 2026

Executed the actual SQL file through XAMPP's MySQL command-line client against
an isolated MariaDB 10.4.32 instance on loopback port 13308, using unique disposable
databases. Five integration checks cover import/data preservation, ORM proposal
JSON round trips and schema agreement, repeat import/archived choices/edited links,
missing prerequisite refusal, partial-table preservation, and incompatible parent
ID refusal. No application factory, operational database, or private dump was used.

Run the checks against an already running disposable local server with
`PSU_SQL_QA_PORT=13308` and `pytest tests/test_sql_catalogue_proposal_update.py`.
Without that environment setting, the integration tests skip. MySQL 8 and the
phpMyAdmin interface were not executed directly in this verification.

Reference: [MySQL implicit commits](https://dev.mysql.com/doc/refman/8.0/en/implicit-commit.html).
