-- Migration: Permanent place identity, versioned attributes and spatial features
-- This file is a DRAFT. Do not execute until schema review, isolated
-- PostgreSQL/PostGIS tests, privacy review and explicit deployment approval.
-- This registry complements (and does not replace) address_records in migration 002.
-- A place identity is not proof of ownership, postal recognition or access.

CREATE SCHEMA IF NOT EXISTS kg_place;
CREATE SCHEMA IF NOT EXISTS kg_audit;

CREATE TABLE kg_place.place_records (
    place_id VARCHAR(80) PRIMARY KEY,
    created_by_principal_ref VARCHAR(160) NOT NULL,
    current_version BIGINT NOT NULL DEFAULT 1 CHECK (current_version > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_place_id_format
        CHECK (place_id ~ '^ANW-[A-Z0-9-]{8,72}$')
);

CREATE TABLE kg_place.place_record_versions (
    place_id VARCHAR(80) NOT NULL
        REFERENCES kg_place.place_records(place_id) ON DELETE RESTRICT,
    version BIGINT NOT NULL CHECK (version > 0),
    place_class VARCHAR(80) NOT NULL
        CHECK (place_class ~ '^[a-z][a-z0-9_.-]{1,79}$'),
    lifecycle_status VARCHAR(20) NOT NULL
        CHECK (lifecycle_status IN ('candidate', 'active', 'disputed', 'inactive', 'superseded', 'rejected')),
    privacy_class VARCHAR(32) NOT NULL
        CHECK (privacy_class IN ('public_reference', 'public_listing', 'private_residential', 'restricted_operational', 'confidential_access')),
    verification_status VARCHAR(32) NOT NULL
        CHECK (verification_status IN ('UNASSESSED', 'USER_SUBMITTED', 'DEVICE_CAPTURED', 'PHOTO_SUPPORTED', 'COMMUNITY_CORROBORATED', 'FIELD_CHECKED', 'AUTHORITY_CONFIRMED', 'DISPUTED', 'INACTIVE', 'SUPERSEDED')),
    verification_scope TEXT,
    valid_from DATE,
    valid_to DATE,
    source_refs JSONB NOT NULL DEFAULT '[]'::jsonb,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    recorded_by_principal_ref VARCHAR(160) NOT NULL,
    PRIMARY KEY (place_id, version),
    CONSTRAINT chk_place_version_validity
        CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from),
    CONSTRAINT chk_place_source_refs_array
        CHECK (jsonb_typeof(source_refs) = 'array')
);

ALTER TABLE kg_place.place_records
    ADD CONSTRAINT fk_place_current_version
    FOREIGN KEY (place_id, current_version)
    REFERENCES kg_place.place_record_versions(place_id, version)
    DEFERRABLE INITIALLY DEFERRED;

CREATE FUNCTION kg_place.validate_place_version_insert()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    record_current_version BIGINT;
    has_prior_version BOOLEAN;
BEGIN
    SELECT current_version
      INTO record_current_version
      FROM kg_place.place_records
     WHERE place_id = NEW.place_id
     FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Place identity does not exist'
            USING ERRCODE = '23503';
    END IF;

    SELECT EXISTS (
        SELECT 1
          FROM kg_place.place_record_versions
         WHERE place_id = NEW.place_id
    ) INTO has_prior_version;

    IF (NOT has_prior_version AND NEW.version <> 1)
       OR (has_prior_version AND NEW.version <> record_current_version + 1) THEN
        RAISE EXCEPTION 'Place versions must be added sequentially'
            USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$$;

CREATE FUNCTION kg_place.advance_place_current_version()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE kg_place.place_records
       SET current_version = NEW.version,
           updated_at = CURRENT_TIMESTAMP
     WHERE place_id = NEW.place_id;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_validate_place_version_insert
    BEFORE INSERT ON kg_place.place_record_versions
    FOR EACH ROW EXECUTE FUNCTION kg_place.validate_place_version_insert();

CREATE TRIGGER trg_advance_place_current_version
    AFTER INSERT ON kg_place.place_record_versions
    FOR EACH ROW EXECUTE FUNCTION kg_place.advance_place_current_version();

CREATE TABLE kg_place.place_names (
    name_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    place_id VARCHAR(80) NOT NULL,
    place_version BIGINT NOT NULL,
    name_value VARCHAR(240) NOT NULL CHECK (length(btrim(name_value)) > 0),
    language_code VARCHAR(35) NOT NULL DEFAULT 'und'
        CHECK (language_code = lower(language_code)),
    name_type VARCHAR(24) NOT NULL
        CHECK (name_type IN ('official', 'common', 'local', 'historical', 'alias', 'transliteration')),
    source_ref VARCHAR(160),
    valid_from DATE,
    valid_to DATE,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_place_name_version
        FOREIGN KEY (place_id, place_version)
        REFERENCES kg_place.place_record_versions(place_id, version)
        ON DELETE RESTRICT,
    CONSTRAINT chk_place_name_validity
        CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from)
);

