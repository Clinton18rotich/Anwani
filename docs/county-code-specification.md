# KenyaGeo — County Code Specification

Version: 1.0
Status: Foundational specification

## 1. Purpose

Define how KenyaGeo stores county identifiers and externally
published county numbering representations.

## 2. Identifier types

### 2.1 KenyaGeo internal identifier

Format:
KG-CTY-NNNN

Examples:
KG-CTY-0001
KG-CTY-0036
KG-CTY-0047

Rules:
- Permanently assigned.
- Never reused.
- Independent of government numbering.
- Never generated from a county name.

### 2.2 County numerical sequence

Range: 1–47.

Represents the county's position in the constitutional
First Schedule.

### 2.3 Two-digit representation

Format: NN

Examples:
01, 36, 47

### 2.4 Three-digit representation

Format: NNN

Examples:
001, 036, 047

## 3. Code storage

County-code records must contain:

- code_id
- county_id
- code_system
- code_value
- issuing_authority
- source_refs
- verification_status
- valid_from
- valid_to

Codes must be stored as strings to preserve leading zeroes.

## 4. Source attribution

Every external code representation must identify its source.

A code found in multiple government publications must retain
all applicable source references.

A publication's formatting must not automatically be interpreted
as proof of a distinct legal code system.

## 5. Validation rules

- Exactly 47 county master records.
- Every code record references an existing county.
- No duplicate code within the same code system and effective period.
- Two-digit values must contain exactly two digits.
- Three-digit values must contain exactly three digits.
- Numerical sequence must remain between 1 and 47.
- County names must not be used as identifiers.
- Unverified codes must not enter verified production data.

## 6. Change management

Never silently replace an existing code.

Record:
- Previous value.
- New value.
- Issuing authority.
- Supporting publication.
- Effective date.
- Date KenyaGeo recorded the change.

## 7. Commercial data quality

KenyaGeo internal identifiers, schemas and software are
maintained independently.

Government-published codes remain attributed to their
respective issuing authorities.

No exclusive ownership of public government codes is claimed.

## 8. Clarification: County numbering and formatting

The numerical sequence 1–47 represents constitutional county order.

Two-digit and three-digit representations may be formatted
versions of that same sequence.

Examples:
- 1
- 01
- 001

These representations must not automatically be classified
as three independent legal code systems.

KenyaGeo will distinguish:

1. Constitutional county order.
2. Published numeric representation.
3. Issuing authority.
4. Source publication.
5. Verified legal designation, if established.

A formatted representation must retain its original source.

Do not claim that a representation is an official statutory
code unless its legal or administrative designation is verified.

The canonical numerical sequence and KenyaGeo internal ID
remain separate fields.
