-- Additive external roster agency storage. Back up and select the intended database first.
-- Existing groups are not changed; they read as "Unassigned" until an agency is selected.
DELIMITER $$
DROP PROCEDURE IF EXISTS migrate_external_group_agency$$
CREATE PROCEDURE migrate_external_group_agency()
BEGIN
 DECLARE agency_type VARCHAR(64);
 IF DATABASE() IS NULL THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Select the existing application database first'; END IF;
 IF NOT EXISTS(SELECT 1 FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='external_groups')
   OR NOT EXISTS(SELECT 1 FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='partner_agencies') THEN
   SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Existing external roster and agency tables are required';
 END IF;
 SELECT MAX(COLUMN_TYPE) INTO agency_type FROM information_schema.COLUMNS
   WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='partner_agencies' AND COLUMN_NAME='id';
 IF agency_type IS NULL OR agency_type NOT REGEXP '^(tinyint|smallint|mediumint|int|bigint)' THEN
   SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='An integer agency primary key is required';
 END IF;
 IF EXISTS(SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='external_groups' AND COLUMN_NAME IN ('agency_id','unaffiliated'))
   AND (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='external_groups' AND COLUMN_NAME IN ('agency_id','unaffiliated')) <> 2 THEN
   SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Existing external agency storage is incomplete; inspect before retrying';
 END IF;
 SET @agency_ddl=CONCAT('ALTER TABLE external_groups ADD COLUMN agency_id ',agency_type,' NULL,
   ADD COLUMN unaffiliated BOOLEAN NOT NULL DEFAULT 0,
   ADD INDEX ix_external_groups_agency_id (agency_id),
   ADD CONSTRAINT fk_external_groups_agency_id FOREIGN KEY (agency_id) REFERENCES partner_agencies (id) ON DELETE SET NULL');
 PREPARE agency_statement FROM @agency_ddl; EXECUTE agency_statement; DEALLOCATE PREPARE agency_statement;
END$$
CALL migrate_external_group_agency()$$
DROP PROCEDURE migrate_external_group_agency$$
DELIMITER ;
