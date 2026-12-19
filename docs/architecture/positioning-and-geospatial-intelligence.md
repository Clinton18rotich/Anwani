# Anwani Positioning and Geospatial Intelligence Architecture

**Status:** Foundational architecture specification  
**Scope:** Kenya-first, designed for Africa and global interoperability  
**Principle:** Anwani complements GNSS/GPS with trusted place identity, address resolution, geographic context and navigation intelligence. It does not operate or replace satellite positioning infrastructure.

## 1. Product ambition

Anwani should become a location platform people can rely on as naturally as they rely on GPS: a person or application can establish where something is, understand what that location represents, find a named destination, determine how places relate, and eventually navigate to the correct entrance or service point.

GPS/GNSS answers primarily: **Where does this receiver estimate that it is?** Anwani must additionally answer:

- What place is here?
- What is this place called, including local names and languages?
- Which administrative, community and service areas contain or relate to it?
- Is this a building, entrance, farm, road, market, facility or collection point?
- Which entrance or access point should a visitor use?
- How can a person or vehicle reach the agreed destination?
- How reliable, current, licensed and verified is each answer?

Anwani does not need its own satellite constellation to deliver this value. It should accept observations from compatible GNSS receivers and devices, preserve their provenance and turn coordinates into useful, trustworthy geographic information.

## 2. Positioning, place identity and navigation are separate layers

### Layer A — Position observation

A device or receiver reports a coordinate and its observation metadata. Sources may include GPS, Galileo, GLONASS, BeiDou, other GNSS combinations, network-assisted positioning, Wi-Fi/cellular positioning or a manually placed pin. Anwani records the source as reported; it does not claim that a client-provided coordinate is independently authenticated.

### Layer B — Geographic reference

Resolve a coordinate against available, versioned geographic data: country, county, administrative units, villages, settlements, roads, water features, facilities and other places. Every result carries dataset release, source, validity and confidence/limitations. Point-in-polygon is a spatial relationship, not proof of legal jurisdiction or address ownership.

### Layer C — Place and address identity

Match or create a durable place/address identity. Keep the coordinate, name, administrative classification, physical feature, entrance and postal designation distinct. A coordinate may fall inside a farm or building polygon without identifying the correct gate or unit.

### Layer D — Access and destination

Identify the actual access point, entrance, road connection, footpath, gate, loading point or recipient-agreed handover location. Preserve access restrictions and private instructions separately. Chukua owns operational delivery reachability and shipment execution.

### Layer E — Routing and navigation

Compute route alternatives, travel distance, estimated time, mode suitability and turn-by-turn guidance only when suitable road/path network data, restrictions, routing engine, licensing and validation are available. A straight-line distance is not a route or an ETA.

## 3. GNSS and position-observation contract

Every position observation should preserve, where available:

- WGS 84 latitude and longitude, with explicit coordinate order;
- observation time and server receipt time;
- reported horizontal accuracy and its unit;
- altitude with explicit reference (ellipsoidal or orthometric) and vertical accuracy;
- reported speed and bearing, with units;
- reported positioning source/provider and fix type;
- satellite/constellation metadata where the receiver supplies it;
- device/app source reference and consent/purpose reference;
- provenance, validation result and any integrity flags.

Missing metadata remains unknown; never replace it with zero or invented precision. Preserve original device-reported accuracy. Do not treat the accuracy radius as a guaranteed bound or statistical confidence unless the receiver's semantics are known. Do not average observations from incompatible datums or methods without an explicit transformation and provenance record.

A position observation is not a place identity, address, ownership claim, entrance confirmation or proof that a route is passable.

## 4. Coordinate reference and measurement rules

- Public exchange defaults to WGS 84 / EPSG:4326 in RFC 7946 longitude-latitude order for GeoJSON.
- Internal measurement must use a suitable geodesic method or an explicitly selected projected CRS appropriate to the area and operation.
- Never calculate metre distances by subtracting latitude/longitude degrees.
- Preserve source CRS, transformation pipeline, software versions and transformation accuracy when data is transformed.
- Keep vertical datum and units explicit; do not mix height above ellipsoid with height above mean sea level.
- Validate finite values and legal coordinate ranges, but recognise that valid ranges do not prove the point is in Kenya or physically plausible.
- For Kenya-wide measurements, use geodesic calculations or select the correct local projection per operation; do not apply one UTM zone blindly across the country.

## 5. Accuracy-aware location resolution

Location resolution should consider:

- reported horizontal accuracy and capture age;
- source method and known limitations;
- candidate feature type and geometry quality;
- distance to candidate entrances/access points, not only building centroids;
- administrative boundary and source version;
- independent evidence and prior user confirmation.

Return ranked candidates with transparent reasons and uncertainty, not a fabricated certainty percentage. When the uncertainty area overlaps multiple villages, roads, buildings or entrances, return ambiguity and ask for a pin adjustment or confirmation. A stale or low-accuracy observation may still create a provisional address, but it must not be labelled precise or verified.

