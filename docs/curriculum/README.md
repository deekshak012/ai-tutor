# ai-tutor curriculum — how it all works

Claude builds each component of the AI tutor, and each one ships with a short explainer here — about a 5-minute read — that links straight to the real code. You read a module once its component is built and answer the check-yourself questions. You don't write code.

Each module maps to a GitHub issue. The deliverable is the component's code plus its explainer (`NN-slug.md`), in the same PR. Modules are numbered in **build order**, which is also the reading order: each one only depends on modules before it. 🔵 = core idea, ◻️ = plumbing/UI. ✅ = built, so the explainer links to real code. Modules without ✅ aren't built yet: any explainer already written for them describes the plan, and gets updated to match the code once the component is built. Every module is a quick read; the linked concept docs hold the extra depth.

## Part 1 — Foundations (v0.0)
- ◻️ ✅ **M01** — Backend & data store ([#1](https://github.com/deekshak012/ai-tutor/issues/1)) → `01-backend-and-data-store.md`
- 🔵 ✅ **M02** — Model gateway ([#2](https://github.com/deekshak012/ai-tutor/issues/2)) → `02-model-gateway.md`
- ◻️ ✅ **M03** — Tracing & observability ([#3](https://github.com/deekshak012/ai-tutor/issues/3)) → `03-tracing-and-observability.md`
- 🔵 ✅ **M04** — Eval runner ([#4](https://github.com/deekshak012/ai-tutor/issues/4)) → `04-eval-runner.md`
- ◻️ ✅ **M05** — Test courses & fact checks ([#5](https://github.com/deekshak012/ai-tutor/issues/5)) → `05-test-courses-and-fact-checks.md`

## Part 2 — Courses & planning
- ◻️ ✅ **M06** — Frontend shell ([#6](https://github.com/deekshak012/ai-tutor/issues/6)) → `06-frontend-shell.md`
- ◻️ **M07** — Course data model + API ([#8](https://github.com/deekshak012/ai-tutor/issues/8)) → `07-course-model.md`
- ◻️ **M08** — Course creation UI ([#9](https://github.com/deekshak012/ai-tutor/issues/9)) → `08-course-creation-flow.md`
- 🔵 **M09** — Course Planner agent ([#10](https://github.com/deekshak012/ai-tutor/issues/10)) → `09-course-planner-agent.md`
- ◻️ **M10** — Outline view/edit UI ([#11](https://github.com/deekshak012/ai-tutor/issues/11)) → `10-outline-view-edit.md`

## Part 3 — Research & grounding
- 🔵 **M11** — Prompt-injection defense (web content as data) ([#12](https://github.com/deekshak012/ai-tutor/issues/12)) → `11-prompt-injection-defense.md`
- 🔵 **M12** — Researcher agent ([#13](https://github.com/deekshak012/ai-tutor/issues/13)) → `12-researcher-agent.md`
- 🔵 **M13** — Grounding & citations ([#14](https://github.com/deekshak012/ai-tutor/issues/14)) → `13-grounding-and-citations.md`

## Part 4 — Lessons & the live Tutor
- ◻️ **M14** — Slide data contract ([#15](https://github.com/deekshak012/ai-tutor/issues/15)) → `14-slide-data-contract.md`
- ◻️ **M15** — Slide renderer ([#16](https://github.com/deekshak012/ai-tutor/issues/16)) → `15-slide-renderer.md`
- 🔵 **M16** — Lesson Builder workflow ([#17](https://github.com/deekshak012/ai-tutor/issues/17)) → `16-lesson-builder-workflow.md`
- 🔵 **M17** — Tutor agent loop ([#18](https://github.com/deekshak012/ai-tutor/issues/18)) → `17-tutor-agent-loop.md`
- ◻️ **M18** — Slide + chat UI ([#19](https://github.com/deekshak012/ai-tutor/issues/19)) → `18-slide-chat-interface.md`

## Part 5 — End-to-end testing
- ◻️ **M19** — E2E browser tests (Playwright) ([#20](https://github.com/deekshak012/ai-tutor/issues/20)) → `19-e2e-testing-playwright.md`
- ◻️ **M20** — Test-writer helper for unit tests (optional) ([#7](https://github.com/deekshak012/ai-tutor/issues/7)) → `20-unit-testing-and-the-test-split.md`

---

Modules M01–M20 correspond to the (formerly v0.0 + v0.1) issues. Later topic areas — knowledge store, retrieval/context packets, optional sources & ingestion, exercises & assessment, the learner model & knowledge tracing, voice, homework, optimization — become further modules when you ask to add them (see `docs/backlog/backlog-draft.md`).

Each explainer follows `docs/templates/curriculum-module-template.md`.
