-- Migration: Canonical address capability and private spatial payload
-- This file is a DRAFT. Do not execute before the consolidated migration set,
-- PostgreSQL/PostGIS integration tests, RLS role review and deployment approval.
-- Requires the canonical kg_place identity tables from migration 003.
-- The canonical place identifier remains place_id; no parallel identifier is created.

-- A place may have no address capability, or exactly one address profile.
CREATE TABLE kg_place.address_profiles (
    place_id VARCHAR(80) PRIMARY KEY
        REFERENCES kg_place.place_records(place_id) ON DELETE RESTRICT,
    destination_type VARCHAR(32) NOT NULL
        CHECK (destination_type IN (
            'residence', 'building', 'building_entrance', 'apartment_unit',
            'farm', 'farm_entrance', 'business', 'warehouse',
            'institution', 'collection_point', 'other'
        )),
    lifecycle_status VARCHAR(20) NOT NULL DEFAULT 'active'
        CHECK (lifecycle_status IN ('active', 'inactive', 'disputed', 'superseded')),
    current_version BIGINT NOT NULL DEFAULT 1 CHECK (current_version > 0),
    created_by_principal_ref VARCHAR(160) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE kg_place.address_profile_versions (
    place_id VARCHAR(80) NOT NULL
        REFERENCES kg_place.address_profiles(place_id) ON DELETE RESTRICT,
    version BIGINT NOT NULL CHECK (version > 0),
    place_version BIGINT NOT NULL,
    registration_state VARCHAR(24) NOT NULL
        CHECK (registration_state IN ('provisional', 'submitted', 'verified', 'disputed', 'inactive')),
    deliverability_preference VARCHAR(24) NOT NULL DEFAULT 'door_to_door'
        CHECK (deliverability_preference IN ('door_to_door', 'recipient_collection', 'contact_before_delivery', 'unspecified')),
    verification_scope TEXT,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(provenance) = 'object'),
    recorded_by_principal_ref VARCHAR(160) NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (place_id, version),
    CONSTRAINT fk_address_profile_place_version
        FOREIGN KEY (place_id, place_version)
        REFERENCES kg_place.place_record_versions(place_id, version)
        ON DELETE RESTRICT
);

ALTER TABLE kg_place.address_profiles
    ADD CONSTRAINT fk_address_profile_current_version
    FOREIGN KEY (place_id, current_version)
    REFERENCES kg_place.address_profile_versions(place_id, version)
    DEFERRABLE INITIALLY DEFERRED;

CREATE FUNCTION kg_place.validate_address_profile_version_insert()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    current_version BIGINT;
    has_prior BOOLEAN;
BEGIN
    SELECT ap.current_version INTO current_version
      FROM kg_place.address_profiles ap
     WHERE ap.place_id = NEW.place_id
     FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Address profile does not exist' USING ERRCODE = '23503';
    END IF;

    SELECT EXISTS (
        SELECT 1 FROM kg_place.address_profile_versions v
         WHERE v.place_id = NEW.place_id
    ) INTO has_prior;

    IF (NOT has_prior AND NEW.version <> 1)
       OR (has_prior AND NEW.version <> current_version + 1) THEN
        RAISE EXCEPTION 'Address profile versions must be sequential'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE FUNCTION kg_place.advance_address_profile_version()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE kg_place.address_profiles
       SET current_version = NEW.version, updated_at = CURRENT_TIMESTAMP
     WHERE place_id = NEW.place_id;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_validate_address_profile_version
    BEFORE INSERT ON kg_place.address_profile_versions
    FOR EACH ROW EXECUTE FUNCTION kg_place.validate_address_profile_version_insert();
CREATE TRIGGER trg_advance_address_profile_version
    AFTER INSERT ON kg_place.address_profile_versions
    FOR EACH ROW EXECUTE FUNCTION kg_place.advance_address_profile_version();

-- The public spatial table is physically incapable of storing private classes.
-- Exact points, entrances and access paths belong only in encrypted payloads below.
ALTER TABLE kg_place.spatial_feature_versions
    ADD CONSTRAINT chk_public_spatial_geometry_only
    CHECK (privacy_class IN ('public_reference', 'public_listing'));

