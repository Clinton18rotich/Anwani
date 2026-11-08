# KenyaGeo

Verified Kenyan Geographical Data Infrastructure

## Purpose
Build, verify, maintain and commercialize a structured geographical
database and API covering Kenya's administrative and electoral systems.

## Product components
1. Kenya Geography Database
2. Kenya Geography API
3. Enterprise geographical data services

## Independent geographical classifications

### Electoral
County → Constituency → Ward

### National Government
County → Administrative Sub-county → Division
→ Location → Sub-location → Village

### County Government
County → County Sub-county → Ward → Village Unit

These classifications must remain distinct.
Relationships must be supported by authoritative evidence.

## Data quality requirements
- Stable internal identifiers
- Official names and codes where available
- Verified parent relationships
- Source documentation and publication dates
- Verification status
- Historical boundary and version tracking
- No invented geographical records

## Commercial strategy
Private data-management infrastructure, paid API access,
dataset licensing and enterprise services.

FarmDirect will be the first internal integration customer.

## Development policy
All source datasets must be independently audited and validated
before release or integration into FarmDirect.

No existing FarmDirect files will be modified during development.

## Initial release
kenyageo-v1.0.0
