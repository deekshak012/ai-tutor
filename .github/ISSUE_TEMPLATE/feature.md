---
name: Curriculum module
about: A read-to-understand explainer module for ai-tutor (no code is written)
title: "M<NN> — How <component> works (<ID>)"
labels: type:feature, owner:agent
---

## Module
<!-- M<NN> · Part N -->

## Component
<!-- `<ID>` — <name> of the component being explained -->

## What you'll understand
<!-- One or two sentences on what the reader will be able to explain afterward -->

## The explainer must cover
Quick read: about 5 minutes (~500–800 words), plain language, no code.
- [ ] One-line summary and why it exists
- [ ] How it works — one small Mermaid diagram plus a few plain steps
- [ ] Where data lives (stores/tables, or "none")
- [ ] A short example
- [ ] Three check-yourself questions
- [ ] Links to concept docs in `docs/concepts/` for depth

## Deliverable
`docs/curriculum/<NN>-<slug>.md`, authored by `doc-writer` (**owner:agent**). No code.

## Reading order
<!-- Prereqs: M.. · Next: M.. -->

## Acceptance
- [ ] Explainer committed at `docs/curriculum/<NN>-<slug>.md` following `docs/templates/curriculum-module-template.md`
- [ ] Quick read (~500–800 words) with a Mermaid diagram and an example
- [ ] `reviewer` confirms it is accurate against the architecture/data references
- [ ] A reader can explain the component end to end **without seeing code**
