-- ==========================================================================
-- Step 1: create the application user and database.
-- Run ONCE as the postgres superuser (Windows PowerShell):
--   psql -U postgres -f database/create_database.sql
-- If you see "role ... already exists" or "database ... already exists",
-- it was already created earlier - that is fine.
-- ==========================================================================
CREATE ROLE healthcare_user WITH LOGIN PASSWORD 'healthcare_pass';
CREATE DATABASE healthcare_db OWNER healthcare_user ENCODING 'UTF8';
GRANT ALL PRIVILEGES ON DATABASE healthcare_db TO healthcare_user;
