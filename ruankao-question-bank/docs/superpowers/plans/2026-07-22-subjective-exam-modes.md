# Subjective Exam Modes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add real case-analysis and essay practice alongside the existing comprehensive-knowledge question bank, with server drafts and immutable attempt history.

**Architecture:** Keep objective questions in the existing tables and introduce papers plus subjective items as a separate bounded model. A deterministic Python pipeline produces reviewed JSON seeds from the PDF/OCR corpus; Go imports and serves those records; React selects the appropriate objective or subjective workspace by subject.

**Tech Stack:** Python 3 OCR/text pipeline, Go `net/http`, MySQL 5.7+, React 19, TypeScript, Vite, Playwright.

## Global Constraints

- Canonical subject labels are exactly `综合知识`, `案例分析`, and `论文`.
- Only complete content is published; incomplete or media-dependent content remains draft data.
- Recall material is visible only with an explicit recall badge and source traceability.
- Subjective drafts auto-save after 1 second; submitted attempts are append-only.
- Existing objective attempts, favorites, API behavior, and 1003-question corpus remain compatible.
- No login, multi-user isolation, AI scoring, or full-paper timer in this version.

---

### Task 1: Subjective domain and migration

**Files:**
- Create: `backend/migrations/011_subjective_practice.sql`
- Create: `backend/internal/domain/subjective.go`
- Modify: `backend/internal/domain/models.go`
- Modify: `backend/internal/store/memory/store.go`
- Test: `backend/internal/store/memory/store_test.go`

**Interfaces:**
- Produce `Paper`, `SubjectiveItem`, `SubjectiveRequirement`, `SubjectiveAnswer`, `SubjectiveDraft`, `SubjectiveAttempt`, and `SubjectCatalogEntry` domain types.
- Extend `domain.Store` with catalog, subjective listing, draft upsert, attempt submission/history, and subjective rating methods.

- [ ] Write failing memory-store tests proving reference answers are hidden before submit, partial drafts round-trip, submitting appends an attempt and clears the draft, and an invalid answer shape is rejected.
- [ ] Run `go test ./internal/store/memory` and confirm failures are caused by missing subjective interfaces.
- [ ] Add migration 011 with `rq_papers`, `rq_subjective_items`, `rq_subjective_working_drafts`, and `rq_subjective_attempts`; use JSON columns for requirements, reference/scoring data, and answers, with foreign keys and year/subject/status indexes.
- [ ] Implement the domain types and in-memory behavior. Case answers use `responses: Record<string,string>`; essay answers use `title`, `abstract`, and `body`; autosave accepts partial content while submission requires every declared case requirement or all three essay fields.
- [ ] Run `go test ./internal/store/memory` and confirm all tests pass.

### Task 2: MySQL persistence, importer, and REST API

**Files:**
- Create: `backend/internal/store/mysqlstore/subjective.go`
- Create: `backend/internal/httpapi/subjective.go`
- Modify: `backend/cmd/importer/main.go`
- Modify: `backend/internal/httpapi/api.go`
- Test: `backend/internal/httpapi/api_test.go`
- Test: `backend/internal/store/mysqlstore/store_test.go`

**Interfaces:**
- `GET /api/v1/catalog`
- `GET /api/v1/subjective-items?subject=&year=&q=`
- `GET|PUT /api/v1/subjective-items/{id}/draft`
- `GET|POST /api/v1/subjective-items/{id}/attempts`
- `PUT /api/v1/subjective-attempts/{id}/rating`
- Importer defaults: `-papers seed/papers.json` and `-subjective-items seed/subjective-items.json`.

- [ ] Add failing API tests for fixed subject ordering, filters, hidden references, empty draft responses, valid autosave, required-field submission, history ordering, rating validation, 404s, and unknown JSON fields.
- [ ] Add failing MySQL helper tests for JSON serialization, exact corpus reconciliation, and source/paper/item foreign-key coverage.
- [ ] Run `go test ./internal/httpapi ./internal/store/mysqlstore ./cmd/importer` and verify expected failures.
- [ ] Implement transactional MySQL reads/writes and importer reconciliation. Corpus import may update papers/items but must not delete attempts; items removed from the published seed are marked draft rather than silently exposed.
- [ ] Register handlers, keep request bodies under 1 MiB, and return reference/scoring data only from a successful submission or history endpoint.
- [ ] Run `go test ./...` and confirm all Go packages pass.

### Task 3: PDF/OCR extraction and quality-gated seed generation

