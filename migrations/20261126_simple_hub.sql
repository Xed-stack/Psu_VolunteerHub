-- PSU Volunteer Hub: additive Simple Hub proposal tables.
-- MySQL 8+ / MariaDB 10.4+. Select the existing database first and back it up.
-- Incremental addition only. Existing activities, proposals and records are retained.
-- DDL commits independently; an interrupted import can leave some tables applied.

DELIMITER $$
DROP PROCEDURE IF EXISTS psu_add_simple_hub_20261126$$
CREATE PROCEDURE psu_add_simple_hub_20261126()
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    IF DATABASE() IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Select the existing PSU database first.';
    END IF;
    IF (SELECT COUNT(*) FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE'
        AND TABLE_NAME IN ('campuses', 'users', 'events')) <> 3 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Existing campus, user and activity tables are required.';
    END IF;

    CREATE TABLE IF NOT EXISTS hub_call_memoranda (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        reference VARCHAR(40) NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        created_at DATETIME NOT NULL,
        title VARCHAR(200) NOT NULL,
        target_campuses JSON NOT NULL,
        document JSON NOT NULL,
        status VARCHAR(16) NOT NULL DEFAULT 'draft',
        released_at DATETIME NULL,
        released_by_id INTEGER NULL,
        UNIQUE KEY uq_hub_memo_ref (reference, version),
        KEY ix_hub_memo_ref (reference),
        CONSTRAINT fk_hub_memo_user FOREIGN KEY (released_by_id) REFERENCES users(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_proposal_calls (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        reference VARCHAR(40) NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        created_at DATETIME NOT NULL,
        memorandum_id INTEGER NULL,
        campus_id INTEGER NOT NULL,
        opens_at DATETIME NULL,
        deadline_at DATETIME NULL,
        public_token VARCHAR(64) NOT NULL,
        is_open BOOLEAN NOT NULL DEFAULT 0,
        created_by_id INTEGER NULL,
        UNIQUE KEY uq_hub_call_ref (reference, version),
        UNIQUE KEY uq_hub_call_token (public_token),
        KEY ix_hub_call_ref (reference),
        CONSTRAINT fk_hub_call_memo FOREIGN KEY (memorandum_id) REFERENCES hub_call_memoranda(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_call_campus FOREIGN KEY (campus_id) REFERENCES campuses(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_call_user FOREIGN KEY (created_by_id) REFERENCES users(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_department_proposals (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        reference VARCHAR(40) NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        created_at DATETIME NOT NULL,
        call_id INTEGER NOT NULL,
        campus_id INTEGER NOT NULL,
        department_name VARCHAR(150) NOT NULL,
        proponent VARCHAR(150) NOT NULL,
        contact VARCHAR(200) NOT NULL,
        email VARCHAR(150) NOT NULL DEFAULT '',
        document JSON NOT NULL,
        status VARCHAR(16) NOT NULL DEFAULT 'submitted',
        replaces_id INTEGER NULL,
        receipt_token VARCHAR(64) NOT NULL,
        submitted_at DATETIME NOT NULL,
        decision_note TEXT NULL,
        decided_by_id INTEGER NULL,
        decided_at DATETIME NULL,
        UNIQUE KEY uq_hub_proposal_ref (reference, version),
        UNIQUE KEY uq_hub_receipt_version (receipt_token, version),
        KEY ix_hub_proposal_ref (reference),
        CONSTRAINT fk_hub_proposal_call FOREIGN KEY (call_id) REFERENCES hub_proposal_calls(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_proposal_campus FOREIGN KEY (campus_id) REFERENCES campuses(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_proposal_prev FOREIGN KEY (replaces_id) REFERENCES hub_department_proposals(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_proposal_user FOREIGN KEY (decided_by_id) REFERENCES users(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_masterlists (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        reference VARCHAR(40) NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        created_at DATETIME NOT NULL,
        call_id INTEGER NOT NULL,
        campus_id INTEGER NOT NULL,
        status VARCHAR(16) NOT NULL DEFAULT 'draft',
        replaces_id INTEGER NULL,
        endorsed_at DATETIME NULL,
        endorsed_by_id INTEGER NULL,
        return_note TEXT NULL,
        confirmed_at DATETIME NULL,
        confirmed_by_id INTEGER NULL,
        confirmation_reference VARCHAR(120) NULL,
        UNIQUE KEY uq_hub_list_ref (reference, version),
        KEY ix_hub_list_ref (reference),
        CONSTRAINT fk_hub_list_call FOREIGN KEY (call_id) REFERENCES hub_proposal_calls(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_list_campus FOREIGN KEY (campus_id) REFERENCES campuses(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_list_prev FOREIGN KEY (replaces_id) REFERENCES hub_masterlists(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_list_endorser FOREIGN KEY (endorsed_by_id) REFERENCES users(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_list_confirmer FOREIGN KEY (confirmed_by_id) REFERENCES users(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_masterlist_items (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        masterlist_id INTEGER NOT NULL,
        proposal_id INTEGER NOT NULL,
        proposal_version INTEGER NOT NULL,
        UNIQUE KEY uq_hub_list_item (masterlist_id, proposal_id),
        CONSTRAINT fk_hub_item_list FOREIGN KEY (masterlist_id) REFERENCES hub_masterlists(id) ON DELETE CASCADE,
        CONSTRAINT fk_hub_item_proposal FOREIGN KEY (proposal_id) REFERENCES hub_department_proposals(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_approval_records (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        masterlist_id INTEGER NOT NULL,
        proposal_id INTEGER NOT NULL,
        approval_reference VARCHAR(120) NOT NULL,
        approval_date DATE NOT NULL,
        document JSON NULL,
        recorded_by_id INTEGER NULL,
        created_at DATETIME NOT NULL,
        UNIQUE KEY uq_hub_coverage (masterlist_id, proposal_id),
        CONSTRAINT fk_hub_coverage_list FOREIGN KEY (masterlist_id) REFERENCES hub_masterlists(id) ON DELETE CASCADE,
        CONSTRAINT fk_hub_coverage_proposal FOREIGN KEY (proposal_id) REFERENCES hub_department_proposals(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_coverage_user FOREIGN KEY (recorded_by_id) REFERENCES users(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_activity_links (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        reference VARCHAR(40) NOT NULL,
        event_id INTEGER NOT NULL,
        proposal_id INTEGER NOT NULL,
        proposal_version INTEGER NOT NULL,
        campus_id INTEGER NOT NULL,
        is_external_agency BOOLEAN NOT NULL DEFAULT 0,
        presidential_approval_reference VARCHAR(120) NULL,
        presidential_approval_date DATE NULL,
        endorsement_reference VARCHAR(120) NULL,
        report_deadline_days INTEGER NOT NULL DEFAULT 5,
        report_due_date DATE NULL,
        report_deadline_note TEXT NULL,
        created_at DATETIME NOT NULL,
        UNIQUE KEY uq_hub_activity_ref (reference),
        UNIQUE KEY uq_hub_activity_event (event_id),
        KEY ix_hub_activity_ref (reference),
        CONSTRAINT fk_hub_activity_event FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE,
        CONSTRAINT fk_hub_activity_proposal FOREIGN KEY (proposal_id) REFERENCES hub_department_proposals(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_activity_campus FOREIGN KEY (campus_id) REFERENCES campuses(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_evidence_templates (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        kind VARCHAR(30) NOT NULL,
        title VARCHAR(160) NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        document JSON NOT NULL,
        is_active BOOLEAN NOT NULL DEFAULT 1,
        created_at DATETIME NOT NULL,
        UNIQUE KEY uq_hub_template_kind_version (kind, version)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_reports (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        reference VARCHAR(40) NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        scope VARCHAR(12) NOT NULL DEFAULT 'quarterly',
        title VARCHAR(200) NOT NULL,
        campus_id INTEGER NOT NULL,
        year INTEGER NOT NULL,
        quarter INTEGER NULL,
        status VARCHAR(16) NOT NULL DEFAULT 'draft',
        replaces_id INTEGER NULL,
        activity_ids JSON NOT NULL,
        form_statuses JSON NOT NULL,
        expected JSON NOT NULL,
        actual JSON NOT NULL,
        frozen JSON NULL,
        calculation_version VARCHAR(30) NULL,
        endorsed_at DATETIME NULL,
        endorsed_by_id INTEGER NULL,
        return_reason TEXT NULL,
        ovprei_reference VARCHAR(120) NULL,
        ovprei_submitted_at DATETIME NULL,
        created_at DATETIME NOT NULL,
        UNIQUE KEY uq_hub_report_ref (reference, version),
        KEY ix_hub_report_ref (reference),
        CONSTRAINT fk_hub_report_campus FOREIGN KEY (campus_id) REFERENCES campuses(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_report_prev FOREIGN KEY (replaces_id) REFERENCES hub_reports(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_report_endorser FOREIGN KEY (endorsed_by_id) REFERENCES users(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_report_items (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        report_id INTEGER NOT NULL,
        activity_id INTEGER NOT NULL,
        category VARCHAR(50) NOT NULL,
        conducted BOOLEAN NOT NULL DEFAULT 0,
        participated BOOLEAN NOT NULL DEFAULT 0,
        evidence_versions JSON NOT NULL,
        UNIQUE KEY uq_hub_report_activity (report_id, activity_id),
        CONSTRAINT fk_hub_item_report FOREIGN KEY (report_id) REFERENCES hub_reports(id) ON DELETE CASCADE,
        CONSTRAINT fk_hub_item_activity FOREIGN KEY (activity_id) REFERENCES events(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_report_exports (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        report_id INTEGER NOT NULL,
        format VARCHAR(8) NOT NULL,
        actor_id INTEGER NULL,
        created_at DATETIME NOT NULL,
        CONSTRAINT fk_hub_export_report FOREIGN KEY (report_id) REFERENCES hub_reports(id) ON DELETE CASCADE,
        CONSTRAINT fk_hub_export_actor FOREIGN KEY (actor_id) REFERENCES users(id) ON DELETE SET NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_workflow_actions (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        reference VARCHAR(40) NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        stage VARCHAR(24) NOT NULL,
        action VARCHAR(80) NOT NULL,
        actor_id INTEGER NULL,
        actor_label VARCHAR(120) NOT NULL DEFAULT 'Department',
        reason TEXT NULL,
        created_at DATETIME NOT NULL,
        KEY ix_hub_action_ref (reference),
        CONSTRAINT fk_hub_action_user FOREIGN KEY (actor_id) REFERENCES users(id) ON DELETE SET NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
END$$
CALL psu_add_simple_hub_20261126()$$
DROP PROCEDURE IF EXISTS psu_add_simple_hub_20261126$$
DELIMITER ;
