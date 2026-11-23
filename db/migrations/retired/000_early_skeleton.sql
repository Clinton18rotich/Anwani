
-- KenyaGeo initial database schema
-- Migration: 001
-- Purpose: Establish logical database boundaries.

CREATE SCHEMA kg_ref;
CREATE SCHEMA kg_spatial;
CREATE SCHEMA kg_provenance;
CREATE SCHEMA kg_registry;
CREATE SCHEMA kg_audit;


-- Migration execution tracking
CREATE TABLE kg_audit.schema_migrations (
    migration_id VARCHAR(100) PRIMARY KEY,
    description TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- Independent geographical classification systems
CREATE TABLE kg_ref.classification_systems (
    system_id VARCHAR(40) PRIMARY KEY,
    system_name VARCHAR(150) NOT NULL UNIQUE,
    responsible_authority VARCHAR(200),
    legal_basis TEXT,
    description TEXT,
    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (verification_status IN ('verified','provisional','disputed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- Administrative geographical unit types
CREATE TABLE kg_ref.unit_types (
    unit_type_id VARCHAR(50) PRIMARY KEY,
    unit_type_name VARCHAR(120) NOT NULL,
    description TEXT
);


-- Unit types permitted within each classification system
CREATE TABLE kg_ref.system_unit_types (
    system_id VARCHAR(40) NOT NULL
        REFERENCES kg_ref.classification_systems(system_id),
    unit_type_id VARCHAR(50) NOT NULL
        REFERENCES kg_ref.unit_types(unit_type_id),
    hierarchy_level SMALLINT NOT NULL CHECK (hierarchy_level > 0),
    PRIMARY KEY (system_id, unit_type_id),
    UNIQUE (system_id, hierarchy_level)
);


-- Master administrative geographical entities
CREATE TABLE kg_ref.administrative_units (
    unit_id VARCHAR(60) PRIMARY KEY,
    unit_type_id VARCHAR(50) NOT NULL
        REFERENCES kg_ref.unit_types(unit_type_id),
    official_name VARCHAR(200) NOT NULL,
    normalized_name VARCHAR(200),
    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (verification_status IN ('verified','provisional','disputed')),
    valid_from DATE,
    valid_to DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from)
);


-- Versioned administrative hierarchy relationships
CREATE TABLE kg_ref.unit_relationships (
    relationship_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    system_id VARCHAR(40) NOT NULL
        REFERENCES kg_ref.classification_systems(system_id),
    parent_unit_id VARCHAR(60) NOT NULL
        REFERENCES kg_ref.administrative_units(unit_id),
    child_unit_id VARCHAR(60) NOT NULL
        REFERENCES kg_ref.administrative_units(unit_id),
    relationship_type VARCHAR(50) NOT NULL DEFAULT 'contains',
    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (verification_status IN ('verified','provisional','disputed')),
    valid_from DATE,
    valid_to DATE,
    CHECK (parent_unit_id <> child_unit_id),
    CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from)
);


-- Explicit relationships between independent classification systems
CREATE TABLE kg_ref.cross_system_relationships (
    relationship_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_system_id VARCHAR(40) NOT NULL
        REFERENCES kg_ref.classification_systems(system_id),
    source_unit_id VARCHAR(60) NOT NULL
        REFERENCES kg_ref.administrative_units(unit_id),
    target_system_id VARCHAR(40) NOT NULL
        REFERENCES kg_ref.classification_systems(system_id),
    target_unit_id VARCHAR(60) NOT NULL
        REFERENCES kg_ref.administrative_units(unit_id),
    relationship_type VARCHAR(50) NOT NULL
        CHECK (relationship_type IN (
            'equivalent_to',
            'corresponds_to',
            'overlaps',
            'related_to'
        )),
    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (verification_status IN ('verified','provisional','disputed')),
    valid_from DATE,
    valid_to DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (source_system_id <> target_system_id),
    CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from)
);

-- Authoritative geographical source register
CREATE TABLE kg_provenance.sources (
    source_id VARCHAR(50) PRIMARY KEY,
    title TEXT NOT NULL,
    issuing_authority VARCHAR(200),
    document_type VARCHAR(100),
    publication_date DATE,
    source_url TEXT,
    licence TEXT,
    commercial_use_status VARCHAR(40) NOT NULL DEFAULT 'unassessed',
    verification_status VARCHAR(40) NOT NULL DEFAULT 'pending',
    notes TEXT,
    last_reviewed DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- Documentary evidence supporting geographical records
CREATE TABLE kg_provenance.record_evidence (
    evidence_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_id VARCHAR(50) NOT NULL
        REFERENCES kg_provenance.sources(source_id),
    record_type VARCHAR(50) NOT NULL,
    record_id VARCHAR(100) NOT NULL,
    page_reference TEXT,
    section_reference TEXT,
    evidence_description TEXT,
    verification_status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (verification_status IN ('verified','provisional','disputed','pending')),
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- Geographical code systems and issuing authorities
CREATE TABLE kg_registry.code_systems (
    code_system_id VARCHAR(60) PRIMARY KEY,
    system_name VARCHAR(150) NOT NULL UNIQUE,
    issuing_authority VARCHAR(200),
    description TEXT,
    source_id VARCHAR(50)
        REFERENCES kg_provenance.sources(source_id),
    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (verification_status IN ('verified','provisional','disputed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- Official geographical identifiers
CREATE TABLE kg_registry.unit_codes (
    code_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    unit_id VARCHAR(60) NOT NULL
        REFERENCES kg_ref.administrative_units(unit_id),
    code_system_id VARCHAR(60) NOT NULL
        REFERENCES kg_registry.code_systems(code_system_id),
    code_value VARCHAR(100) NOT NULL,
    valid_from DATE,
    valid_to DATE,
    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (verification_status IN ('verified','provisional','disputed')),
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from)
);


-- Types of geographical spatial features
CREATE TABLE kg_spatial.feature_types (
    feature_type_id VARCHAR(60) PRIMARY KEY,
    feature_type_name VARCHAR(150) NOT NULL UNIQUE,
    description TEXT,
    expected_geometry_type VARCHAR(30) NOT NULL
        CHECK (expected_geometry_type IN (
            'POINT','MULTIPOINT','LINESTRING',
            'MULTILINESTRING','POLYGON','MULTIPOLYGON','GEOMETRY'
        ))
);


-- Geographical spatial features
CREATE TABLE kg_spatial.features (
    feature_id VARCHAR(60) PRIMARY KEY,
    feature_type_id VARCHAR(60) NOT NULL
        REFERENCES kg_spatial.feature_types(feature_type_id),
    unit_id VARCHAR(60)
        REFERENCES kg_ref.administrative_units(unit_id),
    feature_name VARCHAR(200),
    geom geometry(Geometry, 4326) NOT NULL,
    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (verification_status IN ('verified','provisional','disputed')),
    valid_from DATE,
    valid_to DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (ST_IsValid(geom)),
    CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from)
);


-- Spatial index for geographical queries
CREATE INDEX idx_features_geom
ON kg_spatial.features
USING GIST (geom);

-- Administrative unit lookup index
CREATE INDEX idx_features_unit
ON kg_spatial.features (unit_id);


-- Historical versions of spatial geometries
CREATE TABLE kg_spatial.feature_versions (
    version_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    feature_id VARCHAR(60) NOT NULL
        REFERENCES kg_spatial.features(feature_id),
    geom geometry(Geometry, 4326) NOT NULL,
    source_id VARCHAR(50)
        REFERENCES kg_provenance.sources(source_id),
    verification_status VARCHAR(20) NOT NULL DEFAULT 'provisional'
        CHECK (verification_status IN ('verified','provisional','disputed')),
    valid_from DATE,
    valid_to DATE,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (ST_IsValid(geom)),
    CHECK (valid_to IS NOT NULL),
    CHECK (valid_from IS NULL OR valid_to >= valid_from)
);

CREATE INDEX idx_feature_versions_geom
ON kg_spatial.feature_versions
USING GIST (geom);


-- Administrative hierarchy lookup indexes
CREATE INDEX idx_relationships_parent
ON kg_ref.unit_relationships (parent_unit_id);

CREATE INDEX idx_relationships_child
ON kg_ref.unit_relationships (child_unit_id);

CREATE INDEX idx_relationships_system
ON kg_ref.unit_relationships (system_id);


-- Geographical code lookup indexes
CREATE INDEX idx_unit_codes_unit
ON kg_registry.unit_codes (unit_id);

CREATE INDEX idx_unit_codes_system_value
ON kg_registry.unit_codes (code_system_id, code_value);

-- Documentary evidence lookup indexes
CREATE INDEX idx_evidence_source
ON kg_provenance.record_evidence (source_id);

CREATE INDEX idx_evidence_record
ON kg_provenance.record_evidence (record_type, record_id);


-- Prevent duplicate active official geographical codes
CREATE UNIQUE INDEX uq_active_unit_codes
ON kg_registry.unit_codes (code_system_id, code_value)
WHERE valid_to IS NULL;


-- Prevent duplicate active administrative relationships
CREATE UNIQUE INDEX uq_active_unit_relationships
ON kg_ref.unit_relationships (
    system_id,
    parent_unit_id,
    child_unit_id,
    relationship_type
)
WHERE valid_to IS NULL;



-- Validate geometry against registered feature type
CREATE FUNCTION kg_spatial.validate_feature_geometry()
RETURNS TRIGGER AS $$
DECLARE
    expected_type VARCHAR(30);
    actual_type VARCHAR(30);
BEGIN
    IF TG_TABLE_NAME = 'features' THEN
        SELECT expected_geometry_type
        INTO expected_type
        FROM kg_spatial.feature_types
        WHERE feature_type_id = NEW.feature_type_id;
    ELSE
        SELECT ft.expected_geometry_type
        INTO expected_type
        FROM kg_spatial.features f
        JOIN kg_spatial.feature_types ft
          ON ft.feature_type_id = f.feature_type_id
        WHERE f.feature_id = NEW.feature_id;
    END IF;

    actual_type := UPPER(REPLACE(ST_GeometryType(NEW.geom), 'ST_', ''));

    IF expected_type IS NULL THEN
        RAISE EXCEPTION 'Feature type is not registered';
    END IF;

    IF expected_type <> 'GEOMETRY'
       AND actual_type <> expected_type THEN
        RAISE EXCEPTION 'Expected geometry %, received %',
            expected_type, actual_type;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


-- Enforce geometry validation on current features
CREATE TRIGGER trg_validate_feature_geometry
BEFORE INSERT OR UPDATE OF feature_type_id, geom
ON kg_spatial.features
FOR EACH ROW
EXECUTE FUNCTION kg_spatial.validate_feature_geometry();

-- Enforce geometry validation on historical versions
CREATE TRIGGER trg_validate_feature_version_geometry
BEFORE INSERT OR UPDATE OF feature_id, geom
ON kg_spatial.feature_versions
FOR EACH ROW
EXECUTE FUNCTION kg_spatial.validate_feature_geometry();


-- Validate administrative hierarchy relationships
CREATE FUNCTION kg_ref.validate_unit_relationship()
RETURNS TRIGGER AS $$
DECLARE
    parent_level SMALLINT;
    child_level SMALLINT;
BEGIN
    PERFORM kg_ref.lock_classification_systems(NEW.system_id);

    SELECT sut.hierarchy_level
    INTO parent_level
    FROM kg_ref.administrative_units au
    JOIN kg_ref.system_unit_types sut
      ON sut.unit_type_id = au.unit_type_id
    WHERE au.unit_id = NEW.parent_unit_id
      AND sut.system_id = NEW.system_id;

    SELECT sut.hierarchy_level
    INTO child_level
    FROM kg_ref.administrative_units au
    JOIN kg_ref.system_unit_types sut
      ON sut.unit_type_id = au.unit_type_id
    WHERE au.unit_id = NEW.child_unit_id
      AND sut.system_id = NEW.system_id;

    IF parent_level IS NULL OR child_level IS NULL THEN
        RAISE EXCEPTION
            'Parent and child types must belong to the selected classification system';
    END IF;

    IF NEW.relationship_type = 'contains'
       AND parent_level >= child_level THEN
        RAISE EXCEPTION
            'A containing parent must have a lower hierarchy level than its child';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


-- Automatically validate administrative relationships
CREATE TRIGGER trg_validate_unit_relationship
BEFORE INSERT OR UPDATE OF
    system_id, parent_unit_id, child_unit_id, relationship_type
ON kg_ref.unit_relationships
FOR EACH ROW
EXECUTE FUNCTION kg_ref.validate_unit_relationship();


-- Validate units against their declared classification systems
CREATE FUNCTION kg_ref.validate_cross_system_relationship()
RETURNS TRIGGER AS $$
DECLARE
    source_valid BOOLEAN;
    target_valid BOOLEAN;
BEGIN
    PERFORM kg_ref.lock_classification_systems(
        NEW.source_system_id,
        NEW.target_system_id
    );

    SELECT EXISTS (
        SELECT 1
        FROM kg_ref.administrative_units au
        JOIN kg_ref.system_unit_types sut
          ON sut.unit_type_id = au.unit_type_id
        WHERE au.unit_id = NEW.source_unit_id
          AND sut.system_id = NEW.source_system_id
    )
    INTO source_valid;

    SELECT EXISTS (
        SELECT 1
        FROM kg_ref.administrative_units au
        JOIN kg_ref.system_unit_types sut
          ON sut.unit_type_id = au.unit_type_id
        WHERE au.unit_id = NEW.target_unit_id
          AND sut.system_id = NEW.target_system_id
    )
    INTO target_valid;

    IF NOT source_valid OR NOT target_valid THEN
        RAISE EXCEPTION
            'Each cross-system unit must belong to its declared classification system';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


-- Automatically validate cross-system relationships
CREATE TRIGGER trg_validate_cross_system_relationship
BEFORE INSERT OR UPDATE OF
    source_system_id, source_unit_id,
    target_system_id, target_unit_id
ON kg_ref.cross_system_relationships
FOR EACH ROW
EXECUTE FUNCTION kg_ref.validate_cross_system_relationship();


-- Cross-system relationship lookup indexes
CREATE INDEX idx_cross_relationships_source
ON kg_ref.cross_system_relationships
(source_system_id, source_unit_id);

CREATE INDEX idx_cross_relationships_target
ON kg_ref.cross_system_relationships
(target_system_id, target_unit_id);

CREATE INDEX idx_cross_relationships_type
ON kg_ref.cross_system_relationships (relationship_type);


-- Prevent overlapping validity periods for official geographical codes
CREATE FUNCTION kg_registry.validate_unit_code_period()
RETURNS TRIGGER AS $$
BEGIN
    PERFORM 1
    FROM kg_registry.code_systems
    WHERE code_system_id = NEW.code_system_id
    FOR UPDATE;

    IF EXISTS (
        SELECT 1
        FROM kg_registry.unit_codes existing
        WHERE existing.code_system_id = NEW.code_system_id
          AND existing.code_value = NEW.code_value
          AND existing.code_id <> NEW.code_id
          AND daterange(
              COALESCE(existing.valid_from, '-infinity'::date),
              COALESCE(existing.valid_to, 'infinity'::date),
              '[]'
          ) && daterange(
              COALESCE(NEW.valid_from, '-infinity'::date),
              COALESCE(NEW.valid_to, 'infinity'::date),
              '[]'
          )
    ) THEN
        RAISE EXCEPTION
            'Geographical code % has an overlapping validity period',
            NEW.code_value;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Automatically validate geographical code assignments
CREATE TRIGGER trg_validate_unit_code_period
BEFORE INSERT OR UPDATE OF
    code_system_id, code_value, valid_from, valid_to
ON kg_registry.unit_codes
FOR EACH ROW
EXECUTE FUNCTION kg_registry.validate_unit_code_period();


-- Prevent overlapping administrative hierarchy relationships
CREATE FUNCTION kg_ref.validate_unit_relationship_period()
RETURNS TRIGGER AS $$
BEGIN
    PERFORM kg_ref.lock_classification_systems(NEW.system_id);

    IF EXISTS (
        SELECT 1
        FROM kg_ref.unit_relationships existing
        WHERE existing.system_id = NEW.system_id
          AND existing.child_unit_id = NEW.child_unit_id
          AND existing.relationship_type = NEW.relationship_type
          AND existing.relationship_id <> NEW.relationship_id
          AND daterange(
              COALESCE(existing.valid_from, '-infinity'::date),
              COALESCE(existing.valid_to, 'infinity'::date),
              '[]'
          ) && daterange(
              COALESCE(NEW.valid_from, '-infinity'::date),
              COALESCE(NEW.valid_to, 'infinity'::date),
              '[]'
          )
          AND (
              existing.parent_unit_id = NEW.parent_unit_id
              OR NEW.relationship_type = 'contains'
          )
    ) THEN
        RAISE EXCEPTION
            'Conflicting administrative relationship with an overlapping validity period';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Automatically validate hierarchy relationship periods
CREATE TRIGGER trg_validate_unit_relationship_period
BEFORE INSERT OR UPDATE OF
    system_id, parent_unit_id, child_unit_id,
    relationship_type, valid_from, valid_to
ON kg_ref.unit_relationships
FOR EACH ROW
EXECUTE FUNCTION kg_ref.validate_unit_relationship_period();


-- Protect classification membership used by administrative relationships
CREATE FUNCTION kg_ref.protect_system_unit_type_changes()
RETURNS TRIGGER AS $$
BEGIN
    -- INSERT: serialize against administrative-unit type changes
    IF TG_OP = 'INSERT' THEN
        PERFORM kg_ref.lock_unit_types(NEW.unit_type_id);
        PERFORM kg_ref.lock_classification_systems(NEW.system_id);
        RETURN NEW;
    END IF;

    -- UPDATE: acquire unit-type locks before classification locks
    IF TG_OP = 'UPDATE' THEN
        PERFORM kg_ref.lock_unit_types(
            OLD.unit_type_id,
            NEW.unit_type_id
        );

        PERFORM kg_ref.lock_classification_systems(
            OLD.system_id,
            NEW.system_id
        );
    ELSE
        -- DELETE
        PERFORM kg_ref.lock_unit_types(OLD.unit_type_id);
        PERFORM kg_ref.lock_classification_systems(OLD.system_id);
    END IF;

    -- Protect memberships already used by geographical relationships
    IF TG_OP = 'DELETE'
       OR (
           TG_OP = 'UPDATE'
           AND (
               NEW.system_id IS DISTINCT FROM OLD.system_id
               OR NEW.unit_type_id IS DISTINCT FROM OLD.unit_type_id
           )
       )
    THEN
        IF EXISTS (
            SELECT 1
            FROM kg_ref.unit_relationships r
            JOIN kg_ref.administrative_units p
              ON p.unit_id = r.parent_unit_id
            JOIN kg_ref.administrative_units c
              ON c.unit_id = r.child_unit_id
            WHERE r.system_id = OLD.system_id
              AND (
                  p.unit_type_id = OLD.unit_type_id
                  OR c.unit_type_id = OLD.unit_type_id
              )
        ) OR EXISTS (
            SELECT 1
            FROM kg_ref.cross_system_relationships r
            JOIN kg_ref.administrative_units s
              ON s.unit_id = r.source_unit_id
            JOIN kg_ref.administrative_units t
              ON t.unit_id = r.target_unit_id
            WHERE (
                r.source_system_id = OLD.system_id
                AND s.unit_type_id = OLD.unit_type_id
            ) OR (
                r.target_system_id = OLD.system_id
                AND t.unit_type_id = OLD.unit_type_id
            )
        ) THEN
            RAISE EXCEPTION
                'Cannot remove or change a classification membership used by geographical relationships';
        END IF;
    END IF;

    -- Protect containment hierarchy when its level changes
    IF TG_OP = 'UPDATE'
       AND NEW.hierarchy_level IS DISTINCT FROM OLD.hierarchy_level
    THEN
        IF EXISTS (
            SELECT 1
            FROM kg_ref.unit_relationships r
            JOIN kg_ref.administrative_units p
              ON p.unit_id = r.parent_unit_id
            JOIN kg_ref.administrative_units c
              ON c.unit_id = r.child_unit_id
            JOIN kg_ref.system_unit_types ps
              ON ps.system_id = r.system_id
             AND ps.unit_type_id = p.unit_type_id
            JOIN kg_ref.system_unit_types cs
              ON cs.system_id = r.system_id
             AND cs.unit_type_id = c.unit_type_id
            WHERE r.system_id = OLD.system_id
              AND r.relationship_type = 'contains'
              AND (
                  (
                      p.unit_type_id = OLD.unit_type_id
                      AND NEW.hierarchy_level >= cs.hierarchy_level
                  )
                  OR
                  (
                      c.unit_type_id = OLD.unit_type_id
                      AND ps.hierarchy_level >= NEW.hierarchy_level
                  )
              )
        ) THEN
            RAISE EXCEPTION
                'Hierarchy level change would invalidate existing containment relationships';
        END IF;
    END IF;

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Automatically protect classification membership changes
CREATE TRIGGER trg_protect_system_unit_type_changes
BEFORE INSERT OR UPDATE OR DELETE
ON kg_ref.system_unit_types
FOR EACH ROW
EXECUTE FUNCTION kg_ref.protect_system_unit_type_changes();


-- Shared transaction-level locking for unit types
CREATE FUNCTION kg_ref.lock_unit_types(
    first_unit_type_id VARCHAR,
    second_unit_type_id VARCHAR DEFAULT NULL
)
RETURNS VOID AS $$
DECLARE
    locked_unit_type_id VARCHAR;
BEGIN
    FOR locked_unit_type_id IN
        SELECT DISTINCT unit_type_id
        FROM unnest(ARRAY[first_unit_type_id, second_unit_type_id]) AS ids(unit_type_id)
        WHERE unit_type_id IS NOT NULL
        ORDER BY unit_type_id
    LOOP
        PERFORM pg_advisory_xact_lock(
            hashtextextended(
                'kg_ref.unit_type:' || locked_unit_type_id,
                0
            )
        );
    END LOOP;
END;
$$ LANGUAGE plpgsql;

-- Shared transaction-level locking for classification systems
CREATE FUNCTION kg_ref.lock_classification_systems(
    first_system_id VARCHAR,
    second_system_id VARCHAR DEFAULT NULL
)
RETURNS VOID AS $$
DECLARE
    locked_system_id VARCHAR;
BEGIN
    FOR locked_system_id IN
        SELECT DISTINCT system_id
        FROM unnest(ARRAY[first_system_id, second_system_id]) AS ids(system_id)
        WHERE system_id IS NOT NULL
        ORDER BY system_id
    LOOP
        PERFORM pg_advisory_xact_lock(
            hashtextextended(
                'kg_ref.classification:' || locked_system_id,
                0
            )
        );
    END LOOP;
END;
$$ LANGUAGE plpgsql;


-- Protect geographical relationships when an administrative unit changes type
CREATE FUNCTION kg_ref.protect_administrative_unit_type_changes()
RETURNS TRIGGER AS $$
DECLARE
    affected_system_id VARCHAR(40);
BEGIN
    IF NEW.unit_type_id IS NOT DISTINCT FROM OLD.unit_type_id THEN
        RETURN NEW;
    END IF;

    -- Lock old and new unit types before classification systems
    PERFORM kg_ref.lock_unit_types(
        OLD.unit_type_id,
        NEW.unit_type_id
    );

    -- Lock all affected classification systems in sorted order
    FOR affected_system_id IN
        SELECT DISTINCT system_id
        FROM kg_ref.system_unit_types
        WHERE unit_type_id IN (OLD.unit_type_id, NEW.unit_type_id)
        ORDER BY system_id
    LOOP
        PERFORM kg_ref.lock_classification_systems(affected_system_id);
    END LOOP;

    -- Check same-system membership and hierarchy validity
    IF EXISTS (
        SELECT 1
        FROM kg_ref.unit_relationships r
        JOIN kg_ref.administrative_units p
          ON p.unit_id = r.parent_unit_id
        JOIN kg_ref.administrative_units c
          ON c.unit_id = r.child_unit_id
        LEFT JOIN kg_ref.system_unit_types ps
          ON ps.system_id = r.system_id
         AND ps.unit_type_id =
             CASE WHEN p.unit_id = NEW.unit_id
                  THEN NEW.unit_type_id ELSE p.unit_type_id END
        LEFT JOIN kg_ref.system_unit_types cs
          ON cs.system_id = r.system_id
         AND cs.unit_type_id =
             CASE WHEN c.unit_id = NEW.unit_id
                  THEN NEW.unit_type_id ELSE c.unit_type_id END
        WHERE (r.parent_unit_id = NEW.unit_id
               OR r.child_unit_id = NEW.unit_id)
          AND (
              ps.hierarchy_level IS NULL
              OR cs.hierarchy_level IS NULL
              OR (
                  r.relationship_type = 'contains'
                  AND ps.hierarchy_level >= cs.hierarchy_level
              )
          )
    ) THEN
        RAISE EXCEPTION
            'Administrative unit type change would invalidate same-system relationships';
    END IF;

    -- Check cross-system membership validity
    IF EXISTS (
        SELECT 1
        FROM kg_ref.cross_system_relationships r
        WHERE (
            r.source_unit_id = NEW.unit_id
            AND NOT EXISTS (
                SELECT 1
                FROM kg_ref.system_unit_types sut
                WHERE sut.system_id = r.source_system_id
                  AND sut.unit_type_id = NEW.unit_type_id
            )
        ) OR (
            r.target_unit_id = NEW.unit_id
            AND NOT EXISTS (
                SELECT 1
                FROM kg_ref.system_unit_types sut
                WHERE sut.system_id = r.target_system_id
                  AND sut.unit_type_id = NEW.unit_type_id
            )
        )
    ) THEN
        RAISE EXCEPTION
            'Administrative unit type change would invalidate cross-system relationships';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Automatically protect administrative unit type changes
CREATE TRIGGER trg_protect_administrative_unit_type_changes
BEFORE UPDATE OF unit_type_id
ON kg_ref.administrative_units
FOR EACH ROW
EXECUTE FUNCTION kg_ref.protect_administrative_unit_type_changes();

