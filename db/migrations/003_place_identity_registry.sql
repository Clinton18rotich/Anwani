-- Migration: Permanent place identity, versioned attributes and spatial features
-- This file is a DRAFT.
-- This file remains a DRAFT. Do not execute until the consolidated schema,
-- isolated PostgreSQL/PostGIS tests, privacy review and deployment approval pass.
-- CANONICAL IDENTITY DECISION: kg_place.place_records is the sole permanent
-- identity registry. Address profiles will use place_id and must not allocate a
-- competing address_id. Migration 002's independent address registry is superseded.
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

CREATE FUNCTION kg_place.reject_place_identity_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.place_id IS DISTINCT FROM OLD.place_id
       OR NEW.created_by_principal_ref IS DISTINCT FROM OLD.created_by_principal_ref
       OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
        RAISE EXCEPTION 'Permanent place identity is immutable'
            USING ERRCODE = '55000';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_place_records_identity_immutable
    BEFORE UPDATE OF place_id, created_by_principal_ref, created_at
    ON kg_place.place_records
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_place_identity_mutation();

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


-- Administrative crosswalk review ledger. Still protected by this migration's DRAFT gate.
-- Reviewer identity and delegated authority must be authenticated by the application;
-- this table stores the authenticated principal reference and decision evidence only.
CREATE TABLE kg_place.crosswalk_decision_events (
    decision_id VARCHAR(100) PRIMARY KEY
        CHECK (decision_id ~ '^[A-Za-z0-9][A-Za-z0-9._:-]{0,99}$'),
    relationship_id VARCHAR(100) NOT NULL
        CHECK (relationship_id ~ '^[A-Za-z0-9][A-Za-z0-9._:-]{0,99}$'),
    from_source_ref VARCHAR(20) NOT NULL
        CHECK (from_source_ref ~ '^SRC-[0-9]{3}$'),
    from_record_ref VARCHAR(200) NOT NULL,
    to_source_ref VARCHAR(20) NOT NULL
        CHECK (to_source_ref ~ '^SRC-[0-9]{3}$'),
    to_record_ref VARCHAR(200) NOT NULL,
    relationship_type VARCHAR(40) NOT NULL
        CHECK (relationship_type IN (
            'same_entity', 'contains', 'part_of', 'overlaps', 'adjacent_to',
            'historical_successor_of', 'historical_predecessor_of',
            'name_variant_of', 'staffing_serves', 'unresolved_candidate'
        )),
    decision VARCHAR(32) NOT NULL
        CHECK (decision IN (
            'corroborate', 'confirm', 'dispute', 'reject',
            'supersede', 'request_more_evidence'
        )),
    resulting_status VARCHAR(40) NOT NULL
        CHECK (resulting_status IN (
            'candidate', 'corroborated', 'authoritatively_confirmed',
            'disputed', 'rejected', 'superseded'
        )),
    reviewer_principal_ref VARCHAR(160) NOT NULL,
    reviewer_role VARCHAR(80) NOT NULL
        CHECK (reviewer_role IN (
            'geography_reviewer', 'senior_geography_reviewer',
            'competent_authority_representative'
        )),
    reason VARCHAR(4000) NOT NULL
        CHECK (length(btrim(reason)) >= 10),
    evidence_refs JSONB NOT NULL
        CHECK (jsonb_typeof(evidence_refs) = 'array'
               AND jsonb_array_length(evidence_refs) >= 1),
    valid_from DATE,
    valid_to DATE,
    recorded_at TIMESTAMPTZ NOT NULL,
    authority_basis VARCHAR(1000),
    supersedes_decision_id VARCHAR(100)
        REFERENCES kg_place.crosswalk_decision_events(decision_id)
        ON DELETE RESTRICT,
    CONSTRAINT chk_crosswalk_decision_validity
        CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from),
    CONSTRAINT chk_crosswalk_authoritative_confirmation
        CHECK (
            resulting_status <> 'authoritatively_confirmed'
            OR (
                decision = 'confirm'
                AND reviewer_role = 'competent_authority_representative'
                AND authority_basis IS NOT NULL
                AND length(btrim(authority_basis)) > 0
            )
        ),
    CONSTRAINT chk_crosswalk_rejected_decision
        CHECK (resulting_status <> 'rejected' OR decision = 'reject'),
    CONSTRAINT chk_crosswalk_disputed_decision
        CHECK (resulting_status <> 'disputed' OR decision = 'dispute')
);