## 6. Geographic data layers Anwani must progressively acquire

1. National and county administrative geography with source-backed versions.
2. Village, settlement, neighbourhood and locality references, preserving distinct legal and community classifications.
3. Roads, streets, tracks, paths, bridges and crossings, with surface/access attributes where licensed and evidenced.
4. Buildings, premises, compounds and building footprints, with privacy safeguards.
5. Entrances, gates, driveways, pedestrian access and service entrances.
6. Facilities and points of interest: health, education, markets, public services, utilities and transport facilities.
7. Terrain/elevation and hydrography where authoritative/licensed sources are available.
8. Address points and customer-confirmed destination/access points.
9. Indoor and vertical addressing for campuses, malls, hospitals, markets and multi-storey buildings.

Each dataset requires source, licence, capture date, geographic coverage, scale/resolution, accuracy statement, update frequency and redistribution rights. No layer is nationally complete merely because a provider supplies some records.

## 7. Core services roadmap

### Foundation
- Position observation validation and provenance.
- Geodesic distance and accuracy-aware proximity.
- Place identity and versioned geometry.
- Administrative point-in-area with source/version disclosure.
- Private address capture, discovery and entrance confirmation.

### Next capabilities
- Forward geocoding: descriptive address/name to candidate coordinates and place IDs.
- Reverse geocoding: coordinate to administrative context and nearby named places.
- Place search and autocomplete across aliases, languages and source namespaces.
- Nearby search with privacy filters and uncertainty-aware results.
- Address validation and entrance/access-point resolution.
- Offline-capable map and gazetteer packages for low-connectivity environments.

### Advanced capabilities
- Road/path graph construction and quality assessment.
- Route alternatives by walking, motorcycle, car, bicycle and other validated modes.
- Turn restrictions, bridges, seasonal barriers, private roads and access constraints.
- Travel-time estimation calibrated with observed journeys, not arbitrary speed constants.
- Live traffic and incident overlays from licensed/consented sources.
- Indoor navigation and vertical addressing where suitable maps exist.

## 8. API design principles

Expose versioned APIs with bounded queries, pagination, authentication, scopes, rate limits and explicit data provenance. A coordinate lookup should return the dataset release and relevant source records. A route response should include engine/network version, mode, distance, duration, restrictions, uncertainty and calculation time. Unsupported capabilities must be reported as unavailable, not silently simulated.

Separate public, authenticated, private and shipment-scoped location responses. Exact home/farm coordinates and access instructions must never appear in public geocoding, public QR pages, analytics or unrestricted nearby search.

## 9. Quality and validation programme

Build a Kenya reference test suite covering urban blocks, informal settlements, rural compounds, farms, islands, highlands, arid areas, border areas and low-connectivity settings. Measure:

- horizontal error distribution by capture method and environment;
- correct administrative-area resolution and ambiguity rate;
- building/entrance match rate, not just centroid proximity;
- geocoding precision/recall and no-result rate;
- route completion, distance/time error and mode suitability;
- data freshness, geographic coverage and licence compliance;
- privacy leakage and unauthorised location disclosure.

Publish methodology and limitations. Do not market a single national accuracy number unless it is supported by a representative independent test programme.

## 10. Operating model and partnerships

Anwani can combine open/licensed government datasets, county data, field surveys, partner datasets, user-contributed observations and delivery feedback. Each source remains attributable and governed by its licence. User-contributed coordinates must not be silently converted into official geography.

Potential map, satellite, GNSS, telecom and routing providers are inputs or infrastructure partners, not owners of Anwani's permanent place identity. Avoid lock-in by preserving source provenance, open interchange formats and provider-neutral internal IDs.

## 11. Explicit non-goals and safeguards

- Anwani will not build or claim to operate a satellite positioning constellation as part of this roadmap.
- A GPS/GNSS fix does not prove a person is at a legally owned property.
- A place centroid is not a door, gate or safe vehicle stopping point.
- Straight-line distance is not road distance or travel time.
- Administrative polygons do not automatically establish legal rights or delivery reachability.
- No public household-coordinate directory.
- No automatic identity merge from coordinate proximity.
- No nationwide routing, traffic or navigation claim before data acquisition, validation and operational testing.

## 12. Immediate engineering sequence

1. Add a position-observation domain model with source, time, accuracy and coordinate-reference metadata.
2. Align provisional address capture to that model without breaking existing clients or discarding legacy observations.
3. Add tested geodesic distance/proximity primitives and accuracy-aware ambiguity handling.
4. Design the spatial database repository and indexes, with private/public separation and consent-aware queries.
5. Implement point-in-area against versioned, licensed administrative boundaries.
6. Build geocoding and reverse-geocoding APIs only after searchable data and coverage metadata exist.
7. Acquire and validate road/path and entrance datasets before routing/navigation work.

The goal is not to pretend that Anwani already has GPS coverage. The goal is to build the trusted geographic intelligence layer that makes raw positioning useful, understandable and actionable throughout Kenya.
