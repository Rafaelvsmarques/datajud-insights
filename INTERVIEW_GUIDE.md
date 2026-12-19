# Learning and interview guide

This is an AI-assisted synthetic portfolio project. Run and understand it independently before claiming mastery.

## Walkthrough

1. Inspect the bundled fixture's DataJud-inspired metadata fields and demonstrate that no real identifiers are included.
2. Run the command and reconcile hit counts: received = accepted unique + duplicates + invalid hits + conflicting excluded rows.
3. Open the HTML dashboard; explain why unknown is not zero.
4. Examine the March 2024 movement derived from a February local timestamp with a -03:00 offset.
5. Generate output in two fresh directories and compare hashes. Demonstrate that source bytes determine the input fingerprint and same input yields byte-identical output.

## Interview questions

- Why distinguish a DataJud-like record ID from a unique judicial proceeding? The record identity can reflect multiple metadata dimensions; the unit of count must be declared.
- Why exclude conflicting duplicates rather than keep the first? Arbitrary order should not change the accepted result.
- Why retain missing values? Silently dropping nulls biases the apparent coverage; reporting them separately makes uncertainty explicit.
- Why normalize time zones? Month boundaries can change across time zones, so the grouping convention must be reproducible.
- Why is reported total not the received page count? Search responses may be partial, bounded or approximate; neither guarantees a complete population.
- Why avoid real identifiers? Legal metadata may identify people; aggregation and synthetic data reduce but do not eliminate privacy concerns.
- Why no legal time calculations? Movement metadata alone does not establish deadlines, notices, suspensions or verified official procedural context.

## Exercises

- Add a fake record with an invalid movement item and write a test for its quality flag.
- Add a truly empty movement list and compare it with a missing list.
- Write a test for an empty fixture with total relation gte and no timeout flag.
- Add a filtered synthetic aggregation while preserving reconciliation of the selected sample.
- Discuss how a future lawful integration would separate extraction, minimization, paging, aggregate generation, key handling and privacy reviews.

## Business case (hypothetical)

A data analyst exploring a dashboard of metadata must distinguish data completeness from aggregate trends. A synthetic pipeline allows training on data validation, normalization and reproducibility without exposing actual proceedings. Potential audience: data engineering and BI trainees, integration analysts or legal-technology teams. Competing approaches include SQL/BI tooling and ETL pipelines; this project is a narrow teaching prototype, not a real-data research tool. No clients, revenue, external measurements or court performance claims.

Truthful profile text: "AI-assisted offline metadata analytics lab using synthetic DataJud-shaped fixtures, deterministic deduplication and quality validation, UTC monthly aggregation, and reproducible JSON/CSV/HTML outputs."
