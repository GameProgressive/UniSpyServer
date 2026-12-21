-- DROP EXPRESSION keeps the existing stored values and indexes.
ALTER TABLE gamespy.gcd_keys
    ALTER COLUMN key_hash DROP EXPRESSION IF EXISTS,
    ALTER COLUMN cd_key DROP NOT NULL;
ALTER TABLE gamespy.arcade_service_files
    ALTER COLUMN md5 DROP EXPRESSION IF EXISTS,
    ALTER COLUMN md5 SET NOT NULL;
