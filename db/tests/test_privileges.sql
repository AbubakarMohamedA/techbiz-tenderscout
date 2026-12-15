/* =============================================================================
 Module name   : test_privileges
 Purpose       : pgTAP tests for least privilege and the append-only audit table (UT-240..UT-247).
 Description   : The service login (:app_role) has no table rights, EXECUTE only on its functions,
                 and PUBLIC has nothing (P3 §6.4; 3D §4.4 item 4; S3-SEC-23). SECURITY DEFINER
                 functions pin search_path. Audit rows cannot be changed (S3-OPS-06).
                 Not wrapped in a transaction: UT-244 needs a real error as the service login.
 Original author : <name or account>
 Original implementation date : yyyy-mm-dd
 Design ref    : D-05 DB-00, DB-01   Requirements : REQ-TBD
 Unit tests    : (this file)
 Hard-coding approval : none
 Sample execute:
   tools/test-db.sh

 CHANGE CONTROL LIST
 Date       | Author | Change ID | Reason   | Description
 yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
============================================================================= */

SELECT plan(10);

SELECT ok(NOT EXISTS (
  SELECT 1 FROM pg_tables
   WHERE schemaname IN ('ref', 'core', 'audit', 'meta')
     AND has_table_privilege(:'app_role', format('%I.%I', schemaname, tablename),
                             'SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER')),
  'UT-240 service login has no table rights');

SELECT ok(
  has_function_privilege(:'app_role', 'core.usp_application_list_by_applicant(varchar, varchar, varchar, integer, timestamptz, bigint, uuid)', 'EXECUTE')
  AND has_function_privilege(:'app_role', 'core.usp_health_ping()', 'EXECUTE'),
  'UT-241a service login can execute its two functions');

SELECT ok(NOT has_function_privilege(:'app_role', 'audit.fn_block_change()', 'EXECUTE'),
  'UT-241b service login cannot execute the trigger function');

SELECT ok(NOT EXISTS (
  SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace,
         aclexplode(coalesce(p.proacl, acldefault('f', p.proowner))) a
   WHERE n.nspname IN ('ref', 'core', 'audit') AND a.grantee = 0),
  'UT-241c PUBLIC cannot execute any kit function');

SELECT ok(NOT EXISTS (
  SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
   WHERE n.nspname IN ('ref', 'core', 'audit') AND p.prosecdef
     AND NOT coalesce('search_path=pg_catalog, pg_temp' = ANY (p.proconfig), false)),
  'UT-242 every SECURITY DEFINER function pins search_path');

SELECT ok((SELECT 'statement_timeout=5s' = ANY (rolconfig) FROM pg_roles WHERE rolname = :'app_role'),
  'UT-247 service login has statement_timeout 5s');

-- UT-243: as the service login, the health function works.
SET ROLE :"app_role";
SELECT core.usp_health_ping() AS ping_ok \gset
RESET ROLE;
SELECT ok(:'ping_ok' = 't', 'UT-243 service login can call core.usp_health_ping()');

-- UT-244: as the service login, reading a table directly is refused (psql prints the expected error).
\set ON_ERROR_STOP 0
SET ROLE :"app_role";
SELECT count(*) FROM core.application;
RESET ROLE;
\set ON_ERROR_STOP 1
SELECT is(:'LAST_ERROR_SQLSTATE'::text, '42501'::text, 'UT-244 service login cannot read core.application directly');

INSERT INTO audit.data_access (session_user_id, correlation_id, procedure_name, action, object_type, row_count)
VALUES ('ut', 'corr-ut-245', 'test', 'READ', 'test', 0);

SELECT throws_ok($$UPDATE audit.data_access SET row_count = 1 WHERE correlation_id = 'corr-ut-245'$$,
  '42501', NULL, 'UT-245 audit rows cannot be updated');

SELECT throws_ok($$DELETE FROM audit.data_access WHERE correlation_id = 'corr-ut-245'$$,
  '42501', NULL, 'UT-246 audit rows cannot be deleted');

SELECT * FROM finish(true);
