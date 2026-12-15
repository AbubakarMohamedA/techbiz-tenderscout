/* =============================================================================
 Module name   : <schema>.usp_<entity>_<create|update|delete>   (copy to db/procedures/R__...sql)
 Purpose       : <one line>
 Description   : Template for a CHANGE procedure (insert, update or delete). Same rules as
                 usp_select_template.sql, plus:
                 - UPDATE and DELETE take p_row_version and fail with SQLSTATE 40001 when it does not
                   match (optimistic concurrency; the API maps it to 409/412);
                 - set updated_at, updated_by and row_version + 1 on every UPDATE (P3 §6.1);
                 - audit with action CREATE, UPDATE or DELETE;
                 - prefer soft delete (a status or deleted_at column) where records must be retained
                   (Data Protection Act 2019 retention rules; record the choice in D-05).
 Original author : <name or account>
 Original implementation date : yyyy-mm-dd
 Design ref    : D-05 PRC-nnn        Requirements : REQ-nnn
 Unit tests    : db/tests/test_usp_<entity>_<action>.sql (UT-nnn)
 Hard-coding approval : HC-nnn or none
 Sample execute:
   SELECT <schema>.usp_<entity>_update('<user>', '<correlation-id>', 42, 3, '<new value>');

 CHANGE CONTROL LIST
 Date       | Author | Change ID | Reason | Description
 yyyy-mm-dd | <name> | CR-nnnn   | <why>  | <what>
============================================================================= */

CREATE OR REPLACE FUNCTION <schema>.usp_<entity>_update(
    p_session_user_id varchar,  -- authenticated user (Annex 9 session information)
    p_correlation_id  varchar,  -- request ID
    p_id              bigint,   -- row to change
    p_row_version     bigint,   -- version the caller read
    p_value           varchar   -- new value
)
RETURNS bigint  -- the new row version
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
    v_new_version bigint;  -- returned to the caller (ETag)
BEGIN
    IF p_session_user_id IS NULL OR p_correlation_id IS NULL OR p_id IS NULL OR p_row_version IS NULL THEN
        RAISE EXCEPTION 'required parameter missing' USING ERRCODE = '22023';
    END IF;
    IF p_value IS NULL OR length(p_value) NOT BETWEEN 1 AND 200 THEN
        RAISE EXCEPTION 'p_value must be 1..200 characters' USING ERRCODE = '22023';
    END IF;

    UPDATE <schema>.<table>
       SET <column> = p_value, updated_at = now(), updated_by = p_session_user_id, row_version = row_version + 1
     WHERE <id_column> = p_id AND <owner_column> = p_session_user_id AND row_version = p_row_version
    RETURNING row_version INTO v_new_version;

    IF v_new_version IS NULL THEN
        RAISE EXCEPTION 'row changed or not found' USING ERRCODE = '40001';
    END IF;

    INSERT INTO audit.data_access (session_user_id, correlation_id, procedure_name, action, object_type, row_count)
    VALUES (p_session_user_id, p_correlation_id, '<schema>.usp_<entity>_update', 'UPDATE', '<entity>', 1);

    RETURN v_new_version;
END;
$$;

REVOKE ALL ON FUNCTION <schema>.usp_<entity>_update(varchar, varchar, bigint, bigint, varchar) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION <schema>.usp_<entity>_update(varchar, varchar, bigint, bigint, varchar) TO :"app_role";