-- This table deliberately has no geometry column and no spatial index.
-- Ciphertext must be produced by an authenticated-encryption service outside SQL.
CREATE TABLE kg_place.private_spatial_payloads (
    payload_id UUID PRIMARY KEY,
    place_id VARCHAR(80) NOT NULL,
    place_version BIGINT NOT NULL,
    feature_id VARCHAR(100) NOT NULL,
    feature_version BIGINT NOT NULL CHECK (feature_version > 0),
    payload_kind VARCHAR(32) NOT NULL
        CHECK (payload_kind IN ('precise_point', 'entrance_geometry', 'access_path', 'access_instructions')),
    ciphertext BYTEA NOT NULL CHECK (octet_length(ciphertext) >= 16),
    nonce BYTEA NOT NULL CHECK (octet_length(nonce) BETWEEN 12 AND 32),
    authentication_tag BYTEA NOT NULL CHECK (octet_length(authentication_tag) BETWEEN 12 AND 32),
    algorithm VARCHAR(32) NOT NULL CHECK (algorithm IN ('AES-256-GCM')),
    key_reference VARCHAR(160) NOT NULL,
    key_version VARCHAR(80) NOT NULL,
    associated_data_version SMALLINT NOT NULL DEFAULT 1 CHECK (associated_data_version > 0),
    recorded_by_principal_ref VARCHAR(160) NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_private_payload_place_version
        FOREIGN KEY (place_id, place_version)
        REFERENCES kg_place.place_record_versions(place_id, version)
        ON DELETE RESTRICT,
-- feature_id/version are private-feature identities. They deliberately do not
-- reference public spatial_feature_versions: that table rejects private classes.
    CONSTRAINT uq_private_payload_binding
        UNIQUE (place_id, place_version, feature_id, feature_version, payload_kind)
);

-- Deny all implicit access. FORCE RLS means table-owner access is also subject
-- to policies. No policy is installed in this draft, so reads/writes remain
-- closed until a separately reviewed service role and narrow policy are approved.
REVOKE ALL ON kg_place.private_spatial_payloads FROM PUBLIC;
ALTER TABLE kg_place.private_spatial_payloads ENABLE ROW LEVEL SECURITY;
ALTER TABLE kg_place.private_spatial_payloads FORCE ROW LEVEL SECURITY;

CREATE TABLE kg_place.address_disclosure_grants (
    grant_id UUID PRIMARY KEY,
    place_id VARCHAR(80) NOT NULL,
    place_version BIGINT NOT NULL,
    requesting_client_id VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    request_sha256 CHAR(64) NOT NULL CHECK (request_sha256 ~ '^[a-f0-9]{64}$'),
    shipment_reference VARCHAR(160) NOT NULL,
    participant_ref VARCHAR(160) NOT NULL,
    participant_role VARCHAR(32) NOT NULL
        CHECK (participant_role IN ('requester', 'sender', 'recipient', 'driver', 'service_provider')),
    purpose VARCHAR(32) NOT NULL
        CHECK (purpose IN ('parcel_delivery', 'service_visit', 'emergency_response')),
    permitted_fields JSONB NOT NULL
        CHECK (jsonb_typeof(permitted_fields) = 'array' AND jsonb_array_length(permitted_fields) > 0),
    consent_evidence_ref VARCHAR(200) NOT NULL,
    granted_by_principal_ref VARCHAR(160) NOT NULL,
    granted_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT fk_address_disclosure_version
        FOREIGN KEY (place_id, place_version)
        REFERENCES kg_place.address_profile_versions(place_id, version)
        ON DELETE RESTRICT,
    CONSTRAINT chk_address_disclosure_expiry CHECK (expires_at > granted_at),
    CONSTRAINT uq_address_disclosure_idempotency UNIQUE (requesting_client_id, idempotency_key)
);

CREATE INDEX idx_address_disclosure_lookup
    ON kg_place.address_disclosure_grants
       (place_id, place_version, requesting_client_id, shipment_reference, expires_at);

-- Revocation is an append-only event. A grant can never be silently reactivated.
CREATE TABLE kg_place.address_disclosure_events (
    event_id UUID PRIMARY KEY,
    grant_id UUID NOT NULL
        REFERENCES kg_place.address_disclosure_grants(grant_id) ON DELETE RESTRICT,
    event_type VARCHAR(16) NOT NULL CHECK (event_type IN ('issued', 'accessed', 'denied', 'expired', 'revoked')),
    actor_principal_ref VARCHAR(160) NOT NULL,
    reason_code VARCHAR(80),
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    request_reference VARCHAR(160),
    CONSTRAINT chk_disclosure_event_shape CHECK (
        (event_type IN ('revoked', 'denied', 'expired') AND reason_code IS NOT NULL)
        OR event_type IN ('issued', 'accessed')
    )
);

