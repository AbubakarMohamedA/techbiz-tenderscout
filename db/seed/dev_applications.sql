/* =============================================================================
 Module name   : db/seed/dev_applications.sql
 Purpose       : Synthetic applications for local and dev databases only. Never run in UAT or production.
 Description   : Same synthetic subjects as the in-memory driver (citizen-demo-001 has three,
                 citizen-demo-003 has one rejected, citizen-demo-002 has none), so both drivers
                 behave alike (P3 §6.3: no production data outside production).
 Original author : <name or account>
 Original implementation date : yyyy-mm-dd
 Design ref    : D-05 DB-01          Requirements : REQ-TBD
 Unit tests    : none (fixture)
 Hard-coding approval : none (synthetic data)
 Sample execute:
   psql -v ON_ERROR_STOP=1 -f db/seed/dev_applications.sql

 CHANGE CONTROL LIST
 Date       | Author | Change ID | Reason   | Description
 yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
============================================================================= */

INSERT INTO core.application (reference, applicant_id, service_code, status_code, submitted_at, created_by, updated_by) VALUES
  ('APP-2026-100001', 'citizen-demo-001', 'SBP', 'APPROVED',  '2026-01-15T09:30:00Z', 'seed', 'seed'),
  ('APP-2026-100002', 'citizen-demo-001', 'BLD', 'IN_REVIEW', '2026-03-02T11:00:00Z', 'seed', 'seed'),
  ('APP-2026-100003', 'citizen-demo-001', 'SBP', 'RECEIVED',  '2026-05-20T07:45:00Z', 'seed', 'seed'),
  ('APP-2026-100004', 'citizen-demo-003', 'BLD', 'REJECTED',  '2026-04-11T13:15:00Z', 'seed', 'seed')
ON CONFLICT (reference) DO NOTHING;
