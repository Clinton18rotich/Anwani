# Geographic Dataset Release Registry

**Status:** Implemented validation foundation; registry empty; no dataset package received or published.

## Purpose

Anwani needs a controlled path from a custodian's source material to a reusable, versioned geographic dataset. A dataset package must never become an authoritative place identity merely because it was downloaded or received.

The release registry records immutable package-level provenance and review decisions. It complements, rather than replaces:

- the source registry, which identifies custodians and source families;
- the acquisition ledger, which records requests and permissions;
- GeoJSON intake, which performs structural quarantine checks;
- GEOS topology assessment and spatial comparison, which assess geometry quality;
- the gazetteer and place registry, which hold source observations and reviewed place identities.

## Release lifecycle

`received package → quarantined → technical review → source review → approved for internal use / approved for publication`

Any stage may be rejected. Revisions are new release manifests with new IDs and digests; existing manifests are not silently overwritten.

## Required provenance

Each manifest records:

- immutable release ID, dataset name/version and source release;
- registered source and its original namespace/classification;
- source release date and effective validity interval;
- SHA-256, byte size, media type and private storage reference;
- licence evidence and privacy assessment;
- feature count and release state;
- explicit reviewer evidence for approved releases.

A package's checksum proves byte identity, not authenticity, completeness, accuracy, legal authority or permission to redistribute.

## Publication gate

Publication requires both an explicit redistribution-permitted/public-domain assessment and a public privacy review. A reference-only or permission-required source can be retained in private staging for permitted internal review, but cannot be published through this gate.

The validator rejects prohibited household-level personal-data classes, including identifiable household coordinates. This is a defensive class check, not a substitute for inspecting the actual package.

## Coverage and identity

A release cannot claim national coverage while quarantined or under review. Even an approved release's coverage claim must be evidence-backed and reviewed. This initial implementation does not calculate spatial coverage, verify feature completeness, assign permanent Anwani IDs, or create crosswalk relationships.

Census enumeration areas, census village references, national administrative villages, county village units, local settlements and operational staffing areas remain separate classifications. Similar names or overlapping geometries do not make them equivalent.

## Current implementation boundary

Implemented:
- `scripts/validate_geographic_dataset_releases.py`;
- an intentionally empty registry at `data/staging/geographic-dataset-releases.json`;
- automated contract tests.

Not implemented:
- binary object storage or checksum computation at upload time;
- custodian signature verification;
- real GIS package parsing or topology validation in this registry;
- durable append-only database storage;
- public download/API endpoints;
- national datasets or coverage.

The validator checks a manifest's recorded checksum format; the secure intake worker must later recompute the digest from the received bytes and compare it before release registration.
