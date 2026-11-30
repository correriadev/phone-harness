---
name: phone-harness
description: Operate and observe an authorized Android or iPhone through the Phone Harness fork. Use for mobile app exploration, reproduction, and end-to-end journeys that need a phone.
---

# Phone Harness

## Runtime and source

Use this skill's `scripts/run_phone_harness.py` launcher. It locates the
`correriadev/phone-harness` checkout when run there. For a copied skill, use
`--checkout` or set `PHONE_HARNESS_CHECKOUT` to the fork's root. The explicit
path takes precedence. If source is missing, restore the selected checkout.

Run from the fork root.

```bash
python skills/phone-harness/scripts/run_phone_harness.py -- skill
python skills/phone-harness/scripts/run_phone_harness.py -- doctor android
```

Use `skill` to read the helper catalog and the relevant platform section.
Pass CLI arguments after `--`. With no arguments, pass Python on stdin.
Use the project's Python or specify its executable with `--python`. The
launcher preserves working directory, streams, and exit status.

When setup is authorized, use a Python 3.12 virtual environment and install
the checkout with `python -m pip install .`. Android also needs ADB. Personal
iPhone control requires macOS, paired iPhone Mirroring, and its permissions.
Install dependencies in the selected interpreter environment. The launcher
loads the fork's source ahead of installed packages and excludes the caller's
working directory, `PYTHONPATH`, and user-site packages from module lookup.

The launcher disables telemetry and update checks and executes Python with the
caller's privileges. Update the checkout through Git from `correriadev/phone-harness`.
Keep helpers and evidence outside the checkout. Helpers default to a per-user
workspace or an explicitly chosen `PH_AGENT_WORKSPACE`.

## Project and device context

For project work, query an available `.project-mapper/graph.sqlite` with the
compatible mapper CLI in `--offline` mode. Check identity and coverage, then
reopen consequential sources. If unavailable or incomplete, use the project's
`docs/README.md` and relevant code/runbooks. A map does not authorize actions.

Identify the intended device, app, build, initial state and permitted effects
from the request and runbook. Use explicit `ANDROID_SERIAL` for Android or
`--session SID` after the launcher's `--` for cloud sessions. Keep one device
per process and one acting agent per device. A cloud phone is a separate
device and account context; do not start one as an implicit fallback.
Pairing, unlocking and account sign-in require the user's authorized setup.
Apply existing task authorization before acting; ask only for missing authority
or a physical step that blocks the requested task.

## Execute and verify

1. Establish the expected observable change and inspect supported operations
   before using a platform-specific helper.
2. Prefer Android package IDs and accessible controls (`ui`, `tap_ui`) over
   ambiguous app names or coordinates. Read a fresh screen before acting.
3. Execute an action, then check the result of `wait_for_text`, `wait_for_app`
   or a scenario-specific predicate. A false/empty return or stable image is
   not a successful business outcome. Batch only proven sequences.
4. Record device/build identity, scenario, actions, observations and failures.
   Correlate UI outcomes with APIs, persistence or events when the scenario
   requires them. Reuse the project's test runner and evidence format; this
   executor does not create E2E coverage or issue a QA verdict by itself.

## Current capability limits

- On Linux/Windows, `screen_info`, `image_point` and `tap_image_point` import
  Apple frameworks and fail in the imported baseline. Use direct Android
  screenshot pixels with `tap` where suitable; do not claim those helpers work.
- Android text entry is ASCII; accented text and emoji need another validated
  input method. An unavailable accessibility tree has automatic Vision OCR
  fallback only on macOS; elsewhere inspect a screenshot with a capable model.
- iPhone Mirroring exposes pixels, not the app's accessibility tree, app
  inventory or current app ID. Check `supports()`; API names do not establish
  equivalent capabilities across devices. Camera, Face ID and multi-touch
  flows are outside the baseline's documented support.

Read the selected fork's `README.md` for installation and `setup/` for
platform details.
