# Boundary change detection

## Purpose

`scripts/boundary_change_detection.py` compares two dated geometry versions
already asserted to belong to the same permanent Anwani place ID. It produces
an evidence observation for review; it does not write to the historical event
registry or place master.

## Signals

The engine reuses the spatial comparison engine and records:
- intersection over union;
- asymmetric coverage ratios;
- boundary Hausdorff distance in the selected projected metre CRS;
- relative area change;
- canonical geometry digests;
- source record references, version references, valid dates and recorded time;
- exact screening thresholds and software provenance.

It classifies the result as:
- `same_geometry_snapshot`: canonical input geometry digests match;
- `minor_geometry_variation_review`: geometries differ but do not cross the
  configured screening thresholds;
- `possible_boundary_adjustment`: one or more configured thresholds are
  crossed and a human should examine the evidence.

## What it does not infer

A pairwise geometry comparison cannot establish a legal boundary adjustment,
administrative transfer, split, merger, abolition or rename. Those require
separate documentary and authority evidence. In particular, this engine does
not infer split/merge events from overlap ratios, choose a successor, change
place IDs, create historical events, or update a current geometry pointer.

Thresholds are configurable screening parameters, not legal, cadastral or
survey standards. Different source accuracy, capture method, scale, date and
CRS can produce apparent changes. Source accuracy must be assessed separately.
The recorded time is when the observation is made; it is not the effective date
of a legal change. The input `valid_from` values are source/version metadata,
not proof of legal commencement.

## Required human review

A reviewer must check the underlying instrument or register, source custodian,
source independence, licensing, geometry provenance, effective dates, source
accuracy, classification namespace and any contradictory evidence. Only after
that review may a separate historical-event workflow create a candidate event.
Official claims require competent-authority confirmation.
