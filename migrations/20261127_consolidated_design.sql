-- PSU Volunteer Hub: additive consolidated-design fields and tables.
-- MySQL 8+ / MariaDB 10.4+. Back up and select the existing database first.
-- No column or table is dropped; existing records keep their values.
-- Legacy field names are copied into the contract-named fields and retained.
-- DDL commits independently; an interrupted import can leave part applied.
-- Rerunnable. Report status 'superseded' is a VARCHAR value: no enum change.
DELIMITER $$
DROP PROCEDURE IF EXISTS psu_consolidated_add_col_20261127$$
CREATE PROCEDURE psu_consolidated_add_col_20261127(
    IN p_table VARCHAR(64), IN p_column VARCHAR(64), IN p_definition TEXT)
BEGIN
    IF NOT EXISTS(SELECT 1 FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=p_table AND COLUMN_NAME=p_column) THEN
        SET @psu_ddl = CONCAT('ALTER TABLE `', p_table, '` ADD COLUMN `', p_column, '` ', p_definition);
        PREPARE psu_stmt FROM @psu_ddl; EXECUTE psu_stmt; DEALLOCATE PREPARE psu_stmt;
    END IF;
END$$
DROP PROCEDURE IF EXISTS psu_consolidated_backfill_20261127$$
CREATE PROCEDURE psu_consolidated_backfill_20261127(
    IN p_table VARCHAR(64), IN p_target VARCHAR(64), IN p_source VARCHAR(64))
BEGIN
    IF EXISTS(SELECT 1 FROM information_schema.COLUMNS
              WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=p_table AND COLUMN_NAME=p_target)
       AND EXISTS(SELECT 1 FROM information_schema.COLUMNS
              WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=p_table AND COLUMN_NAME=p_source) THEN
        SET @psu_ddl = CONCAT('UPDATE `', p_table, '` SET `', p_target, '` = `', p_source,
                              '` WHERE `', p_target, '` IS NULL AND `', p_source, '` IS NOT NULL');
        PREPARE psu_stmt FROM @psu_ddl; EXECUTE psu_stmt; DEALLOCATE PREPARE psu_stmt;
    END IF;
