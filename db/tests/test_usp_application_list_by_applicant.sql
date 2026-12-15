/* =============================================================================
 Module name   : test_usp_application_list_by_applicant
 Purpose       : pgTAP unit tests for core.usp_application_list_by_applicant (UT-201..UT-211).
 Description   : Synthetic fixtures only (no real personal data, P3 §6.3). Runs in one transaction
                 and rolls back. Run by tools/test-db.sh.
 Original author : <name or account>
 Original implementation date : yyyy-mm-dd
 Design ref    : D-05 PRC-001        Requirements : REQ-TBD
 Unit tests    : (this file)
 Hard-coding approval : none (test data)
 Sample execute:
   tools/test-db.sh

 CHANGE CONTROL LIST
 Date       | Author | Change ID | Reason   | Description
 yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
============================================================================= */

BEGIN;
SELECT plan(14);

INSERT INTO core.application (reference, applicant_id, service_code, status_code, submitted_at, created_by, updated_by) VALUES
  ('APP-2026-000001', 'ut-citizen-a', 'SBP', 'RECEIVED',  '2026-01-10T08:00:00Z', 'test', 'test'),
  ('APP-2026-000002', 'ut-citizen-a', 'BLD', 'IN_REVIEW', '2026-02-10T08:00:00Z', 'test', 'test'),
  ('APP-2026-000003', 'ut-citizen-a', 'SBP', 'APPROVED',  '2026-03-10T08:00:00Z', 'test', 'test'),
  ('APP-2026-000004', 'ut-citizen-b', 'SBP', 'REJECTED',  '2026-03-11T08:00:00Z', 'test', 'test');

SELECT is(
  (SELECT count(*)::int FROM core.usp_application_list_by_applicant('ut-citizen-a', 'corr-ut-201', 'en', 10)),
  3, 'UT-201 returns only the caller''s own applications');

SELECT results_eq(
  $$SELECT reference FROM core.usp_application_list_by_applicant('ut-citizen-a', 'corr-ut-202', 'en', 10)$$,
  $$VALUES ('APP-2026-000003'::varchar), ('APP-2026-000002'), ('APP-2026-000001')$$,
  'UT-202 newest first');

SELECT results_eq(
  $$SELECT reference FROM core.usp_application_list_by_applicant('ut-citizen-a', 'corr-ut-203', 'en', 10,
      '2026-02-10T08:00:00Z', (SELECT application_id FROM core.application WHERE reference = 'APP-2026-000002'))$$,
  $$VALUES ('APP-2026-000001'::varchar)$$,
  'UT-203 keyset cursor returns the rows after the cursor');

SELECT is(
  (SELECT count(*)::int FROM core.usp_application_list_by_applicant('ut-citizen-a', 'corr-ut-204', 'en', 2)),
  2, 'UT-204 honours p_limit');

SELECT is(
  (SELECT service_name FROM core.usp_application_list_by_applicant('ut-citizen-a', 'corr-ut-205', 'sw', 1)),
  'Kibali cha biashara'::varchar, 'UT-205 Kiswahili service name');

SELECT is(
  (SELECT status FROM core.usp_application_list_by_applicant('ut-citizen-a', 'corr-ut-206', 'en', 1)),
  'approved'::varchar, 'UT-206 status is the contract api_code');

SELECT throws_ok(
  $$SELECT * FROM core.usp_application_list_by_applicant('ut-citizen-a', 'corr-ut-207', 'fr', 10)$$,
  '22023', NULL, 'UT-207 unsupported language rejected');

SELECT throws_ok(
  $$SELECT * FROM core.usp_application_list_by_applicant('ut-citizen-a', 'corr-ut-208', 'en', 0)$$,
  '22023', NULL, 'UT-208a limit 0 rejected');

SELECT throws_ok(
  $$SELECT * FROM core.usp_application_list_by_applicant('ut-citizen-a', 'corr-ut-208', 'en', 102)$$,
  '22023', NULL, 'UT-208b limit above 101 rejected');

SELECT throws_ok(
  $$SELECT * FROM core.usp_application_list_by_applicant('ut-citizen-a', 'corr-ut-209', 'en', 10, now(), NULL)$$,
  '22023', NULL, 'UT-209 half a cursor rejected');

SELECT throws_ok(
  $$SELECT * FROM core.usp_application_list_by_applicant(NULL, 'corr-ut-211', 'en', 10)$$,
  '22023', NULL, 'UT-211a missing session user rejected');

SELECT throws_ok(
  $$SELECT * FROM core.usp_application_list_by_applicant('ut-citizen-a', '', 'en', 10)$$,
  '22023', NULL, 'UT-211b empty correlation ID rejected');

SELECT is(
  (SELECT row_count FROM audit.data_access WHERE correlation_id = 'corr-ut-204'),
  2, 'UT-210a audit row records the row count');

SELECT is(
  (SELECT session_user_id || '/' || action || '/' || procedure_name FROM audit.data_access WHERE correlation_id = 'corr-ut-201'),
  'ut-citizen-a/READ/core.usp_application_list_by_applicant', 'UT-210b audit row records who, what and which procedure');

SELECT * FROM finish(true);
ROLLBACK;