CREATE INDEX idx_place_names_lookup
    ON kg_place.place_names (lower(name_value), language_code, name_type);

CREATE INDEX idx_place_names_identity
    ON kg_place.place_names (place_id, place_version);

CREATE TABLE kg_place.place_relationships (
    relationship_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_place_id VARCHAR(80) NOT NULL,
    source_version BIGINT NOT NULL,
    relationship_type VARCHAR(32) NOT NULL
        CHECK (relationship_type IN ('part_of', 'located_within', 'administered_by', 'member_of', 'entrance_to', 'accesses', 'occupies', 'successor_to', 'predecessor_of', 'near', 'serves')),
    target_place_id VARCHAR(80) NOT NULL
        REFERENCES kg_place.place_records(place_id) ON DELETE RESTRICT,
    relationship_status VARCHAR(16) NOT NULL
        CHECK (relationship_status IN ('candidate', 'confirmed', 'disputed', 'rejected')),
    valid_from DATE,
    valid_to DATE,
    source_refs JSONB NOT NULL DEFAULT '[]'::jsonb,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    recorded_by_principal_ref VARCHAR(160) NOT NULL,
    CONSTRAINT fk_place_relationship_source_version
        FOREIGN KEY (source_place_id, source_version)
        REFERENCES kg_place.place_record_versions(place_id, version)
        ON DELETE RESTRICT,
    CONSTRAINT chk_place_relationship_distinct
        CHECK (source_place_id <> target_place_id),
    CONSTRAINT chk_place_relationship_validity
        CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from),
    CONSTRAINT chk_place_relationship_sources_array
        CHECK (jsonb_typeof(source_refs) = 'array')
);

CREATE INDEX idx_place_relationship_source
    ON kg_place.place_relationships (source_place_id, source_version, relationship_type);

CREATE INDEX idx_place_relationship_target
    ON kg_place.place_relationships (target_place_id, relationship_type);

CREATE TABLE kg_place.external_place_identifiers (
    external_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    place_id VARCHAR(80) NOT NULL
        REFERENCES kg_place.place_records(place_id) ON DELETE RESTRICT,
    issuer VARCHAR(120) NOT NULL,
    identifier VARCHAR(200) NOT NULL,
    source_ref VARCHAR(160),
    licence_ref VARCHAR(160),
    match_status VARCHAR(16) NOT NULL
        CHECK (match_status IN ('candidate', 'confirmed', 'rejected')),
    valid_from DATE,
    valid_to DATE,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_external_place_identifier UNIQUE (issuer, identifier, place_id),
    CONSTRAINT chk_external_identifier_validity
        CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from)
);

CREATE INDEX idx_external_place_identifier_lookup
    ON kg_place.external_place_identifiers (issuer, identifier, match_status);

CREATE TABLE kg_place.spatial_feature_versions (
    feature_id VARCHAR(100) NOT NULL,
    feature_version BIGINT NOT NULL CHECK (feature_version > 0),
    place_id VARCHAR(80) NOT NULL
        REFERENCES kg_place.place_records(place_id) ON DELETE RESTRICT,
    feature_role VARCHAR(32) NOT NULL
        CHECK (feature_role IN ('approximate_location', 'building_footprint', 'parcel_reference', 'administrative_boundary', 'entrance', 'access_path', 'site_extent', 'other')),
    geometry geometry(Geometry, 4326) NOT NULL,
    horizontal_accuracy_m NUMERIC(9,2)
        CHECK (horizontal_accuracy_m IS NULL OR horizontal_accuracy_m BETWEEN 0 AND 100000),
    capture_method VARCHAR(32) NOT NULL
        CHECK (capture_method IN ('device_gps', 'device_network', 'manual_pin', 'survey', 'authoritative_dataset', 'digitised', 'imported')),
    verification_status VARCHAR(32) NOT NULL
        CHECK (verification_status IN ('UNASSESSED', 'USER_SUBMITTED', 'DEVICE_CAPTURED', 'PHOTO_SUPPORTED', 'COMMUNITY_CORROBORATED', 'FIELD_CHECKED', 'AUTHORITY_CONFIRMED', 'DISPUTED', 'INACTIVE', 'SUPERSEDED')),
    privacy_class VARCHAR(32) NOT NULL
        CHECK (privacy_class IN ('public_reference', 'public_listing', 'private_residential', 'restricted_operational', 'confidential_access')),
    source_refs JSONB NOT NULL DEFAULT '[]'::jsonb,
    captured_at TIMESTAMPTZ,
    valid_from DATE,
    valid_to DATE,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    recorded_by_principal_ref VARCHAR(160) NOT NULL,
    PRIMARY KEY (feature_id, feature_version),
    CONSTRAINT chk_spatial_feature_validity
        CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from),
    CONSTRAINT chk_spatial_feature_sources_array
        CHECK (jsonb_typeof(source_refs) = 'array'),
    CONSTRAINT chk_spatial_feature_srid
        CHECK (ST_SRID(geometry) = 4326)
);