END$$
DROP PROCEDURE IF EXISTS psu_consolidated_design_20261127$$
CREATE PROCEDURE psu_consolidated_design_20261127()
BEGIN
    IF DATABASE() IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Select the existing PSU database first.';
    END IF;
    IF (SELECT COUNT(*) FROM information_schema.TABLES
        WHERE TABLE_SCHEMA=DATABASE() AND TABLE_TYPE='BASE TABLE'
        AND TABLE_NAME IN ('campuses', 'users', 'events', 'hub_call_memoranda',
            'hub_proposal_calls', 'hub_department_proposals', 'hub_masterlists',
            'hub_approval_records', 'hub_activity_links', 'hub_reports',
            'hub_report_items')) <> 11 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Run the Simple Hub migration first; its tables are required.';
    END IF;

    CREATE TABLE IF NOT EXISTS hub_implementing_units (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        campus_id INTEGER NOT NULL,
        parent_id INTEGER NULL,
        kind VARCHAR(24) NOT NULL,
        name VARCHAR(150) NOT NULL,
        is_verified BOOLEAN NOT NULL DEFAULT 0,
        source VARCHAR(120) NULL,
        created_by_id INTEGER NULL,
        created_at DATETIME NOT NULL,
        KEY ix_hub_unit_campus (campus_id),
        CONSTRAINT fk_hub_unit_campus FOREIGN KEY (campus_id) REFERENCES campuses(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_unit_parent FOREIGN KEY (parent_id) REFERENCES hub_implementing_units(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_unit_user FOREIGN KEY (created_by_id) REFERENCES users(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_proposal_unit_reviews (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        proposal_id INTEGER NOT NULL,
        reviewer_id INTEGER NULL,
        campus_owned BOOLEAN NULL,
        complete BOOLEAN NULL,
        aligned BOOLEAN NULL,
        notes TEXT NULL,
        verified_unit_id INTEGER NULL,
        uncatalogued_unverified BOOLEAN NOT NULL DEFAULT 0,
        created_at DATETIME NOT NULL,
        KEY ix_hub_unit_review_proposal (proposal_id),
        CONSTRAINT fk_hub_unit_review_proposal FOREIGN KEY (proposal_id) REFERENCES hub_department_proposals(id) ON DELETE CASCADE,
        CONSTRAINT fk_hub_unit_review_user FOREIGN KEY (reviewer_id) REFERENCES users(id) ON DELETE RESTRICT,
        CONSTRAINT fk_hub_unit_review_unit FOREIGN KEY (verified_unit_id) REFERENCES hub_implementing_units(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_approval_documents (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        reference VARCHAR(120) NOT NULL,
        document JSON NOT NULL,
        uploaded_by_id INTEGER NULL,
        created_at DATETIME NOT NULL,
        CONSTRAINT fk_hub_approval_document_user FOREIGN KEY (uploaded_by_id) REFERENCES users(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_activity_clearances (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        link_id INTEGER NOT NULL,
        participant_name VARCHAR(150) NOT NULL,
        clearance_reference VARCHAR(120) NULL,
        issued_at DATE NULL,
        KEY ix_hub_clearance_link (link_id),
        CONSTRAINT fk_hub_clearance_link FOREIGN KEY (link_id) REFERENCES hub_activity_links(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_activity_categories (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        activity_id INTEGER NOT NULL,
        group_code VARCHAR(10) NOT NULL,
        code VARCHAR(30) NOT NULL,
        label VARCHAR(120) NOT NULL,
        UNIQUE KEY uq_hub_activity_category (activity_id, code),
        KEY ix_hub_activity_category_activity (activity_id),
        CONSTRAINT fk_hub_activity_category_event FOREIGN KEY (activity_id) REFERENCES events(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_activity_evidence_decisions (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        activity_id INTEGER NOT NULL,
        kind VARCHAR(30) NOT NULL,
        status VARCHAR(20) NOT NULL,
        reason TEXT NULL,
        document JSON NULL,
        decided_by_id INTEGER NULL,
        created_at DATETIME NOT NULL,
        UNIQUE KEY uq_hub_activity_evidence (activity_id, kind),
        CONSTRAINT fk_hub_evidence_decision_event FOREIGN KEY (activity_id) REFERENCES events(id) ON DELETE CASCADE,
        CONSTRAINT fk_hub_evidence_decision_user FOREIGN KEY (decided_by_id) REFERENCES users(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_report_exclusions (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        report_id INTEGER NOT NULL,
        activity_id INTEGER NULL,
        reason TEXT NOT NULL,
        created_at DATETIME NOT NULL,
        KEY ix_hub_report_exclusion_report (report_id),
        CONSTRAINT fk_hub_exclusion_report FOREIGN KEY (report_id) REFERENCES hub_reports(id) ON DELETE CASCADE,
        CONSTRAINT fk_hub_exclusion_event FOREIGN KEY (activity_id) REFERENCES events(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_consolidated_reports (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        reference VARCHAR(40) NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        year INTEGER NOT NULL,
        quarter INTEGER NULL,
        selected_report_ids JSON NOT NULL,
        frozen JSON NULL,
        status VARCHAR(16) NOT NULL DEFAULT 'draft',
        created_by_id INTEGER NULL,
        created_at DATETIME NOT NULL,
        UNIQUE KEY uq_hub_consolidation_ref (reference, version),
        KEY ix_hub_consolidation_ref (reference),
        CONSTRAINT fk_hub_consolidation_user FOREIGN KEY (created_by_id) REFERENCES users(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_ovprei_receipts (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        submission_id INTEGER NOT NULL,
        reference VARCHAR(120) NOT NULL,
        received_at DATETIME NOT NULL,
        document JSON NULL,
        KEY ix_hub_ovprei_receipt_submission (submission_id),
        CONSTRAINT fk_hub_ovprei_receipt_report FOREIGN KEY (submission_id) REFERENCES hub_reports(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_reporting_deadlines (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        campus_id INTEGER NULL,
        year INTEGER NOT NULL,
        quarter INTEGER NULL,
        endorsement_due DATETIME NULL,
        submission_due DATETIME NULL,
        reference VARCHAR(120) NULL,
        created_at DATETIME NOT NULL,
        CONSTRAINT fk_hub_reporting_deadline_campus FOREIGN KEY (campus_id) REFERENCES campuses(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS hub_university_calendars (
        id INTEGER NOT NULL AUTO_INCREMENT PRIMARY KEY,
        reference VARCHAR(120) NOT NULL,
        holidays JSON NOT NULL,
        is_configured BOOLEAN NOT NULL DEFAULT 0,
        document JSON NULL,
        uploaded_by_id INTEGER NULL,
        created_at DATETIME NOT NULL,
        CONSTRAINT fk_hub_calendar_user FOREIGN KEY (uploaded_by_id) REFERENCES users(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CALL psu_consolidated_add_col_20261127('hub_call_memoranda', 'planning_reference', 'JSON NULL');
    CALL psu_consolidated_add_col_20261127('hub_call_memoranda', 'planning_reference_id', 'VARCHAR(120) NULL');
    CALL psu_consolidated_add_col_20261127('hub_call_memoranda', 'university_target', 'INTEGER NULL');
    CALL psu_consolidated_add_col_20261127('hub_proposal_calls', 'campus_commitment', 'INTEGER NULL');
    CALL psu_consolidated_add_col_20261127('hub_department_proposals', 'college', 'VARCHAR(120) NULL');
    CALL psu_consolidated_add_col_20261127('hub_department_proposals', 'department', 'VARCHAR(150) NULL');
    CALL psu_consolidated_add_col_20261127('hub_department_proposals', 'unit_verified', 'BOOLEAN NOT NULL DEFAULT 0');
    CALL psu_consolidated_add_col_20261127('hub_department_proposals', 'uncatalogued', 'BOOLEAN NOT NULL DEFAULT 0');
    CALL psu_consolidated_add_col_20261127('hub_department_proposals', 'return_deadline', 'DATETIME NULL');
    CALL psu_consolidated_add_col_20261127('hub_approval_records', 'approval_identifier', 'VARCHAR(120) NULL');
    CALL psu_consolidated_add_col_20261127('hub_approval_records', 'decision_date', 'DATE NULL');
    CALL psu_consolidated_add_col_20261127('hub_approval_records', 'covered_revision', 'INTEGER NULL');
    CALL psu_consolidated_add_col_20261127('hub_approval_records', 'batch_document_id', 'INTEGER NULL');
    CALL psu_consolidated_add_col_20261127('hub_activity_links', 'campus', 'VARCHAR(120) NULL');
    CALL psu_consolidated_add_col_20261127('hub_activity_links', 'unit', 'VARCHAR(150) NULL');
    CALL psu_consolidated_add_col_20261127('hub_activity_links', 'annual_cycle', 'INTEGER NULL');
    CALL psu_consolidated_add_col_20261127('hub_activity_links', 'participant_clearance', 'JSON NULL');
    CALL psu_consolidated_add_col_20261127('hub_activity_links', 'calendar_reference', 'VARCHAR(120) NULL');
    CALL psu_consolidated_add_col_20261127('hub_reports', 'supersedes_id', 'INTEGER NULL');
    CALL psu_consolidated_add_col_20261127('hub_reports', 'reporting_deadline_reference', 'VARCHAR(120) NULL');
    CALL psu_consolidated_add_col_20261127('hub_reports', 'ovprei_receipt_reference', 'VARCHAR(120) NULL');
    CALL psu_consolidated_add_col_20261127('hub_reports', 'ovprei_receipt_at', 'DATETIME NULL');
    CALL psu_consolidated_add_col_20261127('hub_reports', 'exclusions', 'JSON NULL');
    CALL psu_consolidated_add_col_20261127('hub_reports', 'consolidated', 'BOOLEAN NOT NULL DEFAULT 0');
    CALL psu_consolidated_add_col_20261127('hub_report_items', 'category_codes', 'JSON NULL');
    CALL psu_consolidated_add_col_20261127('hub_report_items', 'beneficiary_encounters', 'INTEGER NULL');
    CALL psu_consolidated_add_col_20261127('hub_report_items', 'distinct_person_supported', 'BOOLEAN NOT NULL DEFAULT 0');

    CALL psu_consolidated_backfill_20261127('hub_call_memoranda', 'planning_reference', 'planning_reference_title');
    CALL psu_consolidated_backfill_20261127('hub_call_memoranda', 'planning_reference_id', 'planning_reference_identifier');
    CALL psu_consolidated_backfill_20261127('hub_call_memoranda', 'university_target', 'university_activity_target');
    CALL psu_consolidated_backfill_20261127('hub_proposal_calls', 'campus_commitment', 'commitment');
    CALL psu_consolidated_backfill_20261127('hub_department_proposals', 'return_deadline', 'correction_deadline');
    CALL psu_consolidated_backfill_20261127('hub_approval_records', 'approval_identifier', 'approval_reference');
    CALL psu_consolidated_backfill_20261127('hub_approval_records', 'decision_date', 'approval_date');
    CALL psu_consolidated_backfill_20261127('hub_approval_records', 'covered_revision', 'proposal_version');
    CALL psu_consolidated_backfill_20261127('hub_approval_records', 'batch_document_id', 'approval_document_id');
    CALL psu_consolidated_backfill_20261127('hub_activity_links', 'annual_cycle', 'cycle_year');
    CALL psu_consolidated_backfill_20261127('hub_report_items', 'category_codes', 'indicator_codes');
END$$
CALL psu_consolidated_design_20261127()$$
DROP PROCEDURE IF EXISTS psu_consolidated_design_20261127$$
DROP PROCEDURE IF EXISTS psu_consolidated_backfill_20261127$$
DROP PROCEDURE IF EXISTS psu_consolidated_add_col_20261127$$
DELIMITER ;