CREATE UNIQUE INDEX uq_address_disclosure_single_revocation
    ON kg_place.address_disclosure_events(grant_id)
    WHERE event_type = 'revoked';

CREATE INDEX idx_address_disclosure_event_history
    ON kg_place.address_disclosure_events(grant_id, occurred_at);

-- Caller-scoped idempotency prevents duplicate permanent IDs on retries.
CREATE TABLE kg_place.place_creation_idempotency (
    client_id VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    request_sha256 CHAR(64) NOT NULL CHECK (request_sha256 ~ '^[a-f0-9]{64}$'),
    place_id VARCHAR(80) NOT NULL
        REFERENCES kg_place.place_records(place_id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (client_id, idempotency_key)
);

CREATE FUNCTION kg_place.reject_address_history_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Address versions, grants and events are append-only'
        USING ERRCODE = '55000';
END;
$$;

CREATE TRIGGER trg_address_profile_versions_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.address_profile_versions
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_address_profile_versions_no_truncate
    BEFORE TRUNCATE ON kg_place.address_profile_versions
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_address_grants_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.address_disclosure_grants
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_address_grants_no_truncate
    BEFORE TRUNCATE ON kg_place.address_disclosure_grants
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_address_disclosure_events_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.address_disclosure_events
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_address_disclosure_events_no_truncate
    BEFORE TRUNCATE ON kg_place.address_disclosure_events
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_private_spatial_payloads_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.private_spatial_payloads
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_private_spatial_payloads_no_truncate
    BEFORE TRUNCATE ON kg_place.private_spatial_payloads
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_creation_idempotency_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.place_creation_idempotency
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_creation_idempotency_no_truncate
    BEFORE TRUNCATE ON kg_place.place_creation_idempotency
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();
),
    shipment_reference VARCHAR(160) NOT NULL,
    participant_ref VARCHAR(160) NOT NULL,
    participant_role VARCHAR(32) NOT NULL
        CHECK (participant_role IN ('requester', 'sender', 'recipient', 'driver', 'service_provider')),
    purpose VARCHAR(32) NOT NULL
        CHECK (purpose IN ('parcel_delivery', 'service_visit', 'emergency_response')),
    permitted_fields JSONB NOT NULL
        CHECK (jsonb_typeof(permitted_fields) = 'array' AND jsonb_array_length(permitted_fields) > 0),
    consent_evidence_ref VARCHAR(200) NOT NULL,
    granted_by_principal_ref VARCHAR(160) NOT NULL,
    granted_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT fk_address_disclosure_version
        FOREIGN KEY (place_id, place_version)
        REFERENCES kg_place.address_profile_versions(place_id, version)
        ON DELETE RESTRICT,
    CONSTRAINT chk_address_disclosure_expiry CHECK (expires_at > granted_at)
);

CREATE INDEX idx_address_disclosure_lookup
    ON kg_place.address_disclosure_grants
       (place_id, place_version, requesting_client_id, shipment_reference, expires_at);

-- Revocation is an append-only event. A grant can never be silently reactivated.
CREATE TABLE kg_place.address_disclosure_events (
    event_id UUID PRIMARY KEY,
    grant_id UUID NOT NULL
        REFERENCES kg_place.address_disclosure_grants(grant_id) ON DELETE RESTRICT,
    event_type VARCHAR(16) NOT NULL CHECK (event_type IN ('revoked', 'accessed')),
    actor_principal_ref VARCHAR(160) NOT NULL,
    reason_code VARCHAR(80),
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    request_reference VARCHAR(160),
    CONSTRAINT chk_disclosure_event_shape CHECK (
        (event_type = 'revoked' AND reason_code IS NOT NULL)
        OR event_type = 'accessed'
    )
);

CREATE UNIQUE INDEX uq_address_disclosure_single_revocation
    ON kg_place.address_disclosure_events(grant_id)
    WHERE event_type = 'revoked';

CREATE INDEX idx_address_disclosure_event_history
    ON kg_place.address_disclosure_events(grant_id, occurred_at);

