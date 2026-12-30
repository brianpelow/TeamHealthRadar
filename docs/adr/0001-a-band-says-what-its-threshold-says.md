# ADR 0001: A band says what its threshold says

**Status:** Accepted
**Date:** 2026-12-30

## Context

A health score is quoted long after the reasoning behind it is forgotten. If the label and the threshold disagree, the label wins the argument.

## Decision

1. The text that describes a band states the threshold that selects it.
2. A metric with no source is reported as not measured, with a note on what source it needs.
3. Sample data is labelled as sample data.

## Consequences

The thresholds are adapted from DORA's 2023 report. DORA has since moved away from fixed bands and advises a team to compare itself with its own history.
