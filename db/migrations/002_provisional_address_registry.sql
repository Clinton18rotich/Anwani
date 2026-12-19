-- SUPERSEDED DRAFT — DO NOT EXECUTE.
-- This file is a DRAFT.
-- The canonical identity decision is kg_place.place_records. Address capabilities
-- will be keyed by place_id; this migration's independent address_records identity
-- is retired and must be removed/reworked as part of the consolidated migration set.
-- No database is authorised to apply this file. See
-- docs/architecture/permanent-address-identity-and-versioning.md.
-- Address records are distinct from legal property ownership and official postal addresses.

CREATE SCHEMA IF NOT EXISTS kg_registry;
CREATE SCHEMA IF NOT EXISTS kg_audit;

CREATE TABLE kg_registry.address_records (
    address_id VARCHAR(80) PRIMARY KEY,
    feature_type VARCHAR(32) NOT NULL
        CHECK (feature_type IN (
            'residence', 'building', 'building_entrance', 'apartment_unit',
            'farm', 'farm_entrance', 'business', 'warehouse',
            'institution', 'collection_point', 'other'
        )),
    lifecycle_status VARCHAR(20) NOT NULL DEFAULT 'active'
        CHECK (lifecycle_status IN ('active', 'inactive', 'superseded', 'disputed')),
    verification_status VARCHAR(32) NOT NULL DEFAULT 'provisional'
        CHECK (verification_status IN (
            'provisional', 'device_location_captured', 'photo_supported',
            'community_confirmed', 'field_verified', 'officially_recognised',
            'disputed', 'inactive', 'superseded'
        )),
    created_by_principal_ref VARCHAR(160) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    current_version BIGINT NOT NULL DEFAULT 1 CHECK (current_version > 0),
    CONSTRAINT chk_address_id_format
        CHECK (address_id ~ '^ANW-[A-Z0-9-]{8,72}$')
);

CREATE TABLE kg_registry.address_record_versions (
    address_id VARCHAR(80) NOT NULL
        REFERENCES kg_registry.address_records(address_id) ON DELETE RESTRICT,
    version BIGINT NOT NULL CHECK (version > 0),
    feature_type VARCHAR(32) NOT NULL,
    location geometry(Point, 4326),
    horizontal_accuracy_m NUMERIC(9, 2)
        CHECK (horizontal_accuracy_m IS NULL OR horizontal_accuracy_m BETWEEN 0 AND 100000),
    capture_method VARCHAR(24) NOT NULL
        CHECK (capture_method IN ('device_gps', 'device_network', 'manual_pin', 'manual_description')),
    captured_at TIMESTAMPTZ,
    entrance_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    landmark_text TEXT,
    access_instructions_ciphertext BYTEA,
    encryption_key_version VARCHAR(40),
    submitted_by_principal_ref VARCHAR(160) NOT NULL,
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    consent_record_ref VARCHAR(160) NOT NULL,
    source_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (address_id, version),
    CONSTRAINT chk_address_location_presence
        CHECK (
            (location IS NOT NULL AND capture_method IN ('device_gps', 'device_network', 'manual_pin'))
            OR
            (location IS NULL AND capture_method = 'manual_description')
        ),
    CONSTRAINT chk_encrypted_instructions_pair
        CHECK (
            (access_instructions_ciphertext IS NULL AND encryption_key_version IS NULL)
            OR
            (access_instructions_ciphertext IS NOT NULL AND encryption_key_version IS NOT NULL)
        ),
    CONSTRAINT chk_source_metadata_object
        CHECK (jsonb_typeof(source_metadata) = 'object')
);

-- Every address identity must point at a real current version. The constraint is
-- deferred so identity + first version can be created in one transaction.
ALTER TABLE kg_registry.address_records
    ADD CONSTRAINT fk_address_current_version
    FOREIGN KEY (address_id, current_version)
    REFERENCES kg_registry.address_record_versions (address_id, version)
    DEFERRABLE INITIALLY DEFERRED;

-- Version history is strictly sequential and belongs to the same feature type.
CREATE FUNCTION kg_registry.validate_address_version_insert()
RETURNS trigger
LANGUAGE plpgsql
AS $
DECLARE
    record_feature_type VARCHAR(32);
    record_current_version BIGINT;
    has_prior_version BOOLEAN;
BEGIN
    SELECT feature_type, current_version
      INTO record_feature_type, record_current_version
      FROM kg_registry.address_records
     WHERE address_id = NEW.address_id
     FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Address identity does not exist'
            USING ERRCODE = '23503';
    END IF;

    IF NEW.feature_type <> record_feature_type THEN
        RAISE EXCEPTION 'Address version feature type cannot change'
            USING ERRCODE = '23514';
    END IF;

    SELECT EXISTS (
        SELECT 1
          FROM kg_registry.address_record_versions
         WHERE address_id = NEW.address_id
    ) INTO has_prior_version;

    IF (NOT has_prior_version AND NEW.version <> 1)
       OR (has_prior_version AND NEW.version <> record_current_version + 1) THEN
        RAISE EXCEPTION 'Address versions must be added in sequence'
            USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$;

