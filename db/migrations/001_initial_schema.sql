-- ============================================================
-- KenyaGeo Database Architecture
-- Migration: Baseline v2
-- Date: 2026-11-08
--
-- Purpose:
-- Establish the redesigned KenyaGeo geographical data
-- infrastructure.
--
-- This file is a DRAFT. It must not be executed until:
-- 1. All schema sections are complete.
-- 2. Static SQL review is complete.
-- 3. Isolated database testing succeeds.
-- 4. Explicit deployment approval is received.
--
-- Canonical baseline migration:
-- db/migrations/001_initial_schema.sql
--
-- ============================================================




-- ============================================================
-- 1. DATABASE EXTENSIONS
-- ============================================================

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS btree_gist;


-- ============================================================
-- 2. KENYAGEO SCHEMAS
-- ============================================================

CREATE SCHEMA IF NOT EXISTS kg_ref;
CREATE SCHEMA IF NOT EXISTS kg_spatial;
CREATE SCHEMA IF NOT EXISTS kg_provenance;
CREATE SCHEMA IF NOT EXISTS kg_registry;
CREATE SCHEMA IF NOT EXISTS kg_audit;


-- ============================================================
-- 3. MIGRATION TRACKING
-- ============================================================

CREATE TABLE kg_audit.schema_migrations (
    migration_id VARCHAR(100) PRIMARY KEY,
    description TEXT NOT NULL,
    checksum_sha256 VARCHAR(64) NOT NULL
        CHECK (checksum_sha256 ~ '^[0-9a-f]{64}$'),
    applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    execution_duration_ms BIGINT NOT NULL
        CHECK (execution_duration_ms >= 0),
    applied_by NAME NOT NULL DEFAULT CURRENT_USER
);


-- ============================================================
-- 4. CLASSIFICATION REFERENCE TABLES
-- ============================================================

