-- PSU Volunteer Hub: catalogue and proposal-storage update.
-- MySQL 8+ / MariaDB 10.4+ (including XAMPP). Select the existing database first.
-- Back up before importing. Requires CREATE/ALTER TABLE and routine privileges.
-- This is an incremental update, not a full database dump or an initialization.
-- DDL commits independently: an interrupted import can leave some additions applied.
-- Existing records, archived choices, and edited interest-skill mappings are retained.

DELIMITER $$
DROP PROCEDURE IF EXISTS psu_update_catalogue_proposals_20261122$$
CREATE PROCEDURE psu_update_catalogue_proposals_20261122()
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    IF DATABASE() IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Select the existing PSU database before importing this update.';
    END IF;
    IF (SELECT COUNT(*) FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE'
        AND TABLE_NAME IN ('events', 'partner_agencies', 'skills', 'interests', 'activity_categories')) <> 5 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Existing PSU activity, agency, skill, interest and category tables are required. No application tables changed.';
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE()
        AND TABLE_NAME IN ('events', 'partner_agencies', 'skills', 'interests', 'activity_categories')
        AND ENGINE <> 'InnoDB') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Existing PSU parent tables must use InnoDB. Review the schema before updating.';
    END IF;
    IF (SELECT COUNT(*) FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ('events', 'partner_agencies', 'skills', 'interests')
        AND COLUMN_NAME = 'id' AND DATA_TYPE = 'int' AND COLUMN_TYPE NOT LIKE '%unsigned%') <> 4 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Parent IDs do not match the supported PSU schema. Review the schema before updating.';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'skills' AND COLUMN_NAME = 'is_active') THEN
        ALTER TABLE skills ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'activity_categories' AND COLUMN_NAME = 'is_active') THEN
        ALTER TABLE activity_categories ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1;
    END IF;

    CREATE TABLE IF NOT EXISTS interest_skills (
        interest_id INTEGER NOT NULL,
        skill_id INTEGER NOT NULL,
        PRIMARY KEY (interest_id, skill_id),
        FOREIGN KEY (interest_id) REFERENCES interests(id) ON DELETE CASCADE,
        FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS catalogue_revisions (
        version VARCHAR(50) NOT NULL PRIMARY KEY
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS activity_proposals (
        event_id INTEGER NOT NULL PRIMARY KEY,
        agency_id INTEGER NULL,
        schema_version INTEGER NOT NULL,
        content JSON NOT NULL,
        capture JSON NOT NULL,
        publishing_snapshot JSON NOT NULL,
        partnership_document JSON NULL,
        FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE RESTRICT,
        FOREIGN KEY (agency_id) REFERENCES partner_agencies(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    -- Used before catalogue seeding so a partial/custom table is reported explicitly.
    IF (SELECT COUNT(*) FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'activity_proposals'
        AND COLUMN_NAME IN ('event_id', 'agency_id', 'schema_version', 'content', 'capture', 'publishing_snapshot', 'partnership_document')) <> 7
        OR (SELECT COUNT(*) FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'interest_skills'
        AND COLUMN_NAME IN ('interest_id', 'skill_id')) <> 2
        OR NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'catalogue_revisions' AND COLUMN_NAME = 'version') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'An existing proposal/catalogue table has an incompatible structure. No existing table was replaced.';
    END IF;

    START TRANSACTION;
    INSERT INTO activity_categories (name, is_active)
    SELECT 'General', 1 WHERE NOT EXISTS (SELECT 1 FROM activity_categories WHERE name = 'General');

    IF NOT EXISTS (SELECT 1 FROM catalogue_revisions WHERE version = 'managed-catalogue-v1') THEN
        INSERT INTO interest_skills (interest_id, skill_id)
        SELECT DISTINCT i.id, s.id
        FROM (
            SELECT 'Environment' AS interest_name, 'Environmental Conservation' AS skill_name
            UNION ALL SELECT 'Environment', 'Agriculture/Farming'
            UNION ALL SELECT 'Education & Literacy', 'Teaching/Tutoring'
            UNION ALL SELECT 'Education & Literacy', 'Communication/Public Speaking'
            UNION ALL SELECT 'Education & Literacy', 'Languages/Translation'
            UNION ALL SELECT 'Health & Wellness', 'Medical/First Aid'
            UNION ALL SELECT 'Health & Wellness', 'Counseling/Psychology'
            UNION ALL SELECT 'Community Development', 'Organizational/Management'
            UNION ALL SELECT 'Community Development', 'Communication/Public Speaking'
            UNION ALL SELECT 'Community Development', 'Creative Arts/Design'
            UNION ALL SELECT 'Disaster Response', 'Disaster Response'
            UNION ALL SELECT 'Disaster Response', 'Medical/First Aid'
            UNION ALL SELECT 'Disaster Response', 'Engineering/Construction'
            UNION ALL SELECT 'Technology & Digital', 'IT/Computer Skills'
            UNION ALL SELECT 'Technology & Digital', 'Engineering/Construction'
            UNION ALL SELECT 'Technology & Digital', 'Creative Arts/Design'
            UNION ALL SELECT 'Arts & Culture', 'Creative Arts/Design'
            UNION ALL SELECT 'Arts & Culture', 'Communication/Public Speaking'
            UNION ALL SELECT 'Sports & Recreation', 'Organizational/Management'
            UNION ALL SELECT 'Sports & Recreation', 'Communication/Public Speaking'
        ) AS configured
        JOIN interests AS i ON i.name = configured.interest_name
        JOIN skills AS s ON s.name = configured.skill_name
        WHERE NOT EXISTS (SELECT 1 FROM interest_skills AS existing
            WHERE existing.interest_id = i.id AND existing.skill_id = s.id);
        INSERT INTO catalogue_revisions (version) VALUES ('managed-catalogue-v1');
    END IF;
    COMMIT;

    SELECT DATABASE() AS updated_database,
        'Catalogue and proposal storage ready. Existing activities and drafts retained.' AS result;
END$$
CALL psu_update_catalogue_proposals_20261122()$$
DROP PROCEDURE psu_update_catalogue_proposals_20261122$$
DELIMITER ;
