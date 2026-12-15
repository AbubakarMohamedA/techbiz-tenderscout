/* =============================================================================
 Module name   : V0002__seed_reference_data
 Purpose       : Reference data for application statuses and services, in English and Kiswahili.
 Description   : Code lists live in tables, not in code (3D §4.10; P3 §6.1). The api_code values
                 are the status enum of the contract (api/openapi.yaml). The service rows are
                 examples: replace them with the MCDA's service catalogue. A Kiswahili speaker
                 reviews the labels before release (3D §4.8).
 Original author : <name or account>
 Original implementation date : yyyy-mm-dd
 Design ref    : D-05 DB-02          Requirements : REQ-TBD
 Unit tests    : db/tests/test_usp_application_list_by_applicant.sql (UT-204)
 Hard-coding approval : HC-005 (seed values)
 Sample execute:
   SELECT status_code, api_code, label_sw FROM ref.application_status;

 CHANGE CONTROL LIST
 Date       | Author | Change ID | Reason   | Description
 yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
============================================================================= */

INSERT INTO ref.application_status (status_code, api_code, label_en, label_sw, created_by, updated_by) VALUES
    ('RECEIVED',  'received', 'Received',  'Imepokelewa',   'migration', 'migration'),
    ('IN_REVIEW', 'inReview', 'In review', 'Inakaguliwa',   'migration', 'migration'),
    ('APPROVED',  'approved', 'Approved',  'Imeidhinishwa', 'migration', 'migration'),
    ('REJECTED',  'rejected', 'Rejected',  'Imekataliwa',   'migration', 'migration');

INSERT INTO ref.service (service_code, name_en, name_sw, created_by, updated_by) VALUES
    ('SBP', 'Single business permit', 'Kibali cha biashara', 'migration', 'migration'),
    ('BLD', 'Building permit',        'Kibali cha ujenzi',   'migration', 'migration');
