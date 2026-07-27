# Contributing to Prolane

Thanks for your interest. Prolane (the `Project-Management_DVWA` repo) is a **deliberately
vulnerable** training target, so contributing here works a little differently from a normal
project. Please read this first, along with [SECURITY.md](SECURITY.md).

## The one rule: the intentional vulnerabilities are not bugs

Prolane is planted with intentional security flaws on purpose. **Do not "fix" them, report them,
or publish walkthroughs, solutions, or hints for them.** The exercise only works while the answer
key stays private: the ground-truth vulnerability manifest, the test suite, the verifier, and the
scoring are all kept out of this public repo by design.

That means:

- Please **do not** open issues or PRs that describe how to exploit the app, or that "patch" an
  intentional vulnerability. They will be closed.
- Please **do not** add a public vulnerability checklist, per-bug hints, an in-app solutions page,
  or a difficulty rating per bug. Those would spoil the exercise, which is why you will not find
  them here.

## What contributions ARE welcome

Fixes and improvements to the **non-vulnerable scaffolding**, the parts meant to be correct:

- **Launcher / setup / Docker:** `run.py`, `docker compose up`, dependency install, seeding, and
  cross-platform portability.
- **Realism:** making the product surface more believable (UI, copy, seed data), as long as it
  does not change or reveal the planted vulnerabilities.
- **Docs:** README, quickstart, this file, and the [happy-path guide](docs/happy-path.md), fixing
  anything wrong, unclear, or out of date.
- **Dependencies / tooling:** version bumps, build fixes, developer-experience improvements.
- **Genuine (non-intentional) bugs in the chassis:** crashes or errors that are clearly not one
  of the intended vulnerabilities (see [SECURITY.md](SECURITY.md) for the distinction).

### Adding or changing a vulnerability

A vulnerability never lands alone: the app change, its private manifest entry, and its tests are
one unit, maintained together by the maintainer. A drive-by PR that plants or removes a bug
without the corresponding private manifest work cannot be merged. If you have an idea for a new
modern vulnerability class, **open an issue to discuss it first** rather than sending code.

## Development setup

See the [README quickstart](README.md#quickstart). In short:

```sh
python run.py            # installs deps + seeds on first run, then starts both servers
```

Web runs on http://localhost:8082, API on http://localhost:8081.

## Pull request guidelines

- Keep PRs small and focused. Describe **what** and **why**, and link a related issue.
- **No real secrets.** Every secret in this repo is fake and clearly labelled. A PR that adds a
  real credential, key, token, or any real PII will be rejected.
- Match the surrounding code style. Keep source **ASCII-clean** (no smart quotes or em dashes).
- Do not commit anything from the private maintainer set (manifest, tests, verifier, scoring),
  and do not wire CI against it.

By contributing, you agree your work is licensed under the repository's [MIT License](LICENSE).
