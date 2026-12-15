/* =============================================================================
 Module name   : core.usp_health_ping
 Purpose       : Readiness probe: proves the connection and the service login's EXECUTE right.
 Description   : Returns true. Reads no data, so no session information is needed (Annex 9 allows
                 this for non-sensitive calls, Std Annex 9, p.141). Called by /health/ready.
 Original author : <name or account>
 Original implementation date : yyyy-mm-dd
 Design ref    : D-05 PRC-020        Requirements : REQ-TBD
 Unit tests    : db/tests/test_privileges.sql (UT-243)
 Hard-coding approval : none
 Sample execute:
   SELECT core.usp_health_ping();

 CHANGE CONTROL LIST
 Date       | Author | Change ID | Reason   | Description
 yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
============================================================================= */

CREATE OR REPLACE FUNCTION core.usp_health_ping()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$ SELECT true $$;

REVOKE ALL ON FUNCTION core.usp_health_ping() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION core.usp_health_ping() TO :"app_role";