CREATE INDEX idx_crosswalk_decisions_relationship_time
    ON kg_place.crosswalk_decision_events (relationship_id, recorded_at, decision_id);
CREATE INDEX idx_crosswalk_decisions_source_pair
    ON kg_place.crosswalk_decision_events
       (from_source_ref, from_record_ref, to_source_ref, to_record_ref, recorded_at DESC);

CREATE FUNCTION kg_place.validate_crosswalk_decision_event()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    evidence_item JSONB;
    previous_recorded_at TIMESTAMPTZ;
BEGIN
    -- Serialise concurrent writes for one relationship, including the first insert.
    PERFORM pg_advisory_xact_lock(hashtextextended(NEW.relationship_id, 0));

    SELECT max(recorded_at)
      INTO previous_recorded_at
      FROM kg_place.crosswalk_decision_events
     WHERE relationship_id = NEW.relationship_id;

    IF previous_recorded_at IS NOT NULL
       AND NEW.recorded_at < previous_recorded_at THEN
        RAISE EXCEPTION 'Crosswalk decision recorded_at cannot move backwards'
            USING ERRCODE = '23514';
    END IF;

    FOR evidence_item IN
        SELECT value FROM jsonb_array_elements(NEW.evidence_refs)
    LOOP
        IF jsonb_typeof(evidence_item) <> 'object'
           OR COALESCE(evidence_item ->> 'source_ref', '') !~ '^SRC-[0-9]{3}$'
           OR COALESCE(evidence_item ->> 'source_record_ref', '') = ''
           OR COALESCE(evidence_item ->> 'evidence_location', '') = '' THEN
            RAISE EXCEPTION 'Crosswalk evidence requires source_ref, source_record_ref and evidence_location'
                USING ERRCODE = '23514';
        END IF;
    END LOOP;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_validate_crosswalk_decision_event
    BEFORE INSERT ON kg_place.crosswalk_decision_events
    FOR EACH ROW EXECUTE FUNCTION kg_place.validate_crosswalk_decision_event();

CREATE TRIGGER trg_crosswalk_decisions_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.crosswalk_decision_events
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_place_history_mutation();
CREATE TRIGGER trg_crosswalk_decisions_no_truncate
    BEFORE TRUNCATE ON kg_place.crosswalk_decision_events
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_place_history_mutation();


