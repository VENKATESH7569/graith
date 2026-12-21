# Security policy

graith is research software from Darg Labs. A verified bundle tells you that
its files are the ones its manifest pins and that its receipts are internally
consistent; it does not make the skill safe to run on a robot, and a shield
is only as good as its rules and the model that predicts the next state (see
[What doesn't work yet](README.md#what-doesnt-work-yet)). Running a bundle
runs code: `callable` and `scripted` policies execute Python, and every
target imports its provider package. Run `graith scan` first and treat
bundles from people you do not trust as you would any other code. We still
want to hear about security problems.

## Reporting a vulnerability

Please **do not open a public issue** for a security problem.

Report it privately through GitHub's private vulnerability reporting: open
the repository's **Security** tab and choose **Report a vulnerability**
(<https://github.com/darg-labs/graith/security/advisories/new>). Only the
maintainers can see the report.

Please include:

- the affected component (CLI command, module, schema, workflow) and commit;
- what an attacker can do, and the conditions they need;
- steps or a minimal bundle that reproduces it;
- any fix or mitigation you suggest.

We aim to acknowledge a report within 7 days and to agree a disclosure date
with you once we understand the problem. We will credit you in the advisory
unless you ask us not to.

## Scope

In scope:

- a bundle that `graith verify` passes although a hashed file, receipt or
  signature was changed (a bug in hashing, `[files]` checking, receipt
  checks or signature verification);
- archive handling: a `.graith` archive that writes outside its extraction
  folder, or a crafted archive that makes `verify` misbehave;
- `graith scan` or `graith verify` executing bundle code (both must only
  read files);
- `graith run` or `graith eval` running a bundle without the shield when the
  bundle requires it, or a shield wired so that it does not see the actions;
- rule text that makes the rule parser misbehave;
- the CI workflows in `.github/`.

Out of scope: what a bundle's own code does once you choose to run it (that
is the reason for `graith scan`), vulnerabilities in dependencies that are
already public (report them upstream), and the absence of physical safety
guarantees, which the README states.

## Supported versions

Only the latest commit on `main` is supported. There are no releases.
