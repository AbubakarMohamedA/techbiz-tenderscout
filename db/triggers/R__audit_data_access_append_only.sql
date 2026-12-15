/* =============================================================================
 Module name   : audit.tr_data_access_append_only
 Purpose       : Keep audit.data_access append-only.
 Description   : BEFORE UPDATE OR DELETE, for each row, call audit.fn_block_change(), and a
                 statement-level BEFORE TRUNCATE trigger for the same reason (P3 §6.4; S3-OPS-06).
                 Repeatable: dropped and re-created on every migration run.
 Original author : <name or account>
 Original implementation date : yyyy-mm-dd
 Design ref    : D-05 TR-001         Requirements : REQ-TBD
 Unit tests    : db/tests/test_privileges.sql (UT-245, UT-246)
 Hard-coding approval : none
 Sample execute:
   (fires automatically)

 CHANGE CONTROL LIST
 Date       | Author | Change ID | Reason   | Description
 yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
============================================================================= */

SET LOCAL client_min_messages = warning;  -- hide "does not exist, skipping" on the first run

DROP TRIGGER IF EXISTS tr_data_access_append_only ON audit.data_access;
CREATE TRIGGER tr_data_access_append_only
    BEFORE UPDATE OR DELETE ON audit.data_access
    FOR EACH ROW EXECUTE FUNCTION audit.fn_block_change();

DROP TRIGGER IF EXISTS tr_data_access_no_truncate ON audit.data_access;
CREATE TRIGGER tr_data_access_no_truncate
    BEFORE TRUNCATE ON audit.data_access
    FOR EACH STATEMENT EXECUTE FUNCTION audit.fn_block_change();
