---
description: Diagnose and fix a Solis inverter support request issue
---

Handle the support request in $ARGUMENTS (issue number or URL).

Read the issue, its diagnostics and log. Figure out from the diagnostics and the code what this inverter needs that we don't support yet, cross-checking its CIDs and model against the existing factory configurations and the nearest supported model. Say what is verified and what is inferred — never claim hardware-verified.

In plan mode, present the diagnosis and fix plan only. In build mode, make the minimal fix following existing patterns, add or extend tests, run `mise run check`, then branch, commit, push, wait for CI, and open a PR referencing the issue. Stop before merge or tagging.