-- Caller-scoped idempotency prevents duplicate permanent IDs on retries.
CREATE TABLE kg_place.place_creation_idempotency (
    client_id VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    request_sha256 CHAR(64) NOT NULL CHECK (request_sha256 ~ '^[a-f0-9]{64}$'),
    place_id VARCHAR(80) NOT NULL
        REFERENCES kg_place.place_records(place_id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (client_id, idempotency_key)
);

CREATE FUNCTION kg_place.reject_address_history_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Address versions, grants and events are append-only'
        USING ERRCODE = '55000';
END;
$$;

CREATE TRIGGER trg_address_profile_versions_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.address_profile_versions
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_address_profile_versions_no_truncate
    BEFORE TRUNCATE ON kg_place.address_profile_versions
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_address_grants_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.address_disclosure_grants
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_address_grants_no_truncate
    BEFORE TRUNCATE ON kg_place.address_disclosure_grants
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_address_disclosure_events_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.address_disclosure_events
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_address_disclosure_events_no_truncate
    BEFORE TRUNCATE ON kg_place.address_disclosure_events
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_private_spatial_payloads_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.private_spatial_payloads
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_private_spatial_payloads_no_truncate
    BEFORE TRUNCATE ON kg_place.private_spatial_payloads
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_creation_idempotency_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.place_creation_idempotency
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_creation_idempotency_no_truncate
    BEFORE TRUNCATE ON kg_place.place_creation_idempotency
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();
),
    shipment_reference VARCHAR(160) NOT NULL,
    participant_ref VARCHAR(160) NOT NULL,
    participant_role VARCHAR(32) NOT NULL
        CHECK (participant_role IN ('requester', 'sender', 'recipient', 'driver', 'service_provider')),
    purpose VARCHAR(32) NOT NULL
        CHECK (purpose IN ('parcel_delivery', 'service_visit', 'emergency_response')),
    permitted_fields JSONB NOT NULL
        CHECK (jsonb_typeof(permitted_fields) = 'array' AND jsonb_array_length(permitted_fields) > 0),
    consent_evidence_ref VARCHAR(200) NOT NULL,
    granted_by_principal_ref VARCHAR(160) NOT NULL,
    granted_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT fk_address_disclosure_version
        FOREIGN KEY (place_id, place_version)
        REFERENCES kg_place.address_profile_versions(place_id, version)
        ON DELETE RESTRICT,
    CONSTRAINT chk_address_disclosure_expiry CHECK (expires_at > granted_at),
    CONSTRAINT uq_address_disclosure_idempotency UNIQUE (requesting_client_id, idempotency_key)
);

CREATE INDEX idx_address_disclosure_lookup
    ON kg_place.address_disclosure_grants
       (place_id, place_version, requesting_client_id, shipment_reference, expires_at);

-- Revocation is an append-only event. A grant can never be silently reactivated.
CREATE TABLE kg_place.address_disclosure_events (
    event_id UUID PRIMARY KEY,
    grant_id UUID NOT NULL
        REFERENCES kg_place.address_disclosure_grants(grant_id) ON DELETE RESTRICT,
    event_type VARCHAR(16) NOT NULL CHECK (event_type IN ('issued', 'accessed', 'denied', 'expired', 'revoked')),
    actor_principal_ref VARCHAR(160) NOT NULL,
    reason_code VARCHAR(80),
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    request_reference VARCHAR(160),
    CONSTRAINT chk_disclosure_event_shape CHECK (
        (event_type IN ('revoked', 'denied', 'expired') AND reason_code IS NOT NULL)
        OR event_type IN ('issued', 'accessed')
    )
);

CREATE UNIQUE INDEX uq_address_disclosure_single_revocation
    ON kg_place.address_disclosure_events(grant_id)
    WHERE event_type = 'revoked';

CREATE INDEX idx_address_disclosure_event_history
    ON kg_place.address_disclosure_events(grant_id, occurred_at);

