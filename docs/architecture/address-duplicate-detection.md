# Address Duplicate-Candidate Detection

**Status:** Pure domain candidate generator implemented; not connected to the private address repository, API or review workflow.

## Purpose

Help Anwani identify potentially repeated address registrations without making registration slow and without merging separate homes, units, farms or entrances. Registration remains immediate. Duplicate analysis is an asynchronous/background quality task once a private repository query is available.

## Behaviour

- Compares a bounded batch of up to 5,000 private address records using WGS84 great-circle distance.
- Same feature classes can produce `possible_duplicate` review candidates.
- Different feature classes are not duplicates. A small explicit set of related classes (such as building/building entrance) may produce a `possible_related_feature` hint instead.
- Uses the sum of reported horizontal accuracy radii plus a small 5m tolerance as a conservative review buffer. This is not a statistical confidence interval or proof of identity.
- Missing accuracy results in cautious review, never an assumed zero error.
- Search radius is configurable from 1m to 1,000m.
- Returns opaque IDs, broad distance bands, reason codes and review tiers only. It never returns coordinates, accuracy values, names, landmarks or access instructions.
- No probability score, identity assignment, merge, deletion or record mutation.

## Review tiers

- `priority_review`: same feature class and measured separation falls within the combined reported accuracy buffer.
- `standard_review`: same feature class and within the configured search radius, but outside that buffer.
- `cautious_review`: accuracy is missing or the records are related but different feature classes.

These are workload-prioritisation labels, not confidence scores. A nearby pair may be two neighbouring homes, separate entrances, separate businesses or apartment units.

## Integration requirements not yet implemented

A production worker must query only records it is authorised to inspect, use a spatial index (not a full national in-memory scan), exclude inactive/superseded records as policy requires, respect privacy partitions, record the algorithm version and audit its candidate generation. Human review must record evidence and a decision; no candidate may change an address identity by itself.