-- Independent geographical classification systems
CREATE TABLE kg_ref.classification_systems (
    system_id VARCHAR(40) PRIMARY KEY,
    system_name VARCHAR(150) NOT NULL UNIQUE,
    responsible_authority VARCHAR(200),
    legal_basis TEXT,
    description TEXT,
    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (
            verification_status IN (
                'verified',
                'provisional',
                'disputed'
            )
        ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- Reusable geographical unit types
CREATE TABLE kg_ref.unit_types (
    unit_type_id VARCHAR(50) PRIMARY KEY,
    unit_type_name VARCHAR(120) NOT NULL,
    description TEXT
);


-- Unit types permitted within each classification system
-- Hierarchy levels are system-specific.
CREATE TABLE kg_ref.system_unit_types (
    system_id VARCHAR(40) NOT NULL,
    unit_type_id VARCHAR(50) NOT NULL,
    hierarchy_level SMALLINT NOT NULL
        CHECK (hierarchy_level > 0),

    PRIMARY KEY (system_id, unit_type_id),

    CONSTRAINT fk_system_unit_types_system
        FOREIGN KEY (system_id)
        REFERENCES kg_ref.classification_systems(system_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT fk_system_unit_types_unit_type
        FOREIGN KEY (unit_type_id)
        REFERENCES kg_ref.unit_types(unit_type_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT uq_system_hierarchy_level
        UNIQUE (system_id, hierarchy_level)
);


-- ============================================================
-- 5. PERMANENT GEOGRAPHICAL ENTITIES
-- ============================================================

-- One permanent identity for each geographical entity.
-- Classification-specific types and names are stored separately.
CREATE TABLE kg_ref.administrative_units (
    unit_id VARCHAR(60) PRIMARY KEY,

    canonical_name VARCHAR(200) NOT NULL,
    description TEXT,

    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (
            verification_status IN (
                'verified',
                'provisional',
                'disputed'
            )
        ),

    valid_from DATE,
    valid_to DATE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_administrative_unit_validity
        CHECK (
            valid_to IS NULL
            OR valid_from IS NULL
            OR valid_to >= valid_from
        )
);


-- ============================================================
-- 6. CLASSIFICATION SYSTEM MEMBERSHIPS
-- ============================================================

-- Connects permanent geographical entities to independent
-- classification systems.
--
-- One entity may have multiple simultaneous memberships
-- across different classification systems.
--
-- Membership periods within the same system cannot overlap.

CREATE TABLE kg_ref.unit_system_memberships (
    membership_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    unit_id VARCHAR(60) NOT NULL,
    system_id VARCHAR(40) NOT NULL,
    unit_type_id VARCHAR(50) NOT NULL,

    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (
            verification_status IN (
                'verified',
                'provisional',
                'disputed'
            )
        ),

    valid_from DATE,
    valid_to DATE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_membership_unit
        FOREIGN KEY (unit_id)
        REFERENCES kg_ref.administrative_units(unit_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT fk_membership_system_unit_type
        FOREIGN KEY (system_id, unit_type_id)
        REFERENCES kg_ref.system_unit_types(system_id, unit_type_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT chk_membership_validity
        CHECK (
            valid_to IS NULL
            OR valid_from IS NULL
            OR valid_to >= valid_from
        ),

    -- Supports composite references from membership-specific
    -- codes and other dependent records.
    CONSTRAINT uq_membership_unit
        UNIQUE (membership_id, unit_id),

    -- Prevents overlapping membership periods for the same
    -- geographical entity within the same classification system.
    CONSTRAINT ex_membership_periods
        EXCLUDE USING gist (
            unit_id WITH =,
            system_id WITH =,
            daterange(valid_from, valid_to, '[]') WITH &&
        )
);


-- ============================================================
-- 7. CLASSIFICATION-SPECIFIC GEOGRAPHICAL NAMES
-- ============================================================

CREATE TABLE kg_ref.unit_membership_names (
    name_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    membership_id BIGINT NOT NULL,

    name VARCHAR(200) NOT NULL,
    normalized_name VARCHAR(200),

    name_type VARCHAR(20) NOT NULL
        CHECK (
            name_type IN (
                'official',
                'alternative',
                'historical',
                'local'
            )
        ),

    language_code VARCHAR(35) NOT NULL DEFAULT 'und',

    valid_from DATE,
    valid_to DATE,

    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (
            verification_status IN (
                'verified',
                'provisional',
                'disputed'
            )
        ),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_membership_name_membership
        FOREIGN KEY (membership_id)
        REFERENCES kg_ref.unit_system_memberships(membership_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT chk_membership_name_validity
        CHECK (
            valid_to IS NULL
            OR valid_from IS NULL
            OR valid_to >= valid_from
        ),

    CONSTRAINT chk_membership_name_language
        CHECK (language_code = LOWER(language_code)),

    -- One official name per membership and language
    -- at any given point in time.
    CONSTRAINT ex_membership_official_names
        EXCLUDE USING gist (
            membership_id WITH =,
            language_code WITH =,
            daterange(valid_from, valid_to, '[]') WITH &&
        )
        WHERE (name_type = 'official')
);


-- ============================================================
-- 8. SAME-SYSTEM ADMINISTRATIVE RELATIONSHIPS
-- ============================================================

CREATE TABLE kg_ref.unit_relationships (
    relationship_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    parent_membership_id BIGINT NOT NULL,
    child_membership_id BIGINT NOT NULL,

    relationship_type VARCHAR(50) NOT NULL DEFAULT 'contains',

    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (
            verification_status IN (
                'verified',
                'provisional',
                'disputed'
            )
        ),

    valid_from DATE,
    valid_to DATE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_relationship_parent
        FOREIGN KEY (parent_membership_id)
        REFERENCES kg_ref.unit_system_memberships(membership_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT fk_relationship_child
        FOREIGN KEY (child_membership_id)
        REFERENCES kg_ref.unit_system_memberships(membership_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT chk_relationship_distinct_memberships
        CHECK (parent_membership_id <> child_membership_id),

    CONSTRAINT chk_relationship_validity
        CHECK (
            valid_to IS NULL
            OR valid_from IS NULL
            OR valid_to >= valid_from
        ),

    -- Prevent duplicate overlapping relationships between
    -- the same membership endpoints for the same relationship type.
    CONSTRAINT ex_duplicate_unit_relationships
        EXCLUDE USING gist (
            parent_membership_id WITH =,
            child_membership_id WITH =,
            relationship_type WITH =,
            daterange(valid_from, valid_to, '[]') WITH &&
        ),

    -- A child cannot have two simultaneous parents under
    -- the same-system containment hierarchy.
    CONSTRAINT ex_single_contains_parent
        EXCLUDE USING gist (
            child_membership_id WITH =,
            daterange(valid_from, valid_to, '[]') WITH &&
        )
        WHERE (relationship_type = 'contains')
);


-- ============================================================
-- 9. CROSS-SYSTEM GEOGRAPHICAL RELATIONSHIPS
-- ============================================================

CREATE TABLE kg_ref.cross_system_relationships (
    relationship_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    source_membership_id BIGINT NOT NULL,
    target_membership_id BIGINT NOT NULL,

    relationship_type VARCHAR(50) NOT NULL
        CHECK (
            relationship_type IN (
                'equivalent_to',
                'corresponds_to',
                'overlaps',
                'related_to'
            )
        ),

    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (
            verification_status IN (
                'verified',
                'provisional',
                'disputed'
            )
        ),

    valid_from DATE,
    valid_to DATE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_cross_relationship_source
        FOREIGN KEY (source_membership_id)
        REFERENCES kg_ref.unit_system_memberships(membership_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT fk_cross_relationship_target
        FOREIGN KEY (target_membership_id)
        REFERENCES kg_ref.unit_system_memberships(membership_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT chk_cross_relationship_distinct_memberships
        CHECK (source_membership_id <> target_membership_id),

    CONSTRAINT chk_cross_relationship_validity
        CHECK (
            valid_to IS NULL
            OR valid_from IS NULL
            OR valid_to >= valid_from
        ),

    CONSTRAINT ex_duplicate_cross_relationships
        EXCLUDE USING gist (
            source_membership_id WITH =,
            target_membership_id WITH =,
            relationship_type WITH =,
            daterange(valid_from, valid_to, '[]') WITH &&
        )
        WHERE (relationship_type <> 'equivalent_to'),

    -- Equivalent relationships are symmetric. Canonical endpoint
    -- ordering prevents reversed duplicates during overlapping periods.
    CONSTRAINT ex_equivalent_cross_relationships_symmetric
        EXCLUDE USING gist (
            (LEAST(source_membership_id, target_membership_id)) WITH =,
            (GREATEST(source_membership_id, target_membership_id)) WITH =,
            daterange(valid_from, valid_to, '[]') WITH &&
        )
        WHERE (relationship_type = 'equivalent_to')
);


-- ============================================================
-- ============================================================
-- RELATIONSHIP CLOSURE AUDIT
-- ============================================================

CREATE TABLE kg_audit.relationship_closure_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    unit_relationship_id BIGINT,
    cross_system_relationship_id BIGINT,

    closed_on DATE NOT NULL,

    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    database_actor NAME NOT NULL DEFAULT session_user,

    CONSTRAINT fk_closure_event_unit_relationship
        FOREIGN KEY (unit_relationship_id)
        REFERENCES kg_ref.unit_relationships(relationship_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT fk_closure_event_cross_relationship
        FOREIGN KEY (cross_system_relationship_id)
        REFERENCES kg_ref.cross_system_relationships(relationship_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT chk_closure_event_exactly_one_relationship
        CHECK (
            (unit_relationship_id IS NOT NULL)
            <>
            (cross_system_relationship_id IS NOT NULL)
        )
);

CREATE UNIQUE INDEX uq_closure_event_unit_relationship
    ON kg_audit.relationship_closure_events(unit_relationship_id)
    WHERE unit_relationship_id IS NOT NULL;

CREATE UNIQUE INDEX uq_closure_event_cross_relationship
    ON kg_audit.relationship_closure_events(cross_system_relationship_id)
    WHERE cross_system_relationship_id IS NOT NULL;


-- 10. DOCUMENTARY PROVENANCE AND EVIDENCE
-- ============================================================

-- Documentary and institutional sources.
CREATE TABLE kg_provenance.sources (
    source_id VARCHAR(60) PRIMARY KEY,

    title VARCHAR(300) NOT NULL,
    issuing_authority VARCHAR(200),
    document_type VARCHAR(100),

    publication_date DATE,
    source_url TEXT,
    licence TEXT,

    commercial_use_status VARCHAR(30) NOT NULL DEFAULT 'unassessed'
        CHECK (
            commercial_use_status IN (
                'permitted',
                'restricted',
                'prohibited',
                'unassessed'
            )
        ),

    verification_status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (
            verification_status IN (
                'verified',
                'provisional',
                'disputed',
                'pending'
            )
        ),

    notes TEXT,
    last_reviewed TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- Allowlisted categories of records that may receive evidence.
-- Target existence will be checked by a validation trigger.
CREATE TABLE kg_provenance.record_types (
    record_type VARCHAR(50) PRIMARY KEY,
    description TEXT NOT NULL
);


-- Documentary evidence attached to individual records.
CREATE TABLE kg_provenance.record_evidence (
    evidence_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    source_id VARCHAR(60) NOT NULL,
    record_type VARCHAR(50) NOT NULL,
    record_id VARCHAR(100) NOT NULL,

    page_reference VARCHAR(100),
    section_reference VARCHAR(200),
    evidence_description TEXT,

    verification_status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (
            verification_status IN (
                'verified',
                'provisional',
                'disputed',
                'pending'
            )
        ),

    reviewed_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_evidence_source
        FOREIGN KEY (source_id)
        REFERENCES kg_provenance.sources(source_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT fk_evidence_record_type
        FOREIGN KEY (record_type)
        REFERENCES kg_provenance.record_types(record_type)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
);


-- ============================================================
-- 11. OFFICIAL CODE REGISTRY
-- ============================================================

-- Independent official code systems.
CREATE TABLE kg_registry.code_systems (
    code_system_id VARCHAR(60) PRIMARY KEY,

    system_name VARCHAR(150) NOT NULL UNIQUE,
    issuing_authority VARCHAR(200),
    description TEXT,

    source_id VARCHAR(60),

    verification_status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (
            verification_status IN (
                'verified',
                'provisional',
                'disputed',
                'pending'
            )
        ),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_code_system_source
        FOREIGN KEY (source_id)
        REFERENCES kg_provenance.sources(source_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
);


-- Maps official code systems to the classifications
-- they are authorised to identify.
CREATE TABLE kg_registry.code_system_classifications (
    code_system_id VARCHAR(60) NOT NULL,
    system_id VARCHAR(40) NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (code_system_id, system_id),

    CONSTRAINT fk_code_classification_code_system
        FOREIGN KEY (code_system_id)
        REFERENCES kg_registry.code_systems(code_system_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT fk_code_classification_system
        FOREIGN KEY (system_id)
        REFERENCES kg_ref.classification_systems(system_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
);


-- Official geographical codes.
-- membership_id NULL means an entity-level code.
-- A populated membership_id means a classification-specific code.
CREATE TABLE kg_registry.unit_codes (
    code_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    unit_id VARCHAR(60) NOT NULL,
    membership_id BIGINT,

    code_system_id VARCHAR(60) NOT NULL,
    code_value VARCHAR(120) NOT NULL,

    valid_from DATE,
    valid_to DATE,

    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (
            verification_status IN (
                'verified',
                'provisional',
                'disputed'
            )
        ),

    notes TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_unit_code_unit
        FOREIGN KEY (unit_id)
        REFERENCES kg_ref.administrative_units(unit_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT fk_unit_code_membership
        FOREIGN KEY (membership_id, unit_id)
        REFERENCES kg_ref.unit_system_memberships(membership_id, unit_id)
        MATCH SIMPLE
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT fk_unit_code_system
        FOREIGN KEY (code_system_id)
        REFERENCES kg_registry.code_systems(code_system_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT chk_unit_code_validity
        CHECK (
            valid_to IS NULL
            OR valid_from IS NULL
            OR valid_to >= valid_from
        ),

    -- A code value cannot be assigned to different entities
    -- during overlapping periods within the same code system.
    CONSTRAINT ex_unit_code_periods
        EXCLUDE USING gist (
            code_system_id WITH =,
            code_value WITH =,
            daterange(valid_from, valid_to, '[]') WITH &&
        )
);


-- ============================================================
-- 12. SPATIAL FEATURES AND VERSIONED GEOMETRY
-- ============================================================

-- Controlled vocabulary for spatial feature categories.
CREATE TABLE kg_spatial.feature_types (
    feature_type_id VARCHAR(50) PRIMARY KEY,

    feature_type_name VARCHAR(150) NOT NULL UNIQUE,

    expected_geometry_type VARCHAR(40) NOT NULL
        CHECK (
            expected_geometry_type IN (
                'GEOMETRY',
                'POINT',
                'LINESTRING',
                'POLYGON',
                'MULTIPOINT',
                'MULTILINESTRING',
                'MULTIPOLYGON',
                'GEOMETRYCOLLECTION'
            )
        ),

    description TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- Permanent identity of a mapped spatial feature.
-- Geometry is deliberately stored in feature_versions.
CREATE TABLE kg_spatial.features (
    feature_id VARCHAR(60) PRIMARY KEY,

    unit_id VARCHAR(60),
    feature_type_id VARCHAR(50) NOT NULL,

    feature_name VARCHAR(200),

    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (
            verification_status IN (
                'verified',
                'provisional',
                'disputed'
            )
        ),

    -- Existence period of the feature itself.
    valid_from DATE,
    valid_to DATE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_feature_unit
        FOREIGN KEY (unit_id)
        REFERENCES kg_ref.administrative_units(unit_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT fk_feature_type
        FOREIGN KEY (feature_type_id)
        REFERENCES kg_spatial.feature_types(feature_type_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT chk_feature_validity
        CHECK (
            valid_to IS NULL
            OR valid_from IS NULL
            OR valid_to >= valid_from
        )
);


-- Immutable historical versions of spatial geometry.
CREATE TABLE kg_spatial.feature_versions (
    feature_version_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    feature_id VARCHAR(60) NOT NULL,

    geom geometry(Geometry, 4326) NOT NULL,

    source_id VARCHAR(60),

    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (
            verification_status IN (
                'verified',
                'provisional',
                'disputed'
            )
        ),

    -- Validity period of this geometry representation.
    valid_from DATE,
    valid_to DATE,

    recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_feature_version_feature
        FOREIGN KEY (feature_id)
        REFERENCES kg_spatial.features(feature_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT fk_feature_version_source
        FOREIGN KEY (source_id)
        REFERENCES kg_provenance.sources(source_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT chk_feature_version_validity
        CHECK (
            valid_to IS NULL
            OR valid_from IS NULL
            OR valid_to >= valid_from
        ),

    CONSTRAINT chk_feature_version_geometry_nonempty
        CHECK (NOT ST_IsEmpty(geom)),

    CONSTRAINT chk_feature_version_geometry_valid
        CHECK (ST_IsValid(geom)),

    -- One feature cannot have overlapping geometry-version periods.
    CONSTRAINT ex_feature_version_periods
        EXCLUDE USING gist (
            feature_id WITH =,
            daterange(valid_from, valid_to, '[]') WITH &&
        )
);


-- ============================================================
-- 13. SPATIAL AND FEATURE INDEXES
-- ============================================================

-- Geographic queries against versioned geometry.
CREATE INDEX idx_feature_versions_geom
    ON kg_spatial.feature_versions
    USING GIST (geom);

-- Feature-to-version lookup.
CREATE INDEX idx_feature_versions_feature
    ON kg_spatial.feature_versions(feature_id);

-- Provenance lookup for geometry versions.
CREATE INDEX idx_feature_versions_source
    ON kg_spatial.feature_versions(source_id)
    WHERE source_id IS NOT NULL;

-- Entity-to-feature lookup.
CREATE INDEX idx_features_unit
    ON kg_spatial.features(unit_id)
    WHERE unit_id IS NOT NULL;

-- Feature category filtering.
CREATE INDEX idx_features_type
    ON kg_spatial.features(feature_type_id);


-- ============================================================
-- 14. SPATIAL REFERENCE VIEWS
-- ============================================================

-- Current feature geometries.
CREATE VIEW kg_spatial.current_features AS
SELECT
    f.feature_id,
    f.unit_id,
    f.feature_type_id,
    f.feature_name,
    f.verification_status AS feature_verification_status,
    fv.feature_version_id,
    fv.geom,
    fv.valid_from,
    fv.valid_to,
    fv.verification_status AS geometry_verification_status,
    fv.source_id,
    fv.recorded_at
FROM kg_spatial.features f
JOIN kg_spatial.feature_versions fv
    ON fv.feature_id = f.feature_id
WHERE
    (f.valid_from IS NULL OR f.valid_from <= CURRENT_DATE)
    AND (f.valid_to IS NULL OR f.valid_to >= CURRENT_DATE)
    AND (fv.valid_from IS NULL OR fv.valid_from <= CURRENT_DATE)
    AND (fv.valid_to IS NULL OR fv.valid_to >= CURRENT_DATE);


-- Historical geometry versions that are no longer current.
CREATE VIEW kg_spatial.historical_features AS
SELECT
    f.feature_id,
    f.unit_id,
    f.feature_type_id,
    f.feature_name,
    fv.feature_version_id,
    fv.geom,
    fv.valid_from,
    fv.valid_to,
    fv.verification_status,
    fv.source_id,
    fv.recorded_at
FROM kg_spatial.features f
JOIN kg_spatial.feature_versions fv
    ON fv.feature_id = f.feature_id
WHERE
    fv.valid_to IS NOT NULL
    AND fv.valid_to < CURRENT_DATE;


-- Current features whose feature and geometry are both verified.
CREATE VIEW kg_spatial.verified_features AS
SELECT *
FROM kg_spatial.current_features
WHERE
    feature_verification_status = 'verified'
    AND geometry_verification_status = 'verified';


-- Spatial feature counts and verified feature counts per entity.
CREATE VIEW kg_spatial.entity_spatial_summary AS
SELECT
    u.unit_id,
    u.canonical_name,
    COUNT(DISTINCT f.feature_id) AS total_features,
    COUNT(DISTINCT vf.feature_id) AS verified_current_features
FROM kg_ref.administrative_units u
LEFT JOIN kg_spatial.features f
    ON f.unit_id = u.unit_id
LEFT JOIN kg_spatial.verified_features vf
    ON vf.unit_id = u.unit_id
GROUP BY
    u.unit_id,
    u.canonical_name;


-- ============================================================
-- 15. INTEGRITY FUNCTIONS: GROUP A
-- DETERMINISTIC ADVISORY LOCKING
-- ============================================================

-- Lock one logical resource for the duration of the transaction.
-- Namespaces prevent unrelated resource categories from sharing
-- the same logical lock key.

CREATE OR REPLACE FUNCTION kg_audit.lock_resource(
    p_namespace TEXT,
    p_resource_key TEXT
)
RETURNS VOID
LANGUAGE plpgsql
VOLATILE
AS $function$
BEGIN
    IF p_namespace IS NULL OR p_namespace = ''
       OR p_resource_key IS NULL OR p_resource_key = '' THEN
        RAISE EXCEPTION
            'Advisory lock namespace and resource key must not be empty';
    END IF;

    PERFORM pg_catalog.pg_advisory_xact_lock(
        pg_catalog.hashtextextended(
            p_namespace || ':' || p_resource_key,
            0
        )
    );
END;
$function$;


-- Lock two resources in lexical order.
-- This gives concurrent transactions a consistent lock order.

CREATE OR REPLACE FUNCTION kg_audit.lock_resources(
    p_namespace TEXT,
    p_first_key TEXT,
    p_second_key TEXT
)
RETURNS VOID
LANGUAGE plpgsql
VOLATILE
AS $function$
BEGIN
    IF p_namespace IS NULL OR p_namespace = ''
       OR p_first_key IS NULL OR p_first_key = ''
       OR p_second_key IS NULL OR p_second_key = '' THEN
        RAISE EXCEPTION
            'Advisory lock namespace and resource keys must not be empty';
    END IF;

    IF p_first_key <= p_second_key THEN
        PERFORM kg_audit.lock_resource(p_namespace, p_first_key);

        IF p_first_key <> p_second_key THEN
            PERFORM kg_audit.lock_resource(p_namespace, p_second_key);
        END IF;
    ELSE
        PERFORM kg_audit.lock_resource(p_namespace, p_second_key);
        PERFORM kg_audit.lock_resource(p_namespace, p_first_key);
    END IF;
END;
$function$;


-- Classification-system locking helper.

CREATE OR REPLACE FUNCTION kg_ref.lock_classification_systems(
    p_first_system_id TEXT,
    p_second_system_id TEXT
)
RETURNS VOID
LANGUAGE SQL
VOLATILE
AS $function$
    SELECT kg_audit.lock_resources(
        'classification_system',
        p_first_system_id,
        p_second_system_id
    );
$function$;


-- Unit-type locking helper.

CREATE OR REPLACE FUNCTION kg_ref.lock_unit_types(
    p_first_unit_type_id TEXT,
    p_second_unit_type_id TEXT
)
RETURNS VOID
LANGUAGE SQL
VOLATILE
AS $function$
    SELECT kg_audit.lock_resources(
        'unit_type',
        p_first_unit_type_id,
        p_second_unit_type_id
    );
$function$;


-- ============================================================
-- 16. INTEGRITY FUNCTIONS: GROUP B
-- ENTITY AND MEMBERSHIP TEMPORAL INTEGRITY
-- ============================================================

-- Protect permanent geographical entity identity and ensure
-- that changes to its existence period do not invalidate
-- existing memberships, codes, or spatial features.

CREATE OR REPLACE FUNCTION kg_ref.validate_administrative_unit_integrity()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    IF TG_OP = 'UPDATE' AND NEW.unit_id <> OLD.unit_id THEN
        RAISE EXCEPTION
            'Permanent geographical unit identity cannot be changed';
    END IF;

    PERFORM kg_audit.lock_resource(
        'administrative_unit',
        NEW.unit_id
    );

    IF TG_OP = 'UPDATE' THEN

        IF EXISTS (
            SELECT 1
            FROM kg_ref.unit_system_memberships m
            WHERE m.unit_id = NEW.unit_id
              AND (
                    (
                        NEW.valid_from IS NOT NULL
                        AND (
                            m.valid_from IS NULL
                            OR m.valid_from < NEW.valid_from
                        )
                    )
                    OR
                    (
                        NEW.valid_to IS NOT NULL
                        AND (
                            m.valid_to IS NULL
                            OR m.valid_to > NEW.valid_to
                        )
                    )
              )
        ) THEN
            RAISE EXCEPTION
                'Entity validity change would invalidate an existing classification membership';
        END IF;

        IF EXISTS (
            SELECT 1
            FROM kg_registry.unit_codes c
            WHERE c.unit_id = NEW.unit_id
              AND (
                    (
                        NEW.valid_from IS NOT NULL
                        AND (
                            c.valid_from IS NULL
                            OR c.valid_from < NEW.valid_from
                        )
                    )
                    OR
                    (
                        NEW.valid_to IS NOT NULL
                        AND (
                            c.valid_to IS NULL
                            OR c.valid_to > NEW.valid_to
                        )
                    )
              )
        ) THEN
            RAISE EXCEPTION
                'Entity validity change would invalidate an existing official code';
        END IF;

        IF EXISTS (
            SELECT 1
            FROM kg_spatial.features f
            WHERE f.unit_id = NEW.unit_id
              AND (
                    (
                        NEW.valid_from IS NOT NULL
                        AND (
                            f.valid_from IS NULL
                            OR f.valid_from < NEW.valid_from
                        )
                    )
                    OR
                    (
                        NEW.valid_to IS NOT NULL
                        AND (
                            f.valid_to IS NULL
                            OR f.valid_to > NEW.valid_to
                        )
                    )
              )
        ) THEN
            RAISE EXCEPTION
                'Entity validity change would invalidate an existing spatial feature';
        END IF;

    END IF;

    RETURN NEW;
END;
$function$;


-- Ensure that every membership lies within the existence
-- period of its permanent geographical entity.
-- Membership identity fields cannot be rewritten after creation.

CREATE OR REPLACE FUNCTION kg_ref.validate_membership_integrity()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
DECLARE
    v_entity_valid_from DATE;
    v_entity_valid_to DATE;
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF NEW.unit_id <> OLD.unit_id
           OR NEW.system_id <> OLD.system_id
           OR NEW.unit_type_id <> OLD.unit_type_id THEN
            RAISE EXCEPTION
                'Membership identity is immutable; close the old membership and create a new one';
        END IF;
    END IF;

    SELECT valid_from, valid_to
    INTO v_entity_valid_from, v_entity_valid_to
    FROM kg_ref.administrative_units
    WHERE unit_id = NEW.unit_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Geographical entity % does not exist',
            NEW.unit_id;
    END IF;

    PERFORM kg_audit.lock_resource(
        'administrative_unit',
        NEW.unit_id
    );


    IF v_entity_valid_from IS NOT NULL
       AND (
            NEW.valid_from IS NULL
            OR NEW.valid_from < v_entity_valid_from
       ) THEN
        RAISE EXCEPTION
            'Membership cannot begin before its geographical entity exists';
    END IF;

    IF v_entity_valid_to IS NOT NULL
       AND (
            NEW.valid_to IS NULL
            OR NEW.valid_to > v_entity_valid_to
       ) THEN
        RAISE EXCEPTION
            'Membership cannot continue beyond its geographical entity existence period';
    END IF;

    -- Protect existing relationships when membership dates change.
    IF TG_OP = 'UPDATE'
       AND (
            NEW.valid_from IS DISTINCT FROM OLD.valid_from
            OR NEW.valid_to IS DISTINCT FROM OLD.valid_to
       ) THEN

        -- Same-system parent relationships.
        IF EXISTS (
            SELECT 1
            FROM kg_ref.unit_relationships r
            WHERE r.parent_membership_id = OLD.membership_id
              AND (
                    (
                        NEW.valid_from IS NOT NULL
                        AND (
                            r.valid_from IS NULL
                            OR r.valid_from < NEW.valid_from
                        )
                    )
                    OR
                    (
                        NEW.valid_to IS NOT NULL
                        AND (
                            r.valid_to IS NULL
                            OR r.valid_to > NEW.valid_to
                        )
                    )
              )
        ) THEN
            RAISE EXCEPTION
                'Membership date change would invalidate an existing parent relationship';
        END IF;

        -- Same-system child relationships.
        IF EXISTS (
            SELECT 1
            FROM kg_ref.unit_relationships r
            WHERE r.child_membership_id = OLD.membership_id
              AND (
                    (
                        NEW.valid_from IS NOT NULL
                        AND (
                            r.valid_from IS NULL
                            OR r.valid_from < NEW.valid_from
                        )
                    )
                    OR
                    (
                        NEW.valid_to IS NOT NULL
                        AND (
                            r.valid_to IS NULL
                            OR r.valid_to > NEW.valid_to
                        )
                    )
              )
        ) THEN
            RAISE EXCEPTION
                'Membership date change would invalidate an existing child relationship';
        END IF;

        -- Cross-system source relationships.
        IF EXISTS (
            SELECT 1
            FROM kg_ref.cross_system_relationships r
            WHERE r.source_membership_id = OLD.membership_id
              AND (
                    (
                        NEW.valid_from IS NOT NULL
                        AND (
                            r.valid_from IS NULL
                            OR r.valid_from < NEW.valid_from
                        )
                    )
                    OR
                    (
                        NEW.valid_to IS NOT NULL
                        AND (
                            r.valid_to IS NULL
                            OR r.valid_to > NEW.valid_to
                        )
                    )
              )
        ) THEN
            RAISE EXCEPTION
                'Membership date change would invalidate an existing cross-system source relationship';
        END IF;

        -- Cross-system target relationships.
        IF EXISTS (
            SELECT 1
            FROM kg_ref.cross_system_relationships r
            WHERE r.target_membership_id = OLD.membership_id
              AND (
                    (
                        NEW.valid_from IS NOT NULL
                        AND (
                            r.valid_from IS NULL
                            OR r.valid_from < NEW.valid_from
                        )
                    )
                    OR
                    (
                        NEW.valid_to IS NOT NULL
                        AND (
                            r.valid_to IS NULL
                            OR r.valid_to > NEW.valid_to
                        )
                    )
              )
        ) THEN
            RAISE EXCEPTION
                'Membership date change would invalidate an existing cross-system target relationship';
        END IF;

        -- Protect existing official codes when membership dates change.
        IF EXISTS (
            SELECT 1
            FROM kg_registry.unit_codes c
            WHERE c.membership_id = OLD.membership_id
              AND (
                    (
                        NEW.valid_from IS NOT NULL
                        AND (
                            c.valid_from IS NULL
                            OR c.valid_from < NEW.valid_from
                        )
                    )
                    OR
                    (
                        NEW.valid_to IS NOT NULL
                        AND (
                            c.valid_to IS NULL
                            OR c.valid_to > NEW.valid_to
                        )
                    )
              )
        ) THEN
            RAISE EXCEPTION
                'Membership date change would invalidate an existing official code';
        END IF;

    END IF;

    RETURN NEW;
END;
$function$;


-- Entity integrity trigger.

CREATE TRIGGER trg_validate_administrative_unit_integrity
BEFORE INSERT OR UPDATE
ON kg_ref.administrative_units
FOR EACH ROW
EXECUTE FUNCTION kg_ref.validate_administrative_unit_integrity();


-- Membership integrity trigger.

CREATE TRIGGER trg_validate_membership_integrity
BEFORE INSERT OR UPDATE
ON kg_ref.unit_system_memberships
FOR EACH ROW
EXECUTE FUNCTION kg_ref.validate_membership_integrity();


-- ============================================================
-- PERMANENT RECORD DELETION PROTECTION
-- ============================================================

-- Permanent geographical identities and their historical
-- classification memberships must never be physically deleted.

CREATE OR REPLACE FUNCTION kg_audit.reject_protected_record_deletion()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    RAISE EXCEPTION
        'Deletion is prohibited for permanent record %.%',
        TG_TABLE_SCHEMA,
        TG_TABLE_NAME
        USING ERRCODE = '55000';
END;
$function$;

-- Protect permanent geographical entities.
CREATE TRIGGER trg_protect_administrative_unit_deletion
BEFORE DELETE
ON kg_ref.administrative_units
FOR EACH ROW
EXECUTE FUNCTION kg_audit.reject_protected_record_deletion();

-- Protect historical classification memberships.
CREATE TRIGGER trg_protect_membership_deletion
BEFORE DELETE
ON kg_ref.unit_system_memberships
FOR EACH ROW
EXECUTE FUNCTION kg_audit.reject_protected_record_deletion();


-- Prevent TRUNCATE from bypassing permanent-record protection.
CREATE TRIGGER trg_protect_administrative_unit_truncate
BEFORE TRUNCATE
ON kg_ref.administrative_units
FOR EACH STATEMENT
EXECUTE FUNCTION kg_audit.reject_protected_record_deletion();

CREATE TRIGGER trg_protect_membership_truncate
BEFORE TRUNCATE
ON kg_ref.unit_system_memberships
FOR EACH STATEMENT
EXECUTE FUNCTION kg_audit.reject_protected_record_deletion();


-- ============================================================
-- GROUP C: SAME-SYSTEM RELATIONSHIP INTEGRITY
-- ============================================================

CREATE OR REPLACE FUNCTION kg_ref.validate_unit_relationship()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
DECLARE
    v_parent_system_id VARCHAR(40);
    v_child_system_id VARCHAR(40);

    v_parent_unit_id VARCHAR(60);
    v_child_unit_id VARCHAR(60);

    v_parent_valid_from DATE;
    v_parent_valid_to DATE;
    v_child_valid_from DATE;
    v_child_valid_to DATE;

    v_parent_level SMALLINT;
    v_child_level SMALLINT;
BEGIN
    -- Retrieve immutable classification-system identities.
    SELECT system_id
    INTO v_parent_system_id
    FROM kg_ref.unit_system_memberships
    WHERE membership_id = NEW.parent_membership_id;

    SELECT system_id
    INTO v_child_system_id
    FROM kg_ref.unit_system_memberships
    WHERE membership_id = NEW.child_membership_id;

    IF v_parent_system_id IS NULL
       OR v_child_system_id IS NULL THEN
        RAISE EXCEPTION
            'Both relationship endpoints must reference existing memberships';
    END IF;

    -- Acquire classification locks in deterministic order.
    PERFORM kg_ref.lock_classification_systems(
        v_parent_system_id,
        v_child_system_id
    );

    -- Lock both membership rows in ascending ID order.
    PERFORM 1
    FROM kg_ref.unit_system_memberships
    WHERE membership_id IN (
        NEW.parent_membership_id,
        NEW.child_membership_id
    )
    ORDER BY membership_id
    FOR SHARE;

    -- Re-read parent membership and its hierarchy level.
    SELECT
        m.unit_id,
        m.valid_from,
        m.valid_to,
        sut.hierarchy_level
    INTO
        v_parent_unit_id,
        v_parent_valid_from,
        v_parent_valid_to,
        v_parent_level
    FROM kg_ref.unit_system_memberships m
    JOIN kg_ref.system_unit_types sut
      ON sut.system_id = m.system_id
     AND sut.unit_type_id = m.unit_type_id
    WHERE m.membership_id = NEW.parent_membership_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Parent membership or its classification definition is missing';
    END IF;

    -- Re-read child membership and its hierarchy level.
    SELECT
        m.unit_id,
        m.valid_from,
        m.valid_to,
        sut.hierarchy_level
    INTO
        v_child_unit_id,
        v_child_valid_from,
        v_child_valid_to,
        v_child_level
    FROM kg_ref.unit_system_memberships m
    JOIN kg_ref.system_unit_types sut
      ON sut.system_id = m.system_id
     AND sut.unit_type_id = m.unit_type_id
    WHERE m.membership_id = NEW.child_membership_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Child membership or its classification definition is missing';
    END IF;

    -- Both endpoints must belong to the same system.
    IF v_parent_system_id <> v_child_system_id THEN
        RAISE EXCEPTION
            'Same-system relationships require memberships from the same classification system';
    END IF;

    -- Different membership IDs must represent different entities.
    IF v_parent_unit_id = v_child_unit_id THEN
        RAISE EXCEPTION
            'A geographical entity cannot be related to itself';
    END IF;

    -- Enforce hierarchy direction for containment.
    IF NEW.relationship_type = 'contains'
       AND v_parent_level >= v_child_level THEN
        RAISE EXCEPTION
            'A containing parent must have a lower hierarchy level than its child';
    END IF;

    -- Relationship period must fit within parent membership.
    IF v_parent_valid_from IS NOT NULL
       AND (
            NEW.valid_from IS NULL
            OR NEW.valid_from < v_parent_valid_from
       ) THEN
        RAISE EXCEPTION
            'Relationship cannot begin before its parent membership';
    END IF;

    IF v_parent_valid_to IS NOT NULL
       AND (
            NEW.valid_to IS NULL
            OR NEW.valid_to > v_parent_valid_to
       ) THEN
        RAISE EXCEPTION
            'Relationship cannot continue beyond its parent membership';
    END IF;

    -- Relationship period must fit within child membership.
    IF v_child_valid_from IS NOT NULL
       AND (
            NEW.valid_from IS NULL
            OR NEW.valid_from < v_child_valid_from
       ) THEN
        RAISE EXCEPTION
            'Relationship cannot begin before its child membership';
    END IF;

    IF v_child_valid_to IS NOT NULL
       AND (
            NEW.valid_to IS NULL
            OR NEW.valid_to > v_child_valid_to
       ) THEN
        RAISE EXCEPTION
            'Relationship cannot continue beyond its child membership';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validate_unit_relationship
BEFORE INSERT OR UPDATE OF
    parent_membership_id,
    child_membership_id,
    relationship_type,
    valid_from,
    valid_to
ON kg_ref.unit_relationships
FOR EACH ROW
EXECUTE FUNCTION kg_ref.validate_unit_relationship();


-- ============================================================
-- GROUP C2: CROSS-SYSTEM RELATIONSHIP INTEGRITY
-- ============================================================

CREATE OR REPLACE FUNCTION kg_ref.validate_cross_system_relationship()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
DECLARE
    v_source_system_id VARCHAR(40);
    v_target_system_id VARCHAR(40);

    v_source_valid_from DATE;
    v_source_valid_to DATE;
    v_target_valid_from DATE;
    v_target_valid_to DATE;
BEGIN
    -- Identify the classification systems of both endpoints.
    SELECT system_id
    INTO v_source_system_id
    FROM kg_ref.unit_system_memberships
    WHERE membership_id = NEW.source_membership_id;

    SELECT system_id
    INTO v_target_system_id
    FROM kg_ref.unit_system_memberships
    WHERE membership_id = NEW.target_membership_id;

    IF v_source_system_id IS NULL
       OR v_target_system_id IS NULL THEN
        RAISE EXCEPTION
            'Both cross-system relationship endpoints must reference existing memberships';
    END IF;

    IF v_source_system_id = v_target_system_id THEN
        RAISE EXCEPTION
            'Cross-system relationships require different classification systems';
    END IF;

    -- Acquire classification locks in deterministic order.
    PERFORM kg_ref.lock_classification_systems(
        v_source_system_id,
        v_target_system_id
    );

    -- Lock both endpoint memberships in ascending ID order.
    PERFORM 1
    FROM kg_ref.unit_system_memberships
    WHERE membership_id IN (
        NEW.source_membership_id,
        NEW.target_membership_id
    )
    ORDER BY membership_id
    FOR SHARE;

    -- Re-read source membership validity.
    SELECT valid_from, valid_to
    INTO v_source_valid_from, v_source_valid_to
    FROM kg_ref.unit_system_memberships
    WHERE membership_id = NEW.source_membership_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Source membership is missing';
    END IF;

    -- Re-read target membership validity.
    SELECT valid_from, valid_to
    INTO v_target_valid_from, v_target_valid_to
    FROM kg_ref.unit_system_memberships
    WHERE membership_id = NEW.target_membership_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Target membership is missing';
    END IF;

    -- Relationship period must fit within source membership.
    IF v_source_valid_from IS NOT NULL
       AND (
            NEW.valid_from IS NULL
            OR NEW.valid_from < v_source_valid_from
       ) THEN
        RAISE EXCEPTION
            'Cross-system relationship cannot begin before its source membership';
    END IF;

    IF v_source_valid_to IS NOT NULL
       AND (
            NEW.valid_to IS NULL
            OR NEW.valid_to > v_source_valid_to
       ) THEN
        RAISE EXCEPTION
            'Cross-system relationship cannot continue beyond its source membership';
    END IF;

    -- Relationship period must fit within target membership.
    IF v_target_valid_from IS NOT NULL
       AND (
            NEW.valid_from IS NULL
            OR NEW.valid_from < v_target_valid_from
       ) THEN
        RAISE EXCEPTION
            'Cross-system relationship cannot begin before its target membership';
    END IF;

    IF v_target_valid_to IS NOT NULL
       AND (
            NEW.valid_to IS NULL
            OR NEW.valid_to > v_target_valid_to
       ) THEN
        RAISE EXCEPTION
            'Cross-system relationship cannot continue beyond its target membership';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validate_cross_system_relationship
BEFORE INSERT OR UPDATE OF
    source_membership_id,
    target_membership_id,
    relationship_type,
    valid_from,
    valid_to
ON kg_ref.cross_system_relationships
FOR EACH ROW
EXECUTE FUNCTION kg_ref.validate_cross_system_relationship();


-- ============================================================
-- GROUP C3: RELATIONSHIP HISTORICAL IMMUTABILITY
-- ============================================================

-- Protect same-system relationship identity and historical dates.
CREATE OR REPLACE FUNCTION kg_ref.enforce_unit_relationship_immutability()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    IF NEW.parent_membership_id IS DISTINCT FROM OLD.parent_membership_id
       OR NEW.child_membership_id IS DISTINCT FROM OLD.child_membership_id
       OR NEW.relationship_type IS DISTINCT FROM OLD.relationship_type
       OR NEW.valid_from IS DISTINCT FROM OLD.valid_from THEN
        RAISE EXCEPTION
            'Relationship identity and start date are immutable; create a new relationship record for corrections';
    END IF;

    -- An open-ended relationship may be closed exactly once.
    IF OLD.valid_to IS NOT NULL
       AND NEW.valid_to IS DISTINCT FROM OLD.valid_to THEN
        RAISE EXCEPTION
            'A closed relationship end date cannot be changed or reopened';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_enforce_unit_relationship_immutability
BEFORE UPDATE
ON kg_ref.unit_relationships
FOR EACH ROW
EXECUTE FUNCTION kg_ref.enforce_unit_relationship_immutability();


-- Protect cross-system relationship identity and historical dates.
CREATE OR REPLACE FUNCTION kg_ref.enforce_cross_system_relationship_immutability()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    IF NEW.source_membership_id IS DISTINCT FROM OLD.source_membership_id
       OR NEW.target_membership_id IS DISTINCT FROM OLD.target_membership_id
       OR NEW.relationship_type IS DISTINCT FROM OLD.relationship_type
       OR NEW.valid_from IS DISTINCT FROM OLD.valid_from THEN
        RAISE EXCEPTION
            'Cross-system relationship identity and start date are immutable; create a new relationship record for corrections';
    END IF;

    -- An open-ended relationship may be closed exactly once.
    IF OLD.valid_to IS NOT NULL
       AND NEW.valid_to IS DISTINCT FROM OLD.valid_to THEN
        RAISE EXCEPTION
            'A closed cross-system relationship end date cannot be changed or reopened';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_enforce_cross_system_relationship_immutability
BEFORE UPDATE
ON kg_ref.cross_system_relationships
FOR EACH ROW
EXECUTE FUNCTION kg_ref.enforce_cross_system_relationship_immutability();


-- ============================================================
-- GROUP C4: AUTOMATIC RELATIONSHIP CLOSURE AUDIT
-- ============================================================

-- Record closure of same-system relationships.
CREATE OR REPLACE FUNCTION kg_audit.record_unit_relationship_closure()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    IF OLD.valid_to IS NULL AND NEW.valid_to IS NOT NULL THEN
        INSERT INTO kg_audit.relationship_closure_events (
            unit_relationship_id,
            closed_on
        )
        VALUES (
            NEW.relationship_id,
            NEW.valid_to
        );
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_audit_unit_relationship_closure
AFTER UPDATE OF valid_to
ON kg_ref.unit_relationships
FOR EACH ROW
WHEN (OLD.valid_to IS NULL AND NEW.valid_to IS NOT NULL)
EXECUTE FUNCTION kg_audit.record_unit_relationship_closure();


-- Record closure of cross-system relationships.
CREATE OR REPLACE FUNCTION kg_audit.record_cross_system_relationship_closure()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    IF OLD.valid_to IS NULL AND NEW.valid_to IS NOT NULL THEN
        INSERT INTO kg_audit.relationship_closure_events (
            cross_system_relationship_id,
            closed_on
        )
        VALUES (
            NEW.relationship_id,
            NEW.valid_to
        );
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_audit_cross_system_relationship_closure
AFTER UPDATE OF valid_to
ON kg_ref.cross_system_relationships
FOR EACH ROW
WHEN (OLD.valid_to IS NULL AND NEW.valid_to IS NOT NULL)
EXECUTE FUNCTION kg_audit.record_cross_system_relationship_closure();


-- ============================================================
-- GROUP D1: OFFICIAL CODE ASSIGNMENT INTEGRITY
-- ============================================================

CREATE OR REPLACE FUNCTION kg_registry.validate_unit_code_integrity()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
DECLARE
    v_membership_unit_id VARCHAR(60);
    v_membership_system_id VARCHAR(40);
    v_membership_valid_from DATE;
    v_membership_valid_to DATE;
    v_membership_verification_status VARCHAR(20);

    v_entity_valid_from DATE;
    v_entity_valid_to DATE;
BEGIN
    -- Membership-level codes must lock and validate their
    -- membership before locking the geographical entity.
    IF NEW.membership_id IS NOT NULL THEN
        SELECT
            m.unit_id,
            m.system_id,
            m.valid_from,
            m.valid_to,
            m.verification_status
        INTO
            v_membership_unit_id,
            v_membership_system_id,
            v_membership_valid_from,
            v_membership_valid_to,
            v_membership_verification_status
        FROM kg_ref.unit_system_memberships m
        WHERE m.membership_id = NEW.membership_id
        FOR SHARE;

        IF NOT FOUND THEN
            RAISE EXCEPTION
                'Official code references a nonexistent membership';
        END IF;

        IF v_membership_unit_id IS DISTINCT FROM NEW.unit_id THEN
            RAISE EXCEPTION
                'Official code unit_id does not match its membership';
        END IF;
    END IF;

    -- Lock the geographical entity before acquiring its
    -- advisory transaction lock.
    SELECT
        u.valid_from,
        u.valid_to
    INTO
        v_entity_valid_from,
        v_entity_valid_to
    FROM kg_ref.administrative_units u
    WHERE u.unit_id = NEW.unit_id
    FOR SHARE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Official code references a nonexistent geographical entity';
    END IF;

    PERFORM kg_audit.lock_resource(
        'administrative_unit',
        NEW.unit_id
    );

    -- A verified code requires a verified membership.
    IF NEW.membership_id IS NOT NULL
       AND NEW.verification_status = 'verified'
       AND v_membership_verification_status <> 'verified' THEN
        RAISE EXCEPTION
            'A verified official code requires a verified membership';
    END IF;

    -- The code validity period must fit within the entity period.
    IF (
        v_entity_valid_from IS NOT NULL
        AND (
            NEW.valid_from IS NULL
            OR NEW.valid_from < v_entity_valid_from
        )
    ) OR (
        v_entity_valid_to IS NOT NULL
        AND (
            NEW.valid_to IS NULL
            OR NEW.valid_to > v_entity_valid_to
        )
    ) THEN
        RAISE EXCEPTION
            'Official code validity period must fall within the geographical entity validity period';
    END IF;

    -- Membership-level codes must also fit within the
    -- membership validity period and its authorised classification.
    IF NEW.membership_id IS NOT NULL THEN

        IF (
            v_membership_valid_from IS NOT NULL
            AND (
                NEW.valid_from IS NULL
                OR NEW.valid_from < v_membership_valid_from
            )
        ) OR (
            v_membership_valid_to IS NOT NULL
            AND (
                NEW.valid_to IS NULL
                OR NEW.valid_to > v_membership_valid_to
            )
        ) THEN
            RAISE EXCEPTION
                'Official code validity period must fall within its membership validity period';
        END IF;

        -- Lock the authorisation mapping against concurrent deletion.
        PERFORM 1
        FROM kg_registry.code_system_classifications csc
        WHERE csc.code_system_id = NEW.code_system_id
          AND csc.system_id = v_membership_system_id
        FOR KEY SHARE;

        IF NOT FOUND THEN
            RAISE EXCEPTION
                'Code system % is not authorised for classification system %',
                NEW.code_system_id,
                v_membership_system_id;
        END IF;
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validate_unit_code_integrity
BEFORE INSERT OR UPDATE
ON kg_registry.unit_codes
FOR EACH ROW
EXECUTE FUNCTION kg_registry.validate_unit_code_integrity();


-- ============================================================
-- GROUP D2: OFFICIAL CODE HISTORICAL IMMUTABILITY
-- ============================================================

CREATE OR REPLACE FUNCTION kg_registry.enforce_unit_code_immutability()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    -- Code identity and historical start date are immutable.
    IF NEW.code_id IS DISTINCT FROM OLD.code_id
       OR NEW.unit_id IS DISTINCT FROM OLD.unit_id
       OR NEW.membership_id IS DISTINCT FROM OLD.membership_id
       OR NEW.code_system_id IS DISTINCT FROM OLD.code_system_id
       OR NEW.code_value IS DISTINCT FROM OLD.code_value
       OR NEW.valid_from IS DISTINCT FROM OLD.valid_from THEN
        RAISE EXCEPTION
            'Official code identity and start date are immutable; create a new code assignment for corrections';
    END IF;

    -- A closed code assignment cannot be changed or reopened.
    IF OLD.valid_to IS NOT NULL
       AND NEW.valid_to IS DISTINCT FROM OLD.valid_to THEN
        RAISE EXCEPTION
            'A closed official code assignment end date cannot be changed or reopened';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_enforce_unit_code_immutability
BEFORE UPDATE
ON kg_registry.unit_codes
FOR EACH ROW
EXECUTE FUNCTION kg_registry.enforce_unit_code_immutability();


-- ============================================================
-- GROUP D3A: CODE-SYSTEM VERIFICATION INTEGRITY
-- ============================================================

CREATE OR REPLACE FUNCTION kg_registry.validate_code_system_verification()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
DECLARE
    v_source_status VARCHAR(20);
BEGIN
    IF TG_OP = 'UPDATE' THEN

        -- A verified code system cannot lose or replace
        -- its established documentary source.
        IF OLD.verification_status = 'verified'
           AND NEW.source_id IS DISTINCT FROM OLD.source_id THEN
            RAISE EXCEPTION
                'The documentary source of a verified code system cannot be changed';
        END IF;

        -- A code system supporting verified assignments
        -- cannot be downgraded.
        IF OLD.verification_status = 'verified'
           AND NEW.verification_status <> 'verified'
           AND EXISTS (
                SELECT 1
                FROM kg_registry.unit_codes c
                WHERE c.code_system_id = OLD.code_system_id
                  AND c.verification_status = 'verified'
           ) THEN
            RAISE EXCEPTION
                'A code system supporting verified code assignments cannot be downgraded';
        END IF;

        -- Do not replace the source while verified codes
        -- depend on this code system.
        IF NEW.source_id IS DISTINCT FROM OLD.source_id
           AND EXISTS (
                SELECT 1
                FROM kg_registry.unit_codes c
                WHERE c.code_system_id = OLD.code_system_id
                  AND c.verification_status = 'verified'
           ) THEN
            RAISE EXCEPTION
                'The source of a code system with verified assignments cannot be changed';
        END IF;
    END IF;

    -- Every verified code system must have a verified source.
    IF NEW.verification_status = 'verified' THEN

        IF NEW.source_id IS NULL THEN
            RAISE EXCEPTION
                'A verified code system requires a documentary source';
        END IF;

        SELECT s.verification_status
        INTO v_source_status
        FROM kg_provenance.sources s
        WHERE s.source_id = NEW.source_id;

        IF NOT FOUND OR v_source_status <> 'verified' THEN
            RAISE EXCEPTION
                'A verified code system requires a verified documentary source';
        END IF;
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validate_code_system_verification
BEFORE INSERT OR UPDATE
ON kg_registry.code_systems
FOR EACH ROW
EXECUTE FUNCTION kg_registry.validate_code_system_verification();


-- ============================================================
-- GROUP D3B: DOCUMENTARY SOURCE VERIFICATION PROTECTION
-- ============================================================

CREATE OR REPLACE FUNCTION kg_provenance.protect_verified_source_dependencies()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    -- A source supporting a verified code system cannot
    -- be downgraded, even if no verified codes depend on it.
    IF NEW.verification_status <> 'verified'
       AND EXISTS (
            SELECT 1
            FROM kg_registry.code_systems cs
            WHERE cs.source_id = OLD.source_id
              AND cs.verification_status = 'verified'
       ) THEN
        RAISE EXCEPTION
            'A source supporting a verified code system cannot be downgraded';
    END IF;

    -- A source supporting verified evidence for a verified
    -- official code cannot be downgraded.
    IF NEW.verification_status <> 'verified'
       AND EXISTS (
            SELECT 1
            FROM kg_provenance.record_evidence e
            JOIN kg_registry.unit_codes c
              ON e.record_type = 'unit_code'
             AND e.record_id = c.code_id::TEXT
            WHERE e.source_id = OLD.source_id
              AND e.verification_status = 'verified'
              AND c.verification_status = 'verified'
       ) THEN
        RAISE EXCEPTION
            'A source supporting verified evidence for a verified official code cannot be downgraded';
    END IF;

    -- A source supporting verified evidence for a verified
    -- membership cannot be downgraded.
    IF NEW.verification_status <> 'verified'
       AND EXISTS (
            SELECT 1
            FROM kg_provenance.record_evidence e
            JOIN kg_ref.unit_system_memberships m
              ON e.record_type = 'unit_membership'
             AND e.record_id = m.membership_id::TEXT
            WHERE e.source_id = OLD.source_id
              AND e.verification_status = 'verified'
              AND m.verification_status = 'verified'
       ) THEN
        RAISE EXCEPTION
            'A source supporting verified evidence for a verified membership cannot be downgraded';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_protect_verified_source_dependencies
BEFORE UPDATE OF verification_status
ON kg_provenance.sources
FOR EACH ROW
WHEN (OLD.verification_status IS DISTINCT FROM NEW.verification_status)
EXECUTE FUNCTION kg_provenance.protect_verified_source_dependencies();


-- ============================================================
-- GROUP D3 LOCKING: STATEMENT-LEVEL VERIFICATION LOCK
-- ============================================================

CREATE OR REPLACE FUNCTION kg_audit.acquire_verification_chain_lock()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    -- Acquire the shared verification lock before row-level
    -- validation and dependency checks begin.
    PERFORM kg_audit.lock_resource(
        'verification_chain',
        'global'
    );

    RETURN NULL;
END;
$function$;

-- Documentary source verification changes.
CREATE TRIGGER trg_lock_source_verification_chain
BEFORE UPDATE OF verification_status
ON kg_provenance.sources
FOR EACH STATEMENT
EXECUTE FUNCTION kg_audit.acquire_verification_chain_lock();

-- Documentary evidence changes.
CREATE TRIGGER trg_lock_evidence_verification_chain
BEFORE INSERT OR UPDATE OR DELETE
ON kg_provenance.record_evidence
FOR EACH STATEMENT
EXECUTE FUNCTION kg_audit.acquire_verification_chain_lock();

-- Code-system changes.
CREATE TRIGGER trg_lock_code_system_verification_chain
BEFORE INSERT OR UPDATE OR DELETE
ON kg_registry.code_systems
FOR EACH STATEMENT
EXECUTE FUNCTION kg_audit.acquire_verification_chain_lock();

-- Classification authorisation changes.
CREATE TRIGGER trg_lock_code_classification_verification_chain
BEFORE INSERT OR UPDATE OR DELETE
ON kg_registry.code_system_classifications
FOR EACH STATEMENT
EXECUTE FUNCTION kg_audit.acquire_verification_chain_lock();

-- Official code assignment changes.
CREATE TRIGGER trg_lock_unit_code_verification_chain
BEFORE INSERT OR UPDATE OR DELETE
ON kg_registry.unit_codes
FOR EACH STATEMENT
EXECUTE FUNCTION kg_audit.acquire_verification_chain_lock();

-- Membership verification changes.
CREATE TRIGGER trg_lock_membership_verification_chain
BEFORE UPDATE OF verification_status
ON kg_ref.unit_system_memberships
FOR EACH STATEMENT
EXECUTE FUNCTION kg_audit.acquire_verification_chain_lock();

-- Geographical entity verification changes.
CREATE TRIGGER trg_lock_entity_verification_chain
BEFORE UPDATE OF verification_status
ON kg_ref.administrative_units
FOR EACH STATEMENT
EXECUTE FUNCTION kg_audit.acquire_verification_chain_lock();


-- ============================================================
-- GROUP D2C: PERMANENT OFFICIAL CODE RECORD PROTECTION
-- ============================================================

-- Official code assignments are historical records.
-- Corrections must create new assignments, not delete old ones.
CREATE TRIGGER trg_protect_unit_code_deletion
BEFORE DELETE
ON kg_registry.unit_codes
FOR EACH ROW
EXECUTE FUNCTION kg_audit.reject_protected_record_deletion();

-- Prevent TRUNCATE from bypassing permanent-record protection.
CREATE TRIGGER trg_protect_unit_code_truncate
BEFORE TRUNCATE
ON kg_registry.unit_codes
FOR EACH STATEMENT
EXECUTE FUNCTION kg_audit.reject_protected_record_deletion();


-- ============================================================
-- GROUP D3C: OFFICIAL CODE EVIDENCE INTEGRITY
-- ============================================================

-- Register official code assignments as evidence targets.
INSERT INTO kg_provenance.record_types (
    record_type,
    description
)
VALUES (
    'unit_code',
    'Official geographical code assignment'
)
ON CONFLICT (record_type) DO NOTHING;

-- Register geographical classification memberships as evidence targets.
INSERT INTO kg_provenance.record_types (
    record_type,
    description
)
VALUES (
    'unit_membership',
    'Geographical classification membership'
)
ON CONFLICT (record_type) DO NOTHING;


-- Validate polymorphic evidence references to official codes.
CREATE OR REPLACE FUNCTION kg_provenance.validate_unit_code_evidence_target()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    IF NEW.record_type IN ('unit_code', 'unit_membership') THEN

        IF NEW.record_id !~ '^[1-9][0-9]*$' THEN
            RAISE EXCEPTION
                'Official code or membership evidence requires a canonical positive numeric record_id';
        END IF;

        IF NEW.record_type = 'unit_code' THEN
            IF NOT EXISTS (
                SELECT 1
                FROM kg_registry.unit_codes c
                WHERE c.code_id::TEXT = NEW.record_id
            ) THEN
                RAISE EXCEPTION
                    'Evidence references a nonexistent official code assignment';
            END IF;

        ELSIF NEW.record_type = 'unit_membership' THEN
            IF NOT EXISTS (
                SELECT 1
                FROM kg_ref.unit_system_memberships m
                WHERE m.membership_id::TEXT = NEW.record_id
            ) THEN
                RAISE EXCEPTION
                    'Evidence references a nonexistent geographical membership';
            END IF;
        END IF;
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validate_unit_code_evidence_target
BEFORE INSERT OR UPDATE
ON kg_provenance.record_evidence
FOR EACH ROW
EXECUTE FUNCTION kg_provenance.validate_unit_code_evidence_target();


-- Preserve documentary evidence identity after creation.
CREATE OR REPLACE FUNCTION kg_provenance.enforce_record_evidence_immutability()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    -- Documentary evidence identity is immutable after creation.
    IF NEW.source_id IS DISTINCT FROM OLD.source_id
       OR NEW.record_type IS DISTINCT FROM OLD.record_type
       OR NEW.record_id IS DISTINCT FROM OLD.record_id THEN
        RAISE EXCEPTION
            'Documentary evidence identity is immutable; create a new evidence record for corrections';
    END IF;

    -- Verified evidence supporting a verified official code
    -- cannot be downgraded.
    IF OLD.record_type = 'unit_code'
       AND OLD.verification_status = 'verified'
       AND NEW.verification_status <> 'verified'
       AND EXISTS (
            SELECT 1
            FROM kg_registry.unit_codes c
            WHERE c.code_id::TEXT = OLD.record_id
              AND c.verification_status = 'verified'
       ) THEN
        RAISE EXCEPTION
            'Verified evidence supporting a verified official code cannot be downgraded';
    END IF;

    -- Verified evidence supporting a verified membership
    -- cannot be downgraded.
    IF OLD.record_type = 'unit_membership'
       AND OLD.verification_status = 'verified'
       AND NEW.verification_status <> 'verified'
       AND EXISTS (
            SELECT 1
            FROM kg_ref.unit_system_memberships m
            WHERE m.membership_id::TEXT = OLD.record_id
              AND m.verification_status = 'verified'
       ) THEN
        RAISE EXCEPTION
            'Verified evidence supporting a verified membership cannot be downgraded';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_enforce_record_evidence_immutability
BEFORE UPDATE
ON kg_provenance.record_evidence
FOR EACH ROW
EXECUTE FUNCTION kg_provenance.enforce_record_evidence_immutability();


-- Prevent deletion of verified evidence supporting verified codes.
CREATE OR REPLACE FUNCTION kg_provenance.protect_verified_unit_code_evidence_deletion()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    -- Verified evidence supporting a verified official code
    -- cannot be deleted.
    IF OLD.record_type = 'unit_code'
       AND OLD.verification_status = 'verified'
       AND EXISTS (
            SELECT 1
            FROM kg_registry.unit_codes c
            WHERE c.code_id::TEXT = OLD.record_id
              AND c.verification_status = 'verified'
       ) THEN
        RAISE EXCEPTION
            'Verified evidence supporting a verified official code cannot be deleted';
    END IF;

    -- Verified evidence supporting a verified membership
    -- cannot be deleted.
    IF OLD.record_type = 'unit_membership'
       AND OLD.verification_status = 'verified'
       AND EXISTS (
            SELECT 1
            FROM kg_ref.unit_system_memberships m
            WHERE m.membership_id::TEXT = OLD.record_id
              AND m.verification_status = 'verified'
       ) THEN
        RAISE EXCEPTION
            'Verified evidence supporting a verified membership cannot be deleted';
    END IF;

    RETURN OLD;
END;
$function$;

CREATE TRIGGER trg_protect_verified_unit_code_evidence_deletion
BEFORE DELETE
ON kg_provenance.record_evidence
FOR EACH ROW
EXECUTE FUNCTION kg_provenance.protect_verified_unit_code_evidence_deletion();


-- ============================================================
-- GROUP D3D: OFFICIAL CODE VERIFICATION CHAIN
-- ============================================================

CREATE OR REPLACE FUNCTION kg_registry.validate_unit_code_verification()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
DECLARE
    v_code_system_status VARCHAR(20);
    v_code_system_source_status VARCHAR(20);
BEGIN
    -- Apply documentary verification requirements only
    -- when an official code is marked verified.
    IF NEW.verification_status = 'verified' THEN

        -- Retrieve the code system and its documentary source.
        SELECT
            cs.verification_status,
            s.verification_status
        INTO
            v_code_system_status,
            v_code_system_source_status
        FROM kg_registry.code_systems cs
        LEFT JOIN kg_provenance.sources s
            ON s.source_id = cs.source_id
        WHERE cs.code_system_id = NEW.code_system_id;

        IF NOT FOUND
           OR v_code_system_status <> 'verified'
           OR v_code_system_source_status IS DISTINCT FROM 'verified' THEN
            RAISE EXCEPTION
                'A verified official code requires a verified code system and verified documentary source';
        END IF;

        -- Require at least one verified evidence record
        -- whose own documentary source is verified.
        IF NOT EXISTS (
            SELECT 1
            FROM kg_provenance.record_evidence e
            JOIN kg_provenance.sources s
                ON s.source_id = e.source_id
            WHERE e.record_type = 'unit_code'
              AND e.record_id = NEW.code_id::TEXT
              AND e.verification_status = 'verified'
              AND s.verification_status = 'verified'
        ) THEN
            RAISE EXCEPTION
                'A verified official code requires verified evidence backed by a verified documentary source';
        END IF;
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validate_unit_code_verification
BEFORE INSERT OR UPDATE
ON kg_registry.unit_codes
FOR EACH ROW
EXECUTE FUNCTION kg_registry.validate_unit_code_verification();


-- ============================================================
-- D3E: VERIFIED MEMBERSHIP DEPENDENCY PROTECTION
-- ============================================================

CREATE OR REPLACE FUNCTION kg_ref.protect_verified_membership_code_dependencies()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    -- A verified membership cannot be downgraded while
    -- verified official code assignments depend on it.
    IF OLD.verification_status = 'verified'
       AND NEW.verification_status <> 'verified'
       AND EXISTS (
            SELECT 1
            FROM kg_registry.unit_codes c
            WHERE c.membership_id = OLD.membership_id
              AND c.verification_status = 'verified'
       ) THEN
        RAISE EXCEPTION
            'A membership supporting verified official code assignments cannot be downgraded';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_protect_verified_membership_code_dependencies
BEFORE UPDATE OF verification_status
ON kg_ref.unit_system_memberships
FOR EACH ROW
WHEN (OLD.verification_status IS DISTINCT FROM NEW.verification_status)
EXECUTE FUNCTION kg_ref.protect_verified_membership_code_dependencies();


-- ============================================================
-- D3F: GEOGRAPHICAL MEMBERSHIP VERIFICATION CHAIN
-- ============================================================

CREATE OR REPLACE FUNCTION kg_ref.validate_membership_verification()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    -- A verified membership requires at least one verified
    -- documentary evidence record backed by a verified source.
    IF NEW.verification_status = 'verified' THEN

        IF NOT EXISTS (
            SELECT 1
            FROM kg_provenance.record_evidence e
            JOIN kg_provenance.sources s
                ON s.source_id = e.source_id
            WHERE e.record_type = 'unit_membership'
              AND e.record_id = NEW.membership_id::TEXT
              AND e.verification_status = 'verified'
              AND s.verification_status = 'verified'
        ) THEN
            RAISE EXCEPTION
                'A verified membership requires verified evidence backed by a verified documentary source';
        END IF;
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validate_membership_verification
BEFORE INSERT OR UPDATE
ON kg_ref.unit_system_memberships
FOR EACH ROW
EXECUTE FUNCTION kg_ref.validate_membership_verification();

-- Serialize membership inserts with other verification-chain changes.
CREATE TRIGGER trg_lock_membership_insert_verification_chain
BEFORE INSERT
ON kg_ref.unit_system_memberships
FOR EACH STATEMENT
EXECUTE FUNCTION kg_audit.acquire_verification_chain_lock();


-- ============================================================
-- GROUP S1: SPATIAL FEATURE IDENTITY AND TEMPORAL INTEGRITY
-- ============================================================

-- Preserve permanent feature identity and ensure that feature
-- periods remain within their parent entity and geometry versions.

CREATE OR REPLACE FUNCTION kg_spatial.validate_feature_integrity()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
DECLARE
    v_unit_valid_from DATE;
    v_unit_valid_to DATE;
BEGIN
    -- Permanent feature identity cannot be rewritten.
    IF TG_OP = 'UPDATE' THEN
        IF NEW.feature_id IS DISTINCT FROM OLD.feature_id
           OR NEW.unit_id IS DISTINCT FROM OLD.unit_id
           OR NEW.feature_type_id IS DISTINCT FROM OLD.feature_type_id THEN
            RAISE EXCEPTION
                'Spatial feature identity is immutable; create a new feature for corrections';
        END IF;
    END IF;

    -- Features without an administrative-unit association
    -- are permitted and have no parent-unit date constraint.
    IF NEW.unit_id IS NOT NULL THEN

        -- Serialize feature changes with parent entity changes.
        SELECT valid_from, valid_to
        INTO v_unit_valid_from, v_unit_valid_to
        FROM kg_ref.administrative_units
        WHERE unit_id = NEW.unit_id
        FOR UPDATE;

        IF NOT FOUND THEN
            RAISE EXCEPTION
                'Administrative unit % does not exist',
                NEW.unit_id;
        END IF;

        PERFORM kg_audit.lock_resource(
            'administrative_unit',
            NEW.unit_id
        );

        IF v_unit_valid_from IS NOT NULL
           AND (
               NEW.valid_from IS NULL
               OR NEW.valid_from < v_unit_valid_from
           ) THEN
            RAISE EXCEPTION
                'Spatial feature cannot begin before its administrative unit exists';
        END IF;

        IF v_unit_valid_to IS NOT NULL
           AND (
               NEW.valid_to IS NULL
               OR NEW.valid_to > v_unit_valid_to
           ) THEN
            RAISE EXCEPTION
                'Spatial feature cannot continue beyond its administrative unit existence period';
        END IF;
    END IF;

    -- A feature's existence period cannot be changed in a way
    -- that invalidates any existing geometry-version period.
    IF TG_OP = 'UPDATE'
       AND (
           NEW.valid_from IS DISTINCT FROM OLD.valid_from
           OR NEW.valid_to IS DISTINCT FROM OLD.valid_to
       )
       AND EXISTS (
           SELECT 1
           FROM kg_spatial.feature_versions fv
           WHERE fv.feature_id = OLD.feature_id
             AND (
                 (
                     NEW.valid_from IS NOT NULL
                     AND (
                         fv.valid_from IS NULL
                         OR fv.valid_from < NEW.valid_from
                     )
                 )
                 OR
                 (
                     NEW.valid_to IS NOT NULL
                     AND (
                         fv.valid_to IS NULL
                         OR fv.valid_to > NEW.valid_to
                     )
                 )
             )
       ) THEN
        RAISE EXCEPTION
            'Feature validity change would invalidate an existing geometry version';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validate_feature_integrity
BEFORE INSERT OR UPDATE
ON kg_spatial.features
FOR EACH ROW
EXECUTE FUNCTION kg_spatial.validate_feature_integrity();


-- ============================================================
-- GROUP S2: SPATIAL GEOMETRY AND VERSION INTEGRITY
-- ============================================================

-- Keep declared feature geometry types consistent with all
-- stored geometry versions, including concurrent insertions.

CREATE OR REPLACE FUNCTION kg_spatial.validate_feature_type_geometry_type()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    IF NEW.feature_type_id IS DISTINCT FROM OLD.feature_type_id THEN
        RAISE EXCEPTION
            'Spatial feature type identity is immutable';
    END IF;

    IF NEW.expected_geometry_type IS DISTINCT FROM OLD.expected_geometry_type
       AND NEW.expected_geometry_type <> 'GEOMETRY'
       AND EXISTS (
           SELECT 1
           FROM kg_spatial.features f
           JOIN kg_spatial.feature_versions fv
             ON fv.feature_id = f.feature_id
           WHERE f.feature_type_id = OLD.feature_type_id
             AND GeometryType(fv.geom) <> NEW.expected_geometry_type
       ) THEN
        RAISE EXCEPTION
            'Expected geometry type change would invalidate existing spatial feature versions';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validate_feature_type_geometry_type
BEFORE UPDATE
ON kg_spatial.feature_types
FOR EACH ROW
EXECUTE FUNCTION kg_spatial.validate_feature_type_geometry_type();


-- Validate geometry versions against their permanent parent feature,
-- declared geometry type, and historical validity period.

CREATE OR REPLACE FUNCTION kg_spatial.validate_feature_version_integrity()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
DECLARE
    v_feature_valid_from DATE;
    v_feature_valid_to DATE;
    v_feature_type_id VARCHAR(50);
    v_expected_geometry_type VARCHAR(40);
BEGIN
    IF TG_OP = 'UPDATE' THEN

        -- Geometry-version identity and historical geometry are immutable.
        IF NEW.feature_version_id IS DISTINCT FROM OLD.feature_version_id
           OR NEW.feature_id IS DISTINCT FROM OLD.feature_id
           OR ST_AsEWKB(NEW.geom, 'NDR') IS DISTINCT FROM ST_AsEWKB(OLD.geom, 'NDR')
           OR NEW.source_id IS DISTINCT FROM OLD.source_id
           OR NEW.valid_from IS DISTINCT FROM OLD.valid_from
           OR NEW.recorded_at IS DISTINCT FROM OLD.recorded_at THEN
            RAISE EXCEPTION
                'Geometry-version identity, geometry, source, start date and recording time are immutable';
        END IF;

        -- An open period may be closed once. A closed period
        -- cannot subsequently be changed or reopened.
        IF OLD.valid_to IS NOT NULL
           AND NEW.valid_to IS DISTINCT FROM OLD.valid_to THEN
            RAISE EXCEPTION
                'A closed geometry-version period cannot be changed or reopened';
        END IF;
    END IF;

    -- Serialize version changes with parent feature changes.
    SELECT f.valid_from, f.valid_to, f.feature_type_id
    INTO
        v_feature_valid_from,
        v_feature_valid_to,
        v_feature_type_id
    FROM kg_spatial.features f
    WHERE f.feature_id = NEW.feature_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Parent spatial feature % does not exist',
            NEW.feature_id;
    END IF;

    PERFORM kg_audit.lock_resource(
        'spatial_feature',
        NEW.feature_id
    );

    -- Lock the controlled vocabulary row against concurrent
    -- changes to its declared geometry type.
    SELECT expected_geometry_type
    INTO v_expected_geometry_type
    FROM kg_spatial.feature_types
    WHERE feature_type_id = v_feature_type_id
    FOR SHARE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Feature type % does not exist',
            v_feature_type_id;
    END IF;

    -- A geometry version must remain within its parent's
    -- defined existence period.
    IF v_feature_valid_from IS NOT NULL
       AND (
           NEW.valid_from IS NULL
           OR NEW.valid_from < v_feature_valid_from
       ) THEN
        RAISE EXCEPTION
            'Geometry version cannot begin before its parent feature exists';
    END IF;

    IF v_feature_valid_to IS NOT NULL
       AND (
           NEW.valid_to IS NULL
           OR NEW.valid_to > v_feature_valid_to
       ) THEN
        RAISE EXCEPTION
            'Geometry version cannot continue beyond its parent feature existence period';
    END IF;

    -- Explicit spatial reference and geometry validation.
    IF ST_SRID(NEW.geom) <> 4326 THEN
        RAISE EXCEPTION
            'Spatial geometry must use SRID 4326';
    END IF;

    IF ST_IsEmpty(NEW.geom) THEN
        RAISE EXCEPTION
            'Spatial geometry cannot be empty';
    END IF;

    IF NOT ST_IsValid(NEW.geom) THEN
        RAISE EXCEPTION
            'Spatial geometry must be topologically valid';
    END IF;

    -- GEOMETRY accepts any supported geometry type.
    -- Other declarations require an exact geometry-type match.
    IF v_expected_geometry_type <> 'GEOMETRY'
       AND GeometryType(NEW.geom) <> v_expected_geometry_type THEN
        RAISE EXCEPTION
            'Geometry type % does not match declared feature type %',
            GeometryType(NEW.geom),
            v_expected_geometry_type;
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validate_feature_version_integrity
BEFORE INSERT OR UPDATE
ON kg_spatial.feature_versions
FOR EACH ROW
EXECUTE FUNCTION kg_spatial.validate_feature_version_integrity();

-- ============================================================
-- GROUP S3: SPATIAL PROVENANCE AND VERIFICATION CHAIN
-- ============================================================

-- Register spatial records as valid documentary-evidence targets.
INSERT INTO kg_provenance.record_types (
    record_type,
    description
)
VALUES
    (
        'spatial_feature',
        'Spatial feature identity and existence record'
    ),
    (
        'spatial_feature_version',
        'Versioned spatial geometry representation'
    )
ON CONFLICT (record_type) DO NOTHING;


-- Validate documentary evidence references to spatial records.
CREATE OR REPLACE FUNCTION kg_provenance.validate_spatial_evidence_target()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    IF NEW.record_type = 'spatial_feature' THEN

        IF NOT EXISTS (
            SELECT 1
            FROM kg_spatial.features f
            WHERE f.feature_id = NEW.record_id
        ) THEN
            RAISE EXCEPTION
                'Evidence references a nonexistent spatial feature';
        END IF;

    ELSIF NEW.record_type = 'spatial_feature_version' THEN

        IF NEW.record_id !~ '^[1-9][0-9]*$' THEN
            RAISE EXCEPTION
                'Spatial feature-version evidence requires a canonical positive numeric record_id';
        END IF;

        IF NOT EXISTS (
            SELECT 1
            FROM kg_spatial.feature_versions fv
            WHERE fv.feature_version_id::TEXT = NEW.record_id
        ) THEN
            RAISE EXCEPTION
                'Evidence references a nonexistent spatial feature version';
        END IF;

    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validate_spatial_evidence_target
BEFORE INSERT OR UPDATE
ON kg_provenance.record_evidence
FOR EACH ROW
EXECUTE FUNCTION kg_provenance.validate_spatial_evidence_target();


-- A spatial feature requires direct documentary evidence and
-- at least one independently verified geometry version.
CREATE OR REPLACE FUNCTION kg_spatial.validate_feature_verification()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    IF NEW.verification_status = 'verified' THEN

        IF NOT EXISTS (
            SELECT 1
            FROM kg_provenance.record_evidence e
            JOIN kg_provenance.sources s
                ON s.source_id = e.source_id
            WHERE e.record_type = 'spatial_feature'
              AND e.record_id = NEW.feature_id
              AND e.verification_status = 'verified'
              AND s.verification_status = 'verified'
        ) THEN
            RAISE EXCEPTION
                'A verified spatial feature requires verified documentary evidence backed by a verified source';
        END IF;

        IF NOT EXISTS (
            SELECT 1
            FROM kg_spatial.feature_versions fv
            WHERE fv.feature_id = NEW.feature_id
              AND fv.verification_status = 'verified'
        ) THEN
            RAISE EXCEPTION
                'A verified spatial feature requires at least one independently verified geometry version';
        END IF;

    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validate_feature_verification
BEFORE INSERT OR UPDATE
ON kg_spatial.features
FOR EACH ROW
EXECUTE FUNCTION kg_spatial.validate_feature_verification();


-- A verified geometry version requires its own verified
-- geometry source and independently verified documentary evidence.
CREATE OR REPLACE FUNCTION kg_spatial.validate_feature_version_verification()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
DECLARE
    v_source_status VARCHAR(20);
BEGIN
    IF NEW.verification_status = 'verified' THEN

        IF NEW.source_id IS NULL THEN
            RAISE EXCEPTION
                'A verified geometry version requires a documentary geometry source';
        END IF;

        SELECT s.verification_status
        INTO v_source_status
        FROM kg_provenance.sources s
        WHERE s.source_id = NEW.source_id;

        IF NOT FOUND OR v_source_status <> 'verified' THEN
            RAISE EXCEPTION
                'A verified geometry version requires a verified geometry source';
        END IF;

        IF NOT EXISTS (
            SELECT 1
            FROM kg_provenance.record_evidence e
            JOIN kg_provenance.sources s
                ON s.source_id = e.source_id
            WHERE e.record_type = 'spatial_feature_version'
              AND e.record_id = NEW.feature_version_id::TEXT
              AND e.verification_status = 'verified'
              AND s.verification_status = 'verified'
        ) THEN
            RAISE EXCEPTION
                'A verified geometry version requires verified documentary evidence backed by a verified source';
        END IF;

    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validate_feature_version_verification
BEFORE INSERT OR UPDATE
ON kg_spatial.feature_versions
FOR EACH ROW
EXECUTE FUNCTION kg_spatial.validate_feature_version_verification();


-- A verified geometry version cannot be downgraded while its
-- parent feature remains verified. Downgrade the feature first.
CREATE OR REPLACE FUNCTION kg_spatial.protect_verified_feature_version_dependency()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    IF OLD.verification_status = 'verified'
       AND NEW.verification_status <> 'verified'
       AND EXISTS (
            SELECT 1
            FROM kg_spatial.features f
            WHERE f.feature_id = OLD.feature_id
              AND f.verification_status = 'verified'
       ) THEN
        RAISE EXCEPTION
            'A geometry version supporting a verified spatial feature cannot be downgraded before its parent feature';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_protect_verified_feature_version_dependency
BEFORE UPDATE OF verification_status
ON kg_spatial.feature_versions
FOR EACH ROW
WHEN (OLD.verification_status IS DISTINCT FROM NEW.verification_status)
EXECUTE FUNCTION kg_spatial.protect_verified_feature_version_dependency();


-- Protect documentary sources directly assigned to verified
-- geometry versions and sources backing verified spatial evidence.
CREATE OR REPLACE FUNCTION kg_provenance.protect_verified_spatial_source_dependencies()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    IF NEW.verification_status <> 'verified' THEN

        IF EXISTS (
            SELECT 1
            FROM kg_spatial.feature_versions fv
            WHERE fv.source_id = OLD.source_id
              AND fv.verification_status = 'verified'
        ) THEN
            RAISE EXCEPTION
                'A source directly assigned to a verified geometry version cannot be downgraded';
        END IF;

        IF EXISTS (
            SELECT 1
            FROM kg_provenance.record_evidence e
            JOIN kg_spatial.features f
                ON e.record_type = 'spatial_feature'
               AND e.record_id = f.feature_id
            WHERE e.source_id = OLD.source_id
              AND e.verification_status = 'verified'
              AND f.verification_status = 'verified'
        ) THEN
            RAISE EXCEPTION
                'A source supporting verified spatial-feature evidence cannot be downgraded';
        END IF;

        IF EXISTS (
            SELECT 1
            FROM kg_provenance.record_evidence e
            JOIN kg_spatial.feature_versions fv
                ON e.record_type = 'spatial_feature_version'
               AND e.record_id = fv.feature_version_id::TEXT
            WHERE e.source_id = OLD.source_id
              AND e.verification_status = 'verified'
              AND fv.verification_status = 'verified'
        ) THEN
            RAISE EXCEPTION
                'A source supporting verified geometry-version evidence cannot be downgraded';
        END IF;

    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_protect_verified_spatial_source_dependencies
BEFORE UPDATE OF verification_status
ON kg_provenance.sources
FOR EACH ROW
WHEN (OLD.verification_status IS DISTINCT FROM NEW.verification_status)
EXECUTE FUNCTION kg_provenance.protect_verified_spatial_source_dependencies();


-- Verified spatial evidence cannot be downgraded while its
-- corresponding feature or geometry version remains verified.
CREATE OR REPLACE FUNCTION kg_provenance.protect_verified_spatial_evidence_downgrade()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    IF OLD.verification_status = 'verified'
       AND NEW.verification_status <> 'verified' THEN

        IF OLD.record_type = 'spatial_feature'
           AND EXISTS (
                SELECT 1
                FROM kg_spatial.features f
                WHERE f.feature_id = OLD.record_id
                  AND f.verification_status = 'verified'
           ) THEN
            RAISE EXCEPTION
                'Verified evidence supporting a verified spatial feature cannot be downgraded';
        END IF;

        IF OLD.record_type = 'spatial_feature_version'
           AND EXISTS (
                SELECT 1
                FROM kg_spatial.feature_versions fv
                WHERE fv.feature_version_id::TEXT = OLD.record_id
                  AND fv.verification_status = 'verified'
           ) THEN
            RAISE EXCEPTION
                'Verified evidence supporting a verified geometry version cannot be downgraded';
        END IF;

    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_protect_verified_spatial_evidence_downgrade
BEFORE UPDATE OF verification_status
ON kg_provenance.record_evidence
FOR EACH ROW
WHEN (OLD.verification_status IS DISTINCT FROM NEW.verification_status)
EXECUTE FUNCTION kg_provenance.protect_verified_spatial_evidence_downgrade();


-- Verified spatial evidence cannot be deleted while its
-- corresponding spatial record remains verified.
CREATE OR REPLACE FUNCTION kg_provenance.protect_verified_spatial_evidence_deletion()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    IF OLD.verification_status = 'verified' THEN

        IF OLD.record_type = 'spatial_feature'
           AND EXISTS (
                SELECT 1
                FROM kg_spatial.features f
                WHERE f.feature_id = OLD.record_id
                  AND f.verification_status = 'verified'
           ) THEN
            RAISE EXCEPTION
                'Verified evidence supporting a verified spatial feature cannot be deleted';
        END IF;

        IF OLD.record_type = 'spatial_feature_version'
           AND EXISTS (
                SELECT 1
                FROM kg_spatial.feature_versions fv
                WHERE fv.feature_version_id::TEXT = OLD.record_id
                  AND fv.verification_status = 'verified'
           ) THEN
            RAISE EXCEPTION
                'Verified evidence supporting a verified geometry version cannot be deleted';
        END IF;

    END IF;

    RETURN OLD;
END;
$function$;

CREATE TRIGGER trg_protect_verified_spatial_evidence_deletion
BEFORE DELETE
ON kg_provenance.record_evidence
FOR EACH ROW
EXECUTE FUNCTION kg_provenance.protect_verified_spatial_evidence_deletion();


-- Serialize spatial verification-chain changes with documentary
-- evidence, source and other existing verification dependencies.
CREATE TRIGGER trg_lock_spatial_feature_verification_chain
BEFORE INSERT OR UPDATE OR DELETE
ON kg_spatial.features
FOR EACH STATEMENT
EXECUTE FUNCTION kg_audit.acquire_verification_chain_lock();

CREATE TRIGGER trg_lock_spatial_feature_version_verification_chain
BEFORE INSERT OR UPDATE OR DELETE
ON kg_spatial.feature_versions
FOR EACH STATEMENT
EXECUTE FUNCTION kg_audit.acquire_verification_chain_lock();

-- ============================================================
-- GROUP S4A: PERMANENT SPATIAL RECORD DELETION PROTECTION
-- ============================================================

-- Spatial feature identities and historical geometry versions
-- are permanent records. Corrections must not erase their history.

CREATE TRIGGER trg_protect_spatial_feature_deletion
BEFORE DELETE
ON kg_spatial.features
FOR EACH ROW
EXECUTE FUNCTION kg_audit.reject_protected_record_deletion();

CREATE TRIGGER trg_protect_spatial_feature_truncate
BEFORE TRUNCATE
ON kg_spatial.features
FOR EACH STATEMENT
EXECUTE FUNCTION kg_audit.reject_protected_record_deletion();

CREATE TRIGGER trg_protect_spatial_feature_version_deletion
BEFORE DELETE
ON kg_spatial.feature_versions
FOR EACH ROW
EXECUTE FUNCTION kg_audit.reject_protected_record_deletion();

CREATE TRIGGER trg_protect_spatial_feature_version_truncate
BEFORE TRUNCATE
ON kg_spatial.feature_versions
FOR EACH STATEMENT
EXECUTE FUNCTION kg_audit.reject_protected_record_deletion();