-- Caller-scoped idempotency prevents duplicate permanent IDs on retries.
CREATE TABLE kg_place.place_creation_idempotency (
    client_id VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    request_sha256 CHAR(64) NOT NULL CHECK (request_sha256 ~ '^[a-f0-9]{64}$'),
    place_id VARCHAR(80) NOT NULL
        REFERENCES kg_place.place_records(place_id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (client_id, idempotency_key)
);

CREATE FUNCTION kg_place.reject_address_history_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Address versions, grants and events are append-only'
        USING ERRCODE = '55000';
END;
$$;

CREATE TRIGGER trg_address_profile_versions_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.address_profile_versions
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_address_profile_versions_no_truncate
    BEFORE TRUNCATE ON kg_place.address_profile_versions
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_address_grants_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.address_disclosure_grants
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_address_grants_no_truncate
    BEFORE TRUNCATE ON kg_place.address_disclosure_grants
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_address_disclosure_events_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.address_disclosure_events
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_address_disclosure_events_no_truncate
    BEFORE TRUNCATE ON kg_place.address_disclosure_events
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_private_spatial_payloads_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.private_spatial_payloads
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_private_spatial_payloads_no_truncate
    BEFORE TRUNCATE ON kg_place.private_spatial_payloads
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_creation_idempotency_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.place_creation_idempotency
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_creation_idempotency_no_truncate
    BEFORE TRUNCATE ON kg_place.place_creation_idempotency
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();
),
    shipment_reference VARCHAR(160) NOT NULL,
    participant_ref VARCHAR(160) NOT NULL,
    participant_role VARCHAR(32) NOT NULL
        CHECK (participant_role IN ('requester', 'sender', 'recipient', 'driver', 'service_provider')),
    purpose VARCHAR(32) NOT NULL
        CHECK (purpose IN ('parcel_delivery', 'service_visit', 'emergency_response')),
    permitted_fields JSONB NOT NULL
        CHECK (jsonb_typeof(permitted_fields) = 'array' AND jsonb_array_length(permitted_fields) > 0),
    consent_evidence_ref VARCHAR(200) NOT NULL,
    granted_by_principal_ref VARCHAR(160) NOT NULL,
    granted_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT fk_address_disclosure_version
        FOREIGN KEY (place_id, place_version)
        REFERENCES kg_place.address_profile_versions(place_id, version)
        ON DELETE RESTRICT,
    CONSTRAINT chk_address_disclosure_expiry CHECK (expires_at > granted_at)
);

CREATE INDEX idx_address_disclosure_lookup
    ON kg_place.address_disclosure_grants
       (place_id, place_version, requesting_client_id, shipment_reference, expires_at);

-- Revocation is an append-only event. A grant can never be silently reactivated.
CREATE TABLE kg_place.address_disclosure_events (
    event_id UUID PRIMARY KEY,
    grant_id UUID NOT NULL
        REFERENCES kg_place.address_disclosure_grants(grant_id) ON DELETE RESTRICT,
    event_type VARCHAR(16) NOT NULL CHECK (event_type IN ('revoked', 'accessed')),
    actor_principal_ref VARCHAR(160) NOT NULL,
    reason_code VARCHAR(80),
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    request_reference VARCHAR(160),
    CONSTRAINT chk_disclosure_event_shape CHECK (
        (event_type = 'revoked' AND reason_code IS NOT NULL)
        OR event_type = 'accessed'
    )
);

CREATE UNIQUE INDEX uq_address_disclosure_single_revocation
    ON kg_place.address_disclosure_events(grant_id)
    WHERE event_type = 'revoked';

CREATE INDEX idx_address_disclosure_event_history
    ON kg_place.address_disclosure_events(grant_id, occurred_at);

-- Caller-scoped idempotency prevents duplicate permanent IDs on retries.
CREATE TABLE kg_place.place_creation_idempotency (
    client_id VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    request_sha256 CHAR(64) NOT NULL CHECK (request_sha256 ~ '^[a-f0-9]{64}$'),
    place_id VARCHAR(80) NOT NULL
        REFERENCES kg_place.place_records(place_id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (client_id, idempotency_key)
);

CREATE FUNCTION kg_place.reject_address_history_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Address versions, grants and events are append-only'
        USING ERRCODE = '55000';
END;
$$;

CREATE TRIGGER trg_address_profile_versions_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.address_profile_versions
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_address_profile_versions_no_truncate
    BEFORE TRUNCATE ON kg_place.address_profile_versions
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_address_grants_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.address_disclosure_grants
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_address_grants_no_truncate
    BEFORE TRUNCATE ON kg_place.address_disclosure_grants
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_address_disclosure_events_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.address_disclosure_events
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_address_disclosure_events_no_truncate
    BEFORE TRUNCATE ON kg_place.address_disclosure_events
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_private_spatial_payloads_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.private_spatial_payloads
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_private_spatial_payloads_no_truncate
    BEFORE TRUNCATE ON kg_place.private_spatial_payloads
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();

CREATE TRIGGER trg_creation_idempotency_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.place_creation_idempotency
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_address_history_mutation();
CREATE TRIGGER trg_creation_idempotency_no_truncate
    BEFORE TRUNCATE ON kg_place.place_creation_idempotency
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_address_history_mutation();
