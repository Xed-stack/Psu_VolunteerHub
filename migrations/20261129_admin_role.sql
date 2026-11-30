-- Add the existing Admin-only account type without changing existing role values.
-- Apply only after the database backup and migration rehearsal.
-- MySQL 8+ / MariaDB 10.4+; selecting the database is required.
DELIMITER $$
DROP PROCEDURE IF EXISTS psu_add_admin_role_20261129$$
CREATE PROCEDURE psu_add_admin_role_20261129()
BEGIN
    DECLARE role_type TEXT;
    IF DATABASE() IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Select the existing PSU database first.';
    END IF;
    SELECT COLUMN_TYPE INTO role_type
      FROM information_schema.COLUMNS
     WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='users' AND COLUMN_NAME='role';
    IF role_type IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='The users.role column is required.';
    END IF;
    IF role_type LIKE 'enum(%' AND role_type NOT LIKE '%''admin''%' THEN
        ALTER TABLE users MODIFY COLUMN role
            ENUM('volunteer', 'coordinator', 'director', 'admin') NULL DEFAULT 'volunteer';
    END IF;
END$$
CALL psu_add_admin_role_20261129()$$
DROP PROCEDURE psu_add_admin_role_20261129$$
DELIMITER ;