CREATE FUNCTION kg_registry.advance_address_current_version()
RETURNS trigger
LANGUAGE plpgsql
AS $
BEGIN
    UPDATE kg_registry.address_records
       SET current_version = NEW.version,
           updated_at = CURRENT_TIMESTAMP
     WHERE address_id = NEW.address_id;
    RETURN NEW;
END;
$;

CREATE TRIGGER trg_validate_address_version_insert
    BEFORE INSERT ON kg_registry.address_record_versions
    FOR EACH ROW EXECUTE FUNCTION kg_registry.validate_address_version_insert();

CREATE TRIGGER trg_advance_address_current_version
    AFTER INSERT ON kg_registry.address_record_versions
    FOR EACH ROW EXECUTE FUNCTION kg_registry.advance_address_current_version();

CREATE INDEX idx_address_versions_location
    ON kg_registry.address_record_versions USING gist (location)
    WHERE location IS NOT NULL;

CREATE INDEX idx_address_records_feature_status
    ON kg_registry.address_records (feature_type, lifecycle_status, verification_status);

CREATE TABLE kg_registry.address_record_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    address_id VARCHAR(80) NOT NULL
        REFERENCES kg_registry.address_records(address_id) ON DELETE RESTRICT,
    version BIGINT,
    event_type VARCHAR(40) NOT NULL
        CHECK (event_type IN (
            'created', 'location_updated', 'instructions_updated',
            'verification_changed', 'disputed', 'deactivated',
            'superseded', 'access_granted', 'access_revoked'
        )),
    actor_principal_ref VARCHAR(160) NOT NULL,
    reason_code VARCHAR(80),
    event_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_address_event_version
        FOREIGN KEY (address_id, version)
        REFERENCES kg_registry.address_record_versions(address_id, version)
        ON DELETE RESTRICT,
    CONSTRAINT chk_address_event_metadata_object
        CHECK (jsonb_typeof(event_metadata) = 'object')
);

CREATE INDEX idx_address_events_address_time
    ON kg_registry.address_record_events (address_id, occurred_at DESC);

CREATE TABLE kg_registry.address_disclosure_grants (
    grant_id UUID PRIMARY KEY,
    address_id VARCHAR(80) NOT NULL
        REFERENCES kg_registry.address_records(address_id) ON DELETE RESTRICT,
    requesting_client_id VARCHAR(100) NOT NULL,
    shipment_reference VARCHAR(160) NOT NULL,
    purpose VARCHAR(32) NOT NULL CHECK (purpose IN ('parcel_delivery', 'service_visit', 'emergency_response')),
    granted_by_principal_ref VARCHAR(160) NOT NULL,
    granted_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    CONSTRAINT chk_disclosure_expiry CHECK (expires_at > granted_at),
    CONSTRAINT chk_disclosure_revocation CHECK (revoked_at IS NULL OR revoked_at >= granted_at)
);

CREATE INDEX idx_address_disclosure_active
    ON kg_registry.address_disclosure_grants (address_id, requesting_client_id, expires_at)
    WHERE revoked_at IS NULL;

-- Immutable history: corrections create a new version/event; they do not
-- rewrite the evidence that was previously submitted.
CREATE FUNCTION kg_registry.reject_address_history_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Address version and event history is append-only'
        USING ERRCODE = '55000';
END;
$$;

CREATE TRIGGER trg_address_versions_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_registry.address_record_versions
    FOR EACH ROW EXECUTE FUNCTION kg_registry.reject_address_history_mutation();

CREATE TRIGGER trg_address_events_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_registry.address_record_events
    FOR EACH ROW EXECUTE FUNCTION kg_registry.reject_address_history_mutation();

-- TRUNCATE bypasses row-level UPDATE/DELETE triggers, so block it explicitly.
CREATE TRIGGER trg_address_versions_no_truncate
    BEFORE TRUNCATE ON kg_registry.address_record_versions
    FOR EACH STATEMENT EXECUTE FUNCTION kg_registry.reject_address_history_mutation();

CREATE TRIGGER trg_address_events_no_truncate
    BEFORE TRUNCATE ON kg_registry.address_record_events
    FOR EACH STATEMENT EXECUTE FUNCTION kg_registry.reject_address_history_mutation();

-- Permanent address identifiers are deactivated or superseded, never deleted.
CREATE TRIGGER trg_address_records_no_delete
    BEFORE DELETE ON kg_registry.address_records
    FOR EACH ROW EXECUTE FUNCTION kg_registry.reject_address_history_mutation();

CREATE TRIGGER trg_address_records_no_truncate
    BEFORE TRUNCATE ON kg_registry.address_records
    FOR EACH STATEMENT EXECUTE FUNCTION kg_registry.reject_address_history_mutation();