**Files:**
- Create: `scripts/extract_subjective_corpus.py`
- Create: `scripts/test_extract_subjective_corpus.py`
- Create: `scripts/validate_subjective_corpus.py`
- Create: `backend/seed/papers.json`
- Create: `backend/seed/subjective-items.json`
- Create: `data/subjective-drafts.json`
- Create: `data/subjective-import-summary.json`

**Interfaces:**
- `parse_case_section(text, source) -> list[SubjectiveItem]`
- `parse_essay_section(text, source) -> list[SubjectiveItem]`
- `merge_case_answers(items, answer_text) -> list[SubjectiveItem]`
- CLI supports `--check`, `--source-id`, and deterministic full generation.

- [ ] Create UTF-8 fixtures from representative 2019/2021/2024 corpus excerpts and write failing tests for case boundaries, subquestion IDs/scores, essay four-topic boundaries, recall flags, answer alignment, and missing-media quarantine.
- [ ] Run `python -m unittest scripts.test_extract_subjective_corpus` and confirm parser tests fail before implementation.
- [ ] Implement extraction with normalized punctuation and whitespace while preserving raw blocks, page ranges, source IDs, media references, and corrections. OCR all independent 2009-2018 case/essay PDFs and merge same-year answer-detail material; split 2021 and 2023-2025 composite sections.
- [ ] Publish only cases with material, requirements, aligned reference answers, and traceable pages; publish essays with complete prompt/requirements and source-grounded scoring points. Write everything else to `subjective-drafts.json` with an exclusion reason.
- [ ] Run the generator twice and compare hashes to prove idempotence, then run the validator and require zero duplicate IDs, orphan sources, invalid subjects, broken mappings, or unflagged recall records.

### Task 4: React three-subject workspace

**Files:**
- Create: `frontend/src/hooks/useSubjectiveBank.ts`
- Create: `frontend/src/components/SubjectTabs.tsx`
- Create: `frontend/src/components/SubjectiveQuestionCard.tsx`
- Create: `frontend/src/components/AttemptHistory.tsx`
- Modify: `frontend/src/lib/api.ts`
- Modify: `frontend/src/types.ts`
- Modify: `frontend/src/views/PracticeView.tsx`
- Modify: `frontend/src/styles.css`
- Test: `scripts/verify_fullstack_ui.mjs`

**Interfaces:**
- `SubjectKey = "综合知识" | "案例分析" | "论文"`.
- Subjective hook exposes `items`, `current`, `answer`, `saveState`, `attempt`, `history`, `updateAnswer`, `submit`, `rate`, and navigation methods.

- [ ] Extend Playwright first with failing assertions for the three tabs, case subquestion editors, essay title/abstract/body counters, autosave state, hidden-before-submit references, returned comparison content, attempt history, mobile overflow, and dark mode.
- [ ] Run `node scripts/verify_fullstack_ui.mjs` and confirm it fails on the missing subject tabs without writing real attempts.
- [ ] Implement API types/client and a separate subjective hook with a 1-second debounced save, abort-safe item loading, retryable save errors, and per-subject filter/index memory.
- [ ] Build the segmented subject control and subjective card. Lock the submitted snapshot, show source/recall/verification badges, render reference/scoring sections after submit, and allow a fresh draft for another attempt.
- [ ] Add history access and subjective statistics (`提交次数`, `已练题数`, `草稿数`, `练习时长`) without mixing them into objective accuracy.
- [ ] Run `npm run build` and the read-only Playwright suite at desktop/mobile/dark viewports.

### Task 5: Release, database rollout, and verification

**Files:**
- Modify: `backend/schema/full_schema.sql`
- Modify: `README.md`
- Modify: `docs/database.md`
- Modify: `CHANGELOG.md`
- Modify: `frontend/package.json`

**Interfaces:**
- Release version `0.11.0` documents the three-subject workspace, subjective data coverage, and known draft gaps.

- [ ] Add migration 011 to the full schema snapshot and document extraction, validation, migration, import, and status commands.
- [ ] Run migration 011 and the default importer against configured MySQL; record paper/item/draft/attempt counts and verify existing objective attempt/favorite counts are unchanged.
- [ ] Query every subject/year through the API, verify only the three canonical subject labels, and inspect representative case/essay records against rendered source pages.
- [ ] Run `go test ./...`, `python -m unittest scripts.test_extract_subjective_corpus`, both corpus validators, `npm run build`, `node scripts/verify_fullstack_ui.mjs`, and `git diff --check`.
- [ ] Review staged files for unrelated changes and secrets, commit as `feat: add three-subject ruankao practice`, push `codex/ruankao-v0.9.0`, and update the existing draft PR.
