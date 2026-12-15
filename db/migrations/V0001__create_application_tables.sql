/* =============================================================================
 Module name   : V0001__create_application_tables
 Purpose       : Schemas and tables for the "My applications" slice.
 Description   : ref (reference data), core (business data and batch runs) and audit (append-only
                 data-access log). No token table: the service validates the IdP's access tokens
                 and stores none (S3-IAM-01). Every table has a primary key, audit
                 columns and a row version (P3 §6.1). Status and service lists are reference tables,
                 not code (3D §4.10). applicant_id is the IdP subject: no name or ID number is
                 stored here. PUBLIC gets no rights on any schema; the service login gets USAGE on
                 the schemas whose functions it calls, and no table rights at all (P3 §6.4).
                 Applied once by tools/db-migrate.sh (psql variable :app_role); never edited after
                 release: later changes are new V files (P3 §6.2, expand → migrate → contract).
 Original author : <name or account>
 Original implementation date : yyyy-mm-dd
 Design ref    : D-05 DB-01          Requirements : REQ-TBD
 Unit tests    : db/tests/test_privileges.sql (UT-240..UT-246)
 Hard-coding approval : none
 Sample execute:
   tools/db-migrate.sh   (applies V0001, V0002, then the R__ functions, procedures and triggers)

 CHANGE CONTROL LIST
 Date       | Author | Change ID | Reason   | Description
 yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
============================================================================= */

CREATE SCHEMA ref;
CREATE SCHEMA core;
CREATE SCHEMA audit;
REVOKE ALL ON SCHEMA ref, core, audit FROM PUBLIC;
GRANT USAGE ON SCHEMA core TO :"app_role";

-- Application statuses; api_code is the value published in the contract (S3-API-07).
CREATE TABLE ref.application_status (
    status_code  varchar(20)  PRIMARY KEY CHECK (status_code ~ '^[A-Z][A-Z_]{1,19}$'),
    api_code     varchar(20)  NOT NULL UNIQUE,
    label_en     varchar(100) NOT NULL,
    label_sw     varchar(100) NOT NULL,
    created_at   timestamptz  NOT NULL DEFAULT now(),
    created_by   varchar(64)  NOT NULL,
    updated_at   timestamptz  NOT NULL DEFAULT now(),
    updated_by   varchar(64)  NOT NULL,
    row_version  bigint       NOT NULL DEFAULT 1
);

-- Government services a citizen can apply for, named in English and Kiswahili (3D §4.8).
CREATE TABLE ref.service (
    service_code varchar(20)  PRIMARY KEY CHECK (service_code ~ '^[A-Z][A-Z0-9_]{1,19}$'),
    name_en      varchar(200) NOT NULL,
    name_sw      varchar(200) NOT NULL,
    created_at   timestamptz  NOT NULL DEFAULT now(),
    created_by   varchar(64)  NOT NULL,
    updated_at   timestamptz  NOT NULL DEFAULT now(),
    updated_by   varchar(64)  NOT NULL,
    row_version  bigint       NOT NULL DEFAULT 1
);

CREATE TABLE core.application (
    application_id bigint       GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    reference      varchar(20)  NOT NULL UNIQUE CHECK (reference ~ '^APP-[0-9]{4}-[0-9]{6}$'),
    applicant_id   varchar(64)  NOT NULL,   -- IdP subject of the citizen (pseudonymous)
    service_code   varchar(20)  NOT NULL REFERENCES ref.service (service_code),
    status_code    varchar(20)  NOT NULL REFERENCES ref.application_status (status_code),
    submitted_at   timestamptz  NOT NULL,
    created_at     timestamptz  NOT NULL DEFAULT now(),
    created_by     varchar(64)  NOT NULL,
    updated_at     timestamptz  NOT NULL DEFAULT now(),
    updated_by     varchar(64)  NOT NULL,
    row_version    bigint       NOT NULL DEFAULT 1
);
-- Serves the keyset query of usp_application_list_by_applicant (newest first).
CREATE INDEX ix_application_applicant_submitted
    ON core.application (applicant_id, submitted_at DESC, application_id DESC);

-- Batch runs (Annex 9 batch identification; P3 §5).
CREATE TABLE core.batch_run (
    batch_run_id   uuid         PRIMARY KEY,
    job_name       varchar(100) NOT NULL,
    started_at     timestamptz  NOT NULL DEFAULT now(),
    finished_at    timestamptz,
    rows_affected  integer,
    status         varchar(20)  NOT NULL CHECK (status IN ('RUNNING', 'SUCCEEDED', 'FAILED')),
    correlation_id varchar(64)  NOT NULL,
    created_by     varchar(64)  NOT NULL
);

-- Who read or changed personal data, when, under which request (P3 §6.4; S3-OPS-06).
-- Append-only: trigger audit.tr_data_access_append_only (db/triggers) blocks UPDATE and DELETE.
CREATE TABLE audit.data_access (
    audit_id        bigint       GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    occurred_at     timestamptz  NOT NULL DEFAULT now(),
    session_user_id varchar(64),
    correlation_id  varchar(64)  NOT NULL,
    batch_run_id    uuid,
    procedure_name  varchar(128) NOT NULL,
    action          varchar(10)  NOT NULL CHECK (action IN ('READ', 'CREATE', 'UPDATE', 'DELETE')),
    object_type     varchar(64)  NOT NULL,
    row_count       integer      NOT NULL
);
