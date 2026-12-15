/* =============================================================================
 Module name   : audit.fn_block_change
 Purpose       : Trigger function that rejects UPDATE and DELETE on an append-only table.
 Description   : Raises SQLSTATE 42501 (insufficient privilege) naming the table and operation.
                 Used by audit.tr_data_access_append_only so audit rows cannot be altered, even
                 by the owner role, without first dropping the trigger in a reviewed migration
                 (P3 §6.4; S3-OPS-06).
 Original author : <name or account>
 Original implementation date : yyyy-mm-dd
 Design ref    : D-05 FN-001         Requirements : REQ-TBD
 Unit tests    : db/tests/test_privileges.sql (UT-245, UT-246)
 Hard-coding approval : none
 Sample execute:
   (trigger function; fired by UPDATE or DELETE on audit.data_access)

 CHANGE CONTROL LIST
 Date       | Author | Change ID | Reason   | Description
 yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
============================================================================= */

CREATE OR REPLACE FUNCTION audit.fn_block_change()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pg_temp
AS $$
BEGIN
    RAISE EXCEPTION '% on %.% is not allowed: append-only table', TG_OP, TG_TABLE_SCHEMA, TG_TABLE_NAME
        USING ERRCODE = '42501';
END;
$$;

REVOKE ALL ON FUNCTION audit.fn_block_change() FROM PUBLIC;
