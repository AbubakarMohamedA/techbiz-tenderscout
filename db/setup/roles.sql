/* =============================================================================
 Module name   : db/setup/roles.sql
 Purpose       : Create the service's two database logins, once per environment (DBA task).
 Description   : citizen_api_owner owns the schemas and functions and is used only by the
                 pipeline (tools/db-migrate.sh). citizen_api_app is the service login: it gets
                 EXECUTE on its own functions only, no table rights (P3 §5, §6.4; 3D §4.4 item 4;
                 S3-SEC-23). Passwords are NOT set here: the DBA sets them from the secrets manager
                 (S3-SEC-27). statement_timeout bounds every call (S3-SEC-16).
                 Run with psql as a role that has CREATEROLE:
                   psql -v ON_ERROR_STOP=1 -v app_role=citizen_api_app -v owner_role=citizen_api_owner -f db/setup/roles.sql
 Original author : <name or account>
 Original implementation date : yyyy-mm-dd
 Design ref    : D-05 DB-00          Requirements : REQ-TBD
 Unit tests    : db/tests/test_privileges.sql (UT-240..UT-246)
 Hard-coding approval : HC-003 (statement_timeout 5 s)
 Sample execute:
   psql -v app_role=citizen_api_app -v owner_role=citizen_api_owner -f db/setup/roles.sql

 CHANGE CONTROL LIST
 Date       | Author | Change ID | Reason   | Description
 yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
============================================================================= */

-- Pipeline login: owns schema objects; never used by the running service.
CREATE ROLE :"owner_role" LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;

-- Service login: EXECUTE rights only (granted per function by the migrations).
CREATE ROLE :"app_role" LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;

-- Bound every statement the service runs. D-14: HC-003.
ALTER ROLE :"app_role" SET statement_timeout = '5s';

-- Then, as the DBA, from the secrets manager (never in this file or the repository):
--   ALTER ROLE citizen_api_app PASSWORD '<from the secrets manager>';
--   ALTER ROLE citizen_api_owner PASSWORD '<from the secrets manager>';
--   GRANT CREATE ON DATABASE <database> TO citizen_api_owner;
-- and require TLS for both logins in pg_hba.conf (hostssl only; S3-SEC-26).
