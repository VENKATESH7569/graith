# Contributing to graith

Thank you for helping. graith is small on purpose: a bundle format, a CLI
that checks and runs bundles, and a catalogue of skills whose every number
re-runs. Contributions of every size are welcome, from a fix to the spec to a
new bundle.

## Set up and run the tests

You need Python 3.10 or newer and a virtual environment. Then:

```bash
git clone https://github.com/darg-labs/graith && cd graith
pip install -e ".[dev]"
ruff check src tests tools && pytest
```

The shield tests need haud, which builds from Rust source (`pip install
"haud @ git+https://github.com/darg-labs/haud@9851fc5b609c2a079c7bf40cf8c61512c84ada22#subdirectory=python"`);
without it they are skipped. To re-run a catalogue skill, install its
providers with `graith deps skills/NAME > deps.txt && pip install -r deps.txt`,
then `graith eval skills/NAME`. Before opening a pull request, also run what
CI runs: `graith verify --all skills` and `graith index skills` (the index in
`skills/` must not change).

## The quality bar

graith exists so that claims about robot skills can be checked, so every
claim here has to be checkable too.

- **Receipts.** A number in the README, a card or a PR description comes from
  a receipt in a bundle, produced by `graith eval --write`, or is cited from
  a source repository's CLAIMS in the manifest's `reference` entries. Never
  type a number into a card that is not in one of those.
- **Sealed seeds are never used for selection.** Develop and tune on the
  provider's development seeds. An evaluation's sealed range is chosen before
  any result exists, ideally the one the source repository already fixed, and
  is used once, through `graith eval`.
- **Bundles come from receipted work.** A new catalogue bundle packages a
  policy whose results already exist in a public repository at a pinned
  commit; add its receipts to `tools/crosscheck_sources.py` so they are
  compared with the source rows.
- **CLAIMS rows for every number.** Add rows to [CLAIMS.md](CLAIMS.md) with
  the receipt, the command and the commit.
- **Honest limits.** Every card's Limits section starts with its most
  important limit, which the catalogue table shows. Keep the README's "What
  doesn't work yet" true. A negative or mixed result is a result: write it
  down plainly.

## Claiming an issue

Pick an issue from the [roadmap](ROADMAP.md) or the
[`good first issue`](https://github.com/darg-labs/graith/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)
list and comment on it to say you are taking it. If you go quiet for two
weeks, someone else may pick it up. For anything not on the roadmap, open an
issue first so we can agree on the scope.

## Pull requests

- CI must be green: ruff, the tests on every tested Python version, and
  `graith verify` on every bundle. A change to `skills/` or to the runtime
  also re-runs every evaluation (Skills eval).
- Keep pull requests small and focused: one issue, one change.
- Add tests for new behaviour, and update the spec, the README and CLAIMS.md
  in the same PR. A change to the bundle format updates
  [docs/spec.md](docs/spec.md) and the JSON Schema together.
- Never remove an existing capability in a PR without discussing it in an
  issue first.

## Licence

No CLA and no DCO sign-off. By contributing you agree that your contribution
is licensed under the repository's licence, MIT OR Apache-2.0, as described in
the [README](README.md#license).

## Conduct and security

Please follow the [code of conduct](CODE_OF_CONDUCT.md). Report security
problems privately as described in [SECURITY.md](SECURITY.md), not in a public
issue.
