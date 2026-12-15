/* =============================================================================
 Module name   : <schema>.usp_<entity>_<action>        (copy to db/procedures/R__<schema>_usp_<entity>_<action>.sql)
 Purpose       : <one line>
 Description   : Template for a READ procedure (Std Annex 9; P3 §6; 3D §4.4). Rules:
                 - first two parameters are the session user and the correlation ID (Annex 9);
                   batch runs also pass p_batch_run_id;
                 - validate every input and RAISE ... USING ERRCODE = '22023' (Std p.146);
                 - filter by the session user for any per-person data (S3-SEC-11);
                 - one audit.data_access row for personal data (S3-OPS-06);
                 - SECURITY DEFINER + fixed search_path; REVOKE from PUBLIC; GRANT EXECUTE to :"app_role" only;
                 - no dynamic SQL; if unavoidable use format('%I', ...) and USING, never concatenation.
 Original author : <name or account>
 Original implementation date : yyyy-mm-dd
 Design ref    : D-05 PRC-nnn        Requirements : REQ-nnn
 Unit tests    : db/tests/test_usp_<entity>_<action>.sql (UT-nnn)
 Hard-coding approval : HC-nnn or none
 Sample execute:
   SELECT * FROM <schema>.usp_<entity>_<action>('<user>', '<correlation-id>', ...);

 CHANGE CONTROL LIST
 Date       | Author | Change ID | Reason | Description
 yyyy-mm-dd | <name> | CR-nnnn   | <why>  | <what>
============================================================================= */

CREATE OR REPLACE FUNCTION <schema>.usp_<entity>_<action>(
    p_session_user_id varchar,  -- authenticated user (Annex 9 session information)
    p_correlation_id  varchar,  -- request ID
    p_id              bigint    -- <what it is>
)
RETURNS TABLE (<column> <type>)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
#variable_conflict use_column
DECLARE
    v_rows integer;  -- rows returned
BEGIN
    IF p_session_user_id IS NULL OR p_correlation_id IS NULL OR p_id IS NULL THEN
        RAISE EXCEPTION 'required parameter missing' USING ERRCODE = '22023';
    END IF;

    RETURN QUERY
        SELECT t.<column> FROM <schema>.<table> t
         WHERE t.<id_column> = p_id AND t.<owner_column> = p_session_user_id;
    GET DIAGNOSTICS v_rows = ROW_COUNT;

    INSERT INTO audit.data_access (session_user_id, correlation_id, procedure_name, action, object_type, row_count)
    VALUES (p_session_user_id, p_correlation_id, '<schema>.usp_<entity>_<action>', 'READ', '<entity>', v_rows);
END;
$$;

REVOKE ALL ON FUNCTION <schema>.usp_<entity>_<action>(varchar, varchar, bigint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION <schema>.usp_<entity>_<action>(varchar, varchar, bigint) TO :"app_role";