CREATE INDEX idx_spatial_feature_geometry
    ON kg_place.spatial_feature_versions USING gist (geometry);

CREATE INDEX idx_spatial_feature_place
    ON kg_place.spatial_feature_versions (place_id, feature_role, recorded_at DESC);

CREATE TABLE kg_place.place_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    place_id VARCHAR(80) NOT NULL
        REFERENCES kg_place.place_records(place_id) ON DELETE RESTRICT,
    place_version BIGINT,
    event_type VARCHAR(40) NOT NULL
        CHECK (event_type IN ('created', 'attributes_revised', 'name_added', 'relationship_asserted', 'geometry_added', 'geometry_superseded', 'verification_changed', 'disputed', 'deactivated', 'superseded')),
    actor_principal_ref VARCHAR(160) NOT NULL,
    reason_code VARCHAR(80),
    event_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_place_event_version
        FOREIGN KEY (place_id, place_version)
        REFERENCES kg_place.place_record_versions(place_id, version)
        ON DELETE RESTRICT,
    CONSTRAINT chk_place_event_metadata_object
        CHECK (jsonb_typeof(event_metadata) = 'object')
);

CREATE INDEX idx_place_events_timeline
    ON kg_place.place_events (place_id, occurred_at DESC);

CREATE FUNCTION kg_place.reject_place_history_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Place evidence and history are append-only'
        USING ERRCODE = '55000';
END;
$$;

CREATE TRIGGER trg_place_versions_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.place_record_versions
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_place_history_mutation();

CREATE TRIGGER trg_place_names_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.place_names
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_place_history_mutation();

CREATE TRIGGER trg_place_relationships_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.place_relationships
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_place_history_mutation();

CREATE TRIGGER trg_external_place_ids_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.external_place_identifiers
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_place_history_mutation();

CREATE TRIGGER trg_spatial_features_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.spatial_feature_versions
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_place_history_mutation();

CREATE TRIGGER trg_place_events_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.place_events
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_place_history_mutation();

CREATE TRIGGER trg_place_records_no_delete
    BEFORE DELETE ON kg_place.place_records
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_place_history_mutation();

CREATE TRIGGER trg_place_versions_no_truncate
    BEFORE TRUNCATE ON kg_place.place_record_versions
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_place_history_mutation();

CREATE TRIGGER trg_place_names_no_truncate
    BEFORE TRUNCATE ON kg_place.place_names
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_place_history_mutation();

CREATE TRIGGER trg_place_relationships_no_truncate
    BEFORE TRUNCATE ON kg_place.place_relationships
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_place_history_mutation();

CREATE TRIGGER trg_external_place_ids_no_truncate
    BEFORE TRUNCATE ON kg_place.external_place_identifiers
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_place_history_mutation();

CREATE TRIGGER trg_spatial_features_no_truncate
    BEFORE TRUNCATE ON kg_place.spatial_feature_versions
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_place_history_mutation();

CREATE TRIGGER trg_place_events_no_truncate
    BEFORE TRUNCATE ON kg_place.place_events
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_place_history_mutation();

CREATE TRIGGER trg_place_records_no_truncate
    BEFORE TRUNCATE ON kg_place.place_records
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_place_history_mutation();


