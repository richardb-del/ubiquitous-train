---
name: change-docs
description: Write the committed artifacts for a change - intent.md, spec.md and plan.md under docs/<ticket>/. Use whenever someone describes a new idea, a ticket, an incident or a feature request, or asks for an intent, spec or plan.
---

# Change docs

Every change at Larkspur leaves three short files in `docs/<ticket>/`. Each is
read by the next stage, and together they are the audit trail. Keep each under
40 lines. Write in plain English that a product owner can correct.

## intent.md (Stage 1: Plan) - what and why

```
# Intent: <title>
Author: <who asked> (<team>). Source: <ticket | conversation | incident>. Status: draft.
## Problem
## Proposed outcome
## Affected users and systems
## Constraints
## Open questions
```

## spec.md (Stage 2: Design) - exactly what will exist

Requirements and design in one file: endpoints with params, response shape and
errors, data touched, and how CLAUDE.md's security standards apply. End with
`## Areas of concern`: anything in the request that conflicts with CLAUDE.md,
REVIEW.md or a house skill, quoting the rule. Never resolve a conflict silently.

## plan.md (Stage 3: Build) - how, in which order, and the proof

```
# <ticket> - plan
Intent: docs/<ticket>/intent.md - Spec: docs/<ticket>/spec.md
## Build            (numbered steps naming the files that change)
## Must pass before merge   (tests, CI checks, reviews, code-owner approval)
## Flagged risks    (each conflict from spec.md, and what was decided)
Status: awaiting the engineer's approval.
```

Stop after writing plan.md and ask the engineer to approve it. Do not write code
until they do. When the code later departs from the plan, update plan.md in the
same commit.
