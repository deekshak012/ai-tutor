---
name: Component module
about: A component Claude builds, shipped with a short explainer that links to its code
title: "M<NN> — <Component> (<ID>)"
labels: type:feature, owner:agent
---

## Module
<!-- M<NN> · Part N -->

## Component
<!-- `<ID>` — <name> of the component being built -->

## What it does
<!-- The behavior to build, and its input/output contract -->

## What you'll understand
<!-- One or two sentences on what the reader will be able to explain afterward -->

## Depends on
<!-- Components that must be built first, e.g. PLAT-02 (#2, M02). Module numbers follow build order, so these are always earlier modules. -->

## Required eval
<!-- The eval this component must pass, or "n/a (no model call)" -->

## Deliverable
- Code and tests on `feature/<ID>-<short-name>`, built by Claude (**owner:agent**)
- Explainer at `docs/curriculum/<NN>-<slug>.md`, written by `doc-writer` in the same PR, linking to the code

## The explainer must cover
Quick read: about 5 minutes (~500–800 words), plain language, no code blocks.
- [ ] One-line summary and why it exists
- [ ] How it works — one small Mermaid diagram plus a few plain steps
- [ ] Where it lives in the code — links to the real files and key functions
- [ ] Where data lives (stores/tables, or "none")
- [ ] A short example
- [ ] Three check-yourself questions
- [ ] Links to concept docs in `docs/concepts/` for depth

Concepts to cover: <!-- comma-separated list; link or create a concept doc for each -->

## Reading order
<!-- Prereqs: M.. · Next: M.. -->

## Acceptance
- [ ] Component built with tests; lint and tests pass in CI
- [ ] Explainer marked **Status: built**, describes what was actually built, and every code link resolves
- [ ] `reviewer` confirms the code meets this issue and the explainer matches the code
- [ ] Deeksha can explain the component end to end from the explainer and its links
