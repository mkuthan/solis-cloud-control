---
description: Propose or create the next Solis release tag
---

Prepare a release. $ARGUMENTS is an optional target version (e.g. `v2.26.0`); if empty, propose one.

- Find the last tag and diff the shipped changes since it: `git log <last-tag>..origin/main -- custom_components/`.
- Decide patch vs minor from that diff and ask me to confirm. Do not decide unilaterally.

Plan mode, or no version given: stop after proposing the version.

Build mode with a confirmed version:
- Require green CI and Validate runs on `main` for the exact merge commit you will tag. If either is red or still running, wait or stop — never tag red.
- Create a lightweight tag on that explicit full SHA (matching existing tags): `git tag <version> <full-sha>`.
- Push the tag: `git push origin <version>`. This triggers `.github/workflows/release.yml`, which stamps the version into `manifest.json` — do not edit any version file in the repo.
- Watch the Release run with `gh run watch` until it completes; stop and report if it fails.
- Verify the published release: non-prerelease unless the suffix says otherwise, `solis_cloud_control.zip` asset present, and the generated notes mention the intended changes.
- Comment on the linked issue(s) the release addresses: state the root cause briefly, link the release, and ask the reporter to confirm on hardware.