-- Append-only reviewer grant and revocation events. Identity and issuer authority
-- must be authenticated by the application; this table does not establish either.
CREATE TABLE kg_place.reviewer_authority_events (
    event_id VARCHAR(200) PRIMARY KEY
        CHECK (event_id ~ '^[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}$'),
    event_type VARCHAR(16) NOT NULL
        CHECK (event_type IN ('grant', 'revoke')),
    principal_ref VARCHAR(200) NOT NULL,
    role VARCHAR(48),
    issuer_ref VARCHAR(200),
    grant_basis VARCHAR(4000),
    source_refs JSONB NOT NULL DEFAULT '[]'::jsonb
        CHECK (jsonb_typeof(source_refs) = 'array'),
    valid_from DATE,
    valid_to DATE,
    mandate_ref VARCHAR(200),
    mandate_basis VARCHAR(4000),
    grant_event_id VARCHAR(200)
        REFERENCES kg_place.reviewer_authority_events(event_id)
        ON DELETE RESTRICT,
    revoked_by VARCHAR(200),
    revocation_reason VARCHAR(4000),
    recorded_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT chk_reviewer_authority_event_shape CHECK (
        (event_type = 'grant'
         AND role IS NOT NULL
         AND role IN ('community_reviewer', 'geography_reviewer',
                      'senior_geography_reviewer', 'competent_authority_representative')
         AND issuer_ref IS NOT NULL
         AND grant_basis IS NOT NULL
         AND length(btrim(grant_basis)) >= 10
         AND valid_from IS NOT NULL
         AND (valid_to IS NULL OR valid_to >= valid_from)
         AND grant_event_id IS NULL
         AND revoked_by IS NULL
         AND revocation_reason IS NULL)
        OR
        (event_type = 'revoke'
         AND role IS NULL AND issuer_ref IS NULL AND grant_basis IS NULL
         AND valid_from IS NULL AND valid_to IS NULL
         AND mandate_ref IS NULL AND mandate_basis IS NULL
         AND grant_event_id IS NOT NULL
         AND revoked_by IS NOT NULL
         AND revocation_reason IS NOT NULL
         AND length(btrim(revocation_reason)) >= 10)
    ),
    CONSTRAINT chk_reviewer_competent_mandate CHECK (
        event_type <> 'grant'
        OR role <> 'competent_authority_representative'
        OR (mandate_ref IS NOT NULL AND mandate_basis IS NOT NULL
            AND length(btrim(mandate_basis)) >= 10)
    )
);

CREATE INDEX idx_reviewer_authority_principal_time
    ON kg_place.reviewer_authority_events (principal_ref, recorded_at, event_id);
CREATE INDEX idx_reviewer_authority_grant_ref
    ON kg_place.reviewer_authority_events (grant_event_id)
    WHERE event_type = 'revoke';

CREATE FUNCTION kg_place.validate_reviewer_authority_event()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    grant_principal TEXT;
    previous_recorded_at TIMESTAMPTZ;
    source_item JSONB;
BEGIN
    PERFORM pg_advisory_xact_lock(hashtextextended(NEW.principal_ref, 1));

    SELECT max(recorded_at) INTO previous_recorded_at
      FROM kg_place.reviewer_authority_events
     WHERE principal_ref = NEW.principal_ref;
    IF previous_recorded_at IS NOT NULL
       AND NEW.recorded_at < previous_recorded_at THEN
        RAISE EXCEPTION 'Reviewer authority recorded_at cannot move backwards'
            USING ERRCODE = '23514';
    END IF;

    IF NEW.event_type = 'grant' THEN
        FOR source_item IN SELECT value FROM jsonb_array_elements(NEW.source_refs)
        LOOP
            IF jsonb_typeof(source_item) <> 'string'
               OR source_item #>> '{}' !~ '^SRC-[0-9]{3}$' THEN
                RAISE EXCEPTION 'Reviewer grant contains invalid source reference'
                    USING ERRCODE = '23514';
            END IF;
        END LOOP;
    ELSE
        SELECT principal_ref INTO grant_principal
          FROM kg_place.reviewer_authority_events
         WHERE event_id = NEW.grant_event_id AND event_type = 'grant';
        IF grant_principal IS NULL OR grant_principal <> NEW.principal_ref THEN
            RAISE EXCEPTION 'Reviewer revocation must target a grant for the same principal'
                USING ERRCODE = '23503';
        END IF;
        IF EXISTS (
            SELECT 1 FROM kg_place.reviewer_authority_events
             WHERE event_type = 'revoke' AND grant_event_id = NEW.grant_event_id
        ) THEN
            RAISE EXCEPTION 'Reviewer grant has already been revoked'
                USING ERRCODE = '23505';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_validate_reviewer_authority_event
    BEFORE INSERT ON kg_place.reviewer_authority_events
    FOR EACH ROW EXECUTE FUNCTION kg_place.validate_reviewer_authority_event();
CREATE TRIGGER trg_reviewer_authority_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.reviewer_authority_events
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_place_history_mutation();
CREATE TRIGGER trg_reviewer_authority_no_truncate
    BEFORE TRUNCATE ON kg_place.reviewer_authority_events
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_place_history_mutation();


