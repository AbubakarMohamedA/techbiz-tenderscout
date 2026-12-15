/* =============================================================================
 Module name   : core.usp_application_list_by_applicant
 Purpose       : List the session user's applications, newest first, one page at a time.
 Description   : Returns only rows whose applicant_id equals p_session_user_id: the object-level
                 check for a list (S3-SEC-11). Keyset paging after (p_after_submitted_at,
                 p_after_id). service_name in p_language ('en' or 'sw'); status is the contract
                 value from ref.application_status.api_code. Writes one audit.data_access row
                 (READ) with the session and correlation IDs (P3 §6.4). Raises SQLSTATE 22023
                 on invalid input (server-side validation, Std p.146).
                 SECURITY DEFINER with a fixed search_path: the service login needs only EXECUTE.
 Original author : <name or account>
 Original implementation date : yyyy-mm-dd
 Design ref    : D-05 PRC-001        Requirements : REQ-TBD
 Unit tests    : db/tests/test_usp_application_list_by_applicant.sql (UT-201..UT-210)
 Hard-coding approval : HC-002 (p_limit ceiling 101 = maximum page size 100 + 1)
 Sample execute:
   SELECT * FROM core.usp_application_list_by_applicant(
       'citizen-demo-001', '3f2504e0-4f89-41d3-9a0c-0305e82c3301', 'sw', 21, NULL, NULL, NULL);

 CHANGE CONTROL LIST
 Date       | Author | Change ID | Reason   | Description
 yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
============================================================================= */

CREATE OR REPLACE FUNCTION core.usp_application_list_by_applicant(
    p_session_user_id    varchar,              -- authenticated citizen (Annex 9 session information); also the row filter
    p_correlation_id     varchar,              -- request ID, for the audit row and log correlation
    p_language           varchar,              -- 'en' or 'sw': language of service_name
    p_limit              integer,              -- rows wanted (the caller asks page size + 1)
    p_after_submitted_at timestamptz DEFAULT NULL, -- keyset cursor: submitted_at of the previous page's last row
    p_after_id           bigint      DEFAULT NULL, -- keyset cursor: application_id of that row
    p_batch_run_id       uuid        DEFAULT NULL  -- set only for batch runs (Annex 9)
)
RETURNS TABLE (
    application_id bigint,
    reference      varchar,
    service_name   varchar,
    status         varchar,
    submitted_at   timestamptz
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
#variable_conflict use_column
DECLARE
    v_rows integer;  -- rows returned, recorded in the audit row
BEGIN
    -- 1. Validate inputs (server-side validation: Std p.146)
    IF p_session_user_id IS NULL OR length(p_session_user_id) = 0 OR length(p_session_user_id) > 64 THEN
        RAISE EXCEPTION 'p_session_user_id is required' USING ERRCODE = '22023';
    END IF;
    IF p_correlation_id IS NULL OR length(p_correlation_id) = 0 OR length(p_correlation_id) > 64 THEN
        RAISE EXCEPTION 'p_correlation_id is required' USING ERRCODE = '22023';
    END IF;
    IF p_language IS NULL OR p_language NOT IN ('en', 'sw') THEN
        RAISE EXCEPTION 'p_language must be en or sw' USING ERRCODE = '22023';
    END IF;
    IF p_limit IS NULL OR p_limit < 1 OR p_limit > 101 THEN  -- D-14: HC-002
        RAISE EXCEPTION 'p_limit must be 1..101' USING ERRCODE = '22023';
    END IF;
    IF (p_after_submitted_at IS NULL) <> (p_after_id IS NULL) THEN
        RAISE EXCEPTION 'cursor needs both p_after_submitted_at and p_after_id' USING ERRCODE = '22023';
    END IF;

    -- 2. Read the caller's own rows only, newest first, after the cursor
    RETURN QUERY
        SELECT a.application_id,
               a.reference,
               CASE WHEN p_language = 'sw' THEN s.name_sw ELSE s.name_en END,
               st.api_code,
               a.submitted_at
          FROM core.application a
          JOIN ref.service s             ON s.service_code = a.service_code
          JOIN ref.application_status st ON st.status_code = a.status_code
         WHERE a.applicant_id = p_session_user_id
           AND (p_after_id IS NULL OR (a.submitted_at, a.application_id) < (p_after_submitted_at, p_after_id))
         ORDER BY a.submitted_at DESC, a.application_id DESC
         LIMIT p_limit;
    GET DIAGNOSTICS v_rows = ROW_COUNT;

    -- 3. Audit the read of personal data (who, when, under which request)
    INSERT INTO audit.data_access (session_user_id, correlation_id, batch_run_id, procedure_name, action, object_type, row_count)
    VALUES (p_session_user_id, p_correlation_id, p_batch_run_id, 'core.usp_application_list_by_applicant', 'READ', 'application', v_rows);
END;
$$;

REVOKE ALL ON FUNCTION core.usp_application_list_by_applicant(varchar, varchar, varchar, integer, timestamptz, bigint, uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION core.usp_application_list_by_applicant(varchar, varchar, varchar, integer, timestamptz, bigint, uuid) TO :"app_role";
