# Code conventions

Defaults for the project's code. They are constraints, not suggestions. A project's own `CLAUDE.md` wins where it is stricter or different.

Where they apply:

- Planning turns them into concrete text in the plan's definitions and module contracts.
- Phase agents build to them.
- Review treats a violation as a finding.

Catching a violation at plan time beats catching it in review, which beats the user finding it at run time. When unsure whether something belongs in code or configuration, choose configuration and note it in the plan.

## 1. Configuration, not hardcoded values

Paths, parameters, thresholds and category values live in configuration files, not in source. The one exception is a clearly labelled configuration block at the top of a workflow entry point. Anywhere else, a literal that a user might want to change is a defect.

## 2. Data comes from its source

When a script needs data that lives in a database or a configuration, it fetches it at run time. It does not embed a copy.

## 3. Layers stay agnostic, and the contract says how

Base classes and shared utilities do not know concrete fields, labels, categories or file paths; the caller injects them. Each module states what it must not depend on (the plan's module contracts table). A base class that names a specific label is a violation.

## 4. Names say what code acts on

A function or module is named for what it operates on: a loader of simulated readings is `load_simulated_readings`, not `load_raw_readings`. Analysis scripts are named and ordered so the pipeline can be read from the file names.

## 5. One file, one concern

A module has one responsibility. Split by concern rather than growing one large file, and raise the split at plan time, in the module contracts.

## 6. The workflow owns idempotency and outputs

Never overwrite existing outputs without the user's confirmation. Skipping finished work and cleaning outputs belong to the orchestrating workflow; tasks are pure processors that receive resolved paths and write their outputs.