-- Evidence Vault metadata only. Binary objects remain in private object storage.
CREATE TABLE kg_place.evidence_objects (
    evidence_id VARCHAR(200) PRIMARY KEY
        CHECK (evidence_id ~ '^AEV-[A-Za-z0-9][A-Za-z0-9._-]{0,195}$'),
    evidence_type VARCHAR(40) NOT NULL
        CHECK (evidence_type IN ('gazette_notice','legal_instrument','county_register',
          'knbs_dataset','historical_map','boundary_document','community_photo',
          'community_observation','other')),
    title VARCHAR(300) NOT NULL CHECK (length(btrim(title)) > 0),
    source_ref VARCHAR(7) NOT NULL CHECK (source_ref ~ '^SRC-[0-9]{3}$'),
    source_record_ref VARCHAR(200) NOT NULL,
    sha256 CHAR(64) NOT NULL CHECK (sha256 ~ '^[a-f0-9]{64}$'),
    media_type VARCHAR(127) NOT NULL,
    byte_size BIGINT NOT NULL CHECK (byte_size >= 0),
    storage_ref VARCHAR(200) NOT NULL,
    privacy_class VARCHAR(24) NOT NULL
        CHECK (privacy_class IN ('public','restricted','confidential','personal_data')),
    licence_status VARCHAR(32) NOT NULL
        CHECK (licence_status IN ('redistribution_permitted','permission_required',
          'reference_only','restricted','unknown','public_domain')),
    initial_status VARCHAR(16) NOT NULL DEFAULT 'submitted'
        CHECK (initial_status IN ('submitted','quarantined')),
    captured_at TIMESTAMPTZ NOT NULL,
    submitted_by VARCHAR(200) NOT NULL,
    evidence_location VARCHAR(500) NOT NULL,
    valid_from DATE,
    valid_to DATE,
    supersedes_evidence_id VARCHAR(200)
        REFERENCES kg_place.evidence_objects(evidence_id) ON DELETE RESTRICT,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from),
    CHECK (evidence_id <> supersedes_evidence_id)
);

CREATE INDEX idx_evidence_source_record
    ON kg_place.evidence_objects (source_ref, source_record_ref);
CREATE INDEX idx_evidence_digest ON kg_place.evidence_objects (sha256);
CREATE INDEX idx_evidence_type_status
    ON kg_place.evidence_objects (evidence_type, initial_status);

CREATE TABLE kg_place.evidence_events (
    event_id VARCHAR(200) PRIMARY KEY
        CHECK (event_id ~ '^AEVE-[A-Za-z0-9][A-Za-z0-9._-]{0,194}$'),
    evidence_id VARCHAR(200) NOT NULL
        REFERENCES kg_place.evidence_objects(evidence_id) ON DELETE RESTRICT,
    event_type VARCHAR(24) NOT NULL
        CHECK (event_type IN ('registered','status_changed','access_granted','accessed','exported',
                              'integrity_checked','licence_reviewed')),
    resulting_status VARCHAR(16)
        CHECK (resulting_status IN ('submitted','quarantined','reviewed','accepted',
                                    'disputed','rejected','superseded')),
    actor_principal_ref VARCHAR(200) NOT NULL,
    purpose VARCHAR(500) NOT NULL,
    reason VARCHAR(4000),
    access_grant_ref VARCHAR(200),
    recorded_at TIMESTAMPTZ NOT NULL,
    event_metadata JSONB NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(event_metadata) = 'object'),
    CHECK ((event_type = 'status_changed' AND resulting_status IS NOT NULL)
        OR (event_type <> 'status_changed' AND resulting_status IS NULL))
);

CREATE INDEX idx_evidence_events_history
    ON kg_place.evidence_events (evidence_id, recorded_at, event_id);

