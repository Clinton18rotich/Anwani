# Administrative Change Observation Ingestion

**Status:** Source-observation staging and validation foundation. No Kenyan administrative change observations have been imported or legally confirmed.

## Why this layer exists

A Gazette notice, county register or census publication may describe a creation, renaming, split, merger, abolition, transfer or boundary adjustment before Anwani has established the permanent identities involved. Requiring permanent `ANW-` IDs at transcription time would encourage premature identity decisions.

This layer therefore records what a source says using its own record references. It does not create place identities or assert that a proposed legal change took effect.

## Observation contract

The staging file is `data/staging/administrative-change-observations.json`. The validator is `scripts/validate_administrative_change_observations.py`.

Each observation records:
- stable observation ID in the `ACO-` namespace;
- registered source ID and source-native subject/related record references;
- a provisional event classification;
- source status, effective-date claims and timezone-aware capture time;
- exact evidence location (notice, page, clause, register row);
- an explanatory note.

A split requires at least two related source records; a merger requires at least two subject records. These are source-level structural checks only, not proof of legal effect or identity continuity.

## Controlled promotion

Promotion into `historical-place-events.json` is a separate human-reviewed operation. Before promotion, reviewers must:
1. inspect the complete instrument and its commencement/assent/publication status where relevant;
2. verify source authenticity, custodian and licence;
3. resolve source-native references to reviewed place identities without name-only matching;
4. distinguish legal effective date from publication, capture and recorded dates;
5. establish whether the event changes identity, name, administrative classification or only a boundary;
6. record evidence, uncertainty, reviewer authority and decision.

A proposed rename may preserve an identity only when continuity is supported. Splits and mergers must preserve all branches. A staffing schedule, recruitment notice, census EA map or similarly named record cannot alone establish a legal administrative change.

## Safety and publication

The validator rejects unknown sources, duplicate observation IDs, malformed date intervals, naive timestamps, incomplete split/merge references and premature permanent Anwani IDs. It does not authenticate documents, verify legal status, validate that source-native references exist in the source file, or publish data.

The staging registry currently contains zero observations. This is not a national administrative-change dataset and does not establish any current or historical village count.
