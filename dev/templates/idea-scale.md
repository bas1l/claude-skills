<!--
  The idea-readiness scale. Score each characteristic 0 to 4 against these rungs. A score of 2 or
  less is weak and gets one targeted refinement question (the "next" hint says what is missing).
  The characteristics mirror the plan template, so a 4 maps onto a plan section.
-->

# Idea-readiness scale (0 to 4 per characteristic)

## 1. Goal and motivation
- 0 absent: no goal stated
- 1 an activity named, no outcome ("work on the exporter")
- 2 outcome stated, no why
- 3 outcome and why
- 4 outcome and why in one crisp sentence, tied to a concrete trigger
- next: state the outcome and why it matters, in one sentence.

## 2. Success criteria
- 0 absent
- 1 implied only
- 2 stated but not measurable ("works well", "looks good")
- 3 at least one measurable criterion ("re-running reproduces identical images")
- 4 measurable, with edge cases or an explicit acceptance test
- next: state one measurable way to know it is done.

## 3. Definitions
- 0 load-bearing terms undefined
- 1 terms used, none defined
- 2 some defined, a key one still vague
- 3 every load-bearing term pinned
- 4 pinned and testable (for example, "intact" means a re-run reproduces the exact outputs plus the new ones)
- next: define the term the task hinges on, in testable words.

## 4. Constraints and conventions
- 0 none stated
- 1 vague ("keep it clean")
- 2 one real constraint named
- 3 hard limits stated, plus the relevant standing conventions
- 4 limits plus specific conventions named (configuration-driven, no hardcoding, agnostic layers)
- next: name the hard limits and any standing convention that applies.

## 5. Scope (in and out)
- 0 unbounded
- 1 in scope only, and fuzzy
- 2 in scope clear, nothing said about out of scope
- 3 in and out of scope both stated
- 4 in and out, plus explicit non-goals that prevent drift
- next: say what is explicitly out of scope.

## 6. Decomposition
- 0 one undifferentiated blob
- 1 implied ordering
- 2 a couple of steps sketched
- 3 discrete, ordered steps
- 4 ordered steps with dependencies noted
- next: break it into discrete, ordered points.

## 7. Architecture and module impact
- 0 unknown
- 1 "somewhere in the code"
- 2 an area or file named
- 3 modules named, and what changes in each
- 4 modules and their boundaries ("must not know about"), ready to become module contracts
- next: name the modules touched and what each must not depend on.

## 8. Risks and unknowns
- 0 none considered
- 1 "might be tricky"
- 2 one risk named
- 3 key risks named
- 4 risks plus the open unknowns to resolve first
- next: name the biggest risk or the key unknown to resolve first.

---
Weak means 2 or less (gets a refinement question). Plan-ready means every characteristic at 3 or more (overall 24 of 32 or higher).