CREATE FUNCTION kg_place.record_evidence_registration()
RETURNS trigger
LANGUAGE plpgsql
AS $evidence_registration$
BEGIN
    INSERT INTO kg_place.evidence_events (
        event_id,evidence_id,event_type,actor_principal_ref,purpose,recorded_at,event_metadata
    ) VALUES (
        'AEVE-' || substr(md5(NEW.evidence_id || NEW.recorded_at::text),1,32),
        NEW.evidence_id,'registered',NEW.submitted_by,
        'Evidence object registered in private metadata vault.',
        NEW.recorded_at,
        jsonb_build_object('source_ref',NEW.source_ref,'sha256',NEW.sha256,
                           'privacy_class',NEW.privacy_class,'licence_status',NEW.licence_status)
    );
    RETURN NEW;
END;
$evidence_registration$;

CREATE TRIGGER trg_record_evidence_registration
    AFTER INSERT ON kg_place.evidence_objects
    FOR EACH ROW EXECUTE FUNCTION kg_place.record_evidence_registration();

CREATE FUNCTION kg_place.validate_evidence_event()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    previous_at TIMESTAMPTZ;
    initial_state TEXT;
    previous_state TEXT;
BEGIN
    PERFORM pg_advisory_xact_lock(hashtextextended(NEW.evidence_id, 2));
    SELECT GREATEST(
               o.recorded_at,
               COALESCE((SELECT max(e.recorded_at)
                           FROM kg_place.evidence_events e
                          WHERE e.evidence_id = o.evidence_id), o.recorded_at)
           ), o.initial_status
      INTO previous_at, initial_state
      FROM kg_place.evidence_objects o
     WHERE o.evidence_id = NEW.evidence_id;
    IF previous_at IS NULL THEN
        RAISE EXCEPTION 'Evidence object does not exist' USING ERRCODE = '23503';
    END IF;
    IF NEW.recorded_at < previous_at THEN
        RAISE EXCEPTION 'Evidence event predates evidence registration' USING ERRCODE = '23514';
    END IF;
    SELECT resulting_status INTO previous_state
      FROM kg_place.evidence_events
     WHERE evidence_id = NEW.evidence_id AND event_type = 'status_changed'
     ORDER BY recorded_at DESC, event_id DESC LIMIT 1;
    IF NEW.event_type = 'status_changed' THEN
        IF previous_state IS NULL THEN previous_state := initial_state; END IF;
        IF previous_state = 'rejected' OR previous_state = 'superseded' THEN
            RAISE EXCEPTION 'Rejected or superseded evidence cannot be silently reopened'
                USING ERRCODE = '23514';
        END IF;
        IF NOT (
            (previous_state = 'submitted' AND NEW.resulting_status = 'quarantined')
            OR (previous_state = 'quarantined' AND NEW.resulting_status IN ('reviewed','rejected'))
            OR (previous_state = 'reviewed' AND NEW.resulting_status IN ('accepted','disputed','rejected'))
            OR (previous_state = 'disputed' AND NEW.resulting_status IN ('reviewed','accepted','rejected'))
            OR (previous_state = 'accepted' AND NEW.resulting_status IN ('disputed','superseded'))
        ) THEN
            RAISE EXCEPTION 'Invalid evidence status transition: % to %',
                previous_state, NEW.resulting_status USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_validate_evidence_event
    BEFORE INSERT ON kg_place.evidence_events
    FOR EACH ROW EXECUTE FUNCTION kg_place.validate_evidence_event();
CREATE TRIGGER trg_evidence_objects_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.evidence_objects
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_place_history_mutation();
CREATE TRIGGER trg_evidence_objects_no_truncate
    BEFORE TRUNCATE ON kg_place.evidence_objects
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_place_history_mutation();
CREATE TRIGGER trg_evidence_events_no_update_delete
    BEFORE UPDATE OR DELETE ON kg_place.evidence_events
    FOR EACH ROW EXECUTE FUNCTION kg_place.reject_place_history_mutation();
CREATE TRIGGER trg_evidence_events_no_truncate
    BEFORE TRUNCATE ON kg_place.evidence_events
    FOR EACH STATEMENT EXECUTE FUNCTION kg_place.reject_place_history_mutation();