-- Dedicated historical identity events. This remains part of the DRAFT migration.
-- Evidence references are source-registry IDs; application validation must verify
-- each reference against the registered source catalogue before insertion.
CREATE TABLE kg_place.historical_place_events (
    event_id VARCHAR(80) PRIMARY KEY
        CHECK (event_id ~ '^AHE-[A-Z0-9-]{8,}$'),
    event_type VARCHAR(32) NOT NULL
        CHECK (event_type IN (
            'renamed', 'split', 'merged', 'abolished', 'transferred',
            'boundary_adjusted', 'administrative_reclassified', 'identity_confirmed'
        )),
    subject_place_ids JSONB NOT NULL,
    successor_place_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    valid_from DATE NOT NULL,
    valid_to DATE,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(32) NOT NULL
        CHECK (status IN (
            'candidate', 'corroborated', 'authoritatively_confirmed',
            'disputed', 'rejected', 'superseded'
        )),
    evidence_refs JSONB NOT NULL,
    relationship_note VARCHAR(2000) NOT NULL
        CHECK (length(btrim(relationship_note)) >= 10),
    review_role VARCHAR(120),
    reviewed_at TIMESTAMPTZ,
    CONSTRAINT chk_historical_event_subject_array
        CHECK (jsonb_typeof(subject_place_ids) = 'array'
               AND jsonb_array_length(subject_place_ids) >= 1),
    CONSTRAINT chk_historical_event_successor_array
        CHECK (jsonb_typeof(successor_place_ids) = 'array'),
    CONSTRAINT chk_historical_event_evidence_array
        CHECK (jsonb_typeof(evidence_refs) = 'array'
               AND jsonb_array_length(evidence_refs) >= 1),
    CONSTRAINT chk_historical_event_dates
        CHECK (valid_to IS NULL OR valid_to >= valid_from),
    CONSTRAINT chk_historical_event_review
        CHECK (status <> 'authoritatively_confirmed'
               OR (review_role IS NOT NULL AND reviewed_at IS NOT NULL)),
    CONSTRAINT chk_historical_event_cardinality
        CHECK (
            (event_type <> 'split' OR jsonb_array_length(successor_place_ids) >= 2)
            AND (event_type <> 'merged' OR
                 (jsonb_array_length(subject_place_ids) >= 2
                  AND jsonb_array_length(successor_place_ids) = 1))
            AND (event_type <> 'renamed' OR
                 (jsonb_array_length(subject_place_ids) = 1
                  AND jsonb_array_length(successor_place_ids) = 1))
            AND (event_type <> 'abolished' OR jsonb_array_length(successor_place_ids) = 0)
        )
);

CREATE INDEX idx_historical_place_events_subject
    ON kg_place.historical_place_events USING gin (subject_place_ids);
CREATE INDEX idx_historical_place_events_successor
    ON kg_place.historical_place_events USING gin (successor_place_ids);
CREATE INDEX idx_historical_place_events_valid_time
    ON kg_place.historical_place_events (valid_from, valid_to);
CREATE INDEX idx_historical_place_events_recorded_time
    ON kg_place.historical_place_events (recorded_at);

CREATE TRIGGER trg_historical_place_events_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.historical_place_events
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_place_history_mutation();
CREATE TRIGGER trg_historical_place_events_no_truncate
    BEFORE TRUNCATE ON kg_place.historical_place_events
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_place_history_mutation();


CREATE FUNCTION kg_place.validate_historical_place_event_references()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    place_ref TEXT;
    item_count INTEGER;
    distinct_count INTEGER;
BEGIN
    SELECT count(*), count(DISTINCT value)
      INTO item_count, distinct_count
      FROM jsonb_array_elements_text(NEW.subject_place_ids) AS item(value);
    IF item_count <> distinct_count THEN
        RAISE EXCEPTION 'Historical event subject place IDs must be unique'
            USING ERRCODE = '23514';
    END IF;

    SELECT count(*), count(DISTINCT value)
      INTO item_count, distinct_count
      FROM jsonb_array_elements_text(NEW.successor_place_ids) AS item(value);
    IF item_count <> distinct_count THEN
        RAISE EXCEPTION 'Historical event successor place IDs must be unique'
            USING ERRCODE = '23514';
    END IF;

    FOR place_ref IN
        SELECT value FROM jsonb_array_elements_text(NEW.subject_place_ids)
        UNION
        SELECT value FROM jsonb_array_elements_text(NEW.successor_place_ids)
    LOOP
        IF place_ref !~ '^ANW-[A-Z0-9-]{8,72}$'
           OR NOT EXISTS (
               SELECT 1 FROM kg_place.place_records WHERE place_id = place_ref
           ) THEN
            RAISE EXCEPTION 'Historical event references an unknown or invalid place ID'
                USING ERRCODE = '23503';
        END IF;
    END LOOP;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_validate_historical_place_event_references
    BEFORE INSERT ON kg_place.historical_place_events
    FOR EACH ROW EXECUTE FUNCTION kg_place.validate_historical_place_event_references();


CREATE FUNCTION kg_place.validate_historical_place_event_identity_semantics()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.event_type = 'renamed'
       AND NEW.subject_place_ids ->> 0 IS DISTINCT FROM NEW.successor_place_ids ->> 0 THEN
        RAISE EXCEPTION 'A rename must preserve the same place identity'
            USING ERRCODE = '23514';
    END IF;

    IF NEW.event_type IN ('split', 'merged')
       AND EXISTS (
           SELECT 1
             FROM jsonb_array_elements_text(NEW.subject_place_ids) AS subject(value)
             JOIN jsonb_array_elements_text(NEW.successor_place_ids) AS successor(value)
               ON subject.value = successor.value
       ) THEN
        RAISE EXCEPTION 'Split and merge successors must use distinct place identities'
            USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_validate_historical_place_event_identity_semantics
    BEFORE INSERT ON kg_place.historical_place_events
    FOR EACH ROW EXECUTE FUNCTION kg_place.validate_historical_place_event_identity_semantics();
