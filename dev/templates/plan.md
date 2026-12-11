# Plan: <Feature Name>

**Created:** <YYYY-MM-DD HH:MM>
**Status:** Draft
**Base Branch:** `<current branch>`
**Branch:** `feature/<feature-name>`
**Started:** -
**Completed:** -

---

## Overview

**What:** <one sentence: what is being built>
**Why:** <the problem solved or the improvement made>
**How:** <the approach in one sentence>

## Problem Statement

<The current limitation, why it matters, and the user impact or technical debt.>

## Goals

### In Scope
1. <specific goal>
2. <specific goal>

### Out of Scope
- <explicitly excluded item, or future work>

## Success Criteria

- [ ] <measurable criterion>
- [ ] <measurable criterion>

## Definitions

<!-- Any term whose meaning the plan's correctness depends on ("intact", "realistic", "agnostic",
     "clean"), in concrete, testable words. Omit the section only if there are none. -->

- **<term>**: <what it means here, testably>

---

## Technical Design

### Approach

<The chosen solution and why.>

### Alternatives Considered

| Approach | Pros | Cons | Decision |
|----------|------|------|----------|
| <option A> | <pro> | <con> | Chosen |
| <option B> | <pro> | <con> | Rejected |

### Architecture & Module Contracts

<!-- A contract, not a principle. Phase agents build to this table and review checks against it. -->

| Module / layer | Responsibility | Inputs -> Outputs | Must not know about |
|----------------|----------------|-------------------|---------------------|
| <module> | <one job> | <in -> out> | <labels, paths, categories> |

<Signatures that change, integration points, a directory tree if it helps.>

---

## Implementation Plan

### Phase 1: <Foundation>
**Goal:** <what this phase achieves>
**Started:** -
**Completed:** -
**Model:** <optional: opus for a hard phase; default sonnet>

- [ ] <task 1.1>
- [ ] <task 1.2>

**Files Modified:**
- `<path>` - <what changes>

**Dependencies:** None

### Phase 2: <Core>
**Goal:** <what this phase achieves>
**Started:** -
**Completed:** -

- [ ] <task 2.1>

**Files Modified:**
- `<path>` - <what changes>

**Dependencies:** Phase 1

---

## Testing Plan

- [ ] Unit: <case and expected behaviour>
- [ ] Integration: <components working together>
- [ ] Manual: <steps that confirm the feature works>
- [ ] Edge cases: <unusual but valid input, boundary conditions>

## Documentation Plan

- [ ] <README, user guide, changelog or code comments to update>

## Rollback Plan

1. <how to revert: commits to revert, files or state to restore, data or migrations to undo>

## Risks and Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| <risk> | Low/Med/High | Low/Med/High | <how to prevent or handle> |

## References

- <related issue, plan or document>
