"""The ``graith`` command line."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from graith import SPEC, __version__
from graith.bundle import BundleError, find_bundles, open_bundle


def _out(text: str, path: str | None) -> None:
    if path:
        Path(path).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
        print(f"wrote {path}")
    else:
        print(text)


def cmd_new(a) -> int:
    from graith.scaffold import new

    root = new(a.path, name=a.name, env_id=a.env_id, package=a.package, module=a.module)
    print(f"created {root}\nnext: write the policy, fill in graith.toml, run graith fingerprint, "
          f"add an [[evaluation]], then graith eval {root} --write and graith verify {root}")
    return 0


def cmd_lock(a) -> int:
    from graith.lock import lock

    hashes = lock(a.path)
    print(f"locked {len(hashes)} file(s) in {Path(a.path) / 'graith.toml'}")
    return 0


def cmd_pack(a) -> int:
    from graith.pack import pack
    from graith.verify import verify

    b = open_bundle(a.path)
    rep = verify(b)
    if not rep.passed and not a.force:
        print(rep.render())
        print("refusing to pack a bundle that does not verify (use --force to pack anyway)")
        return 1
    out, digest, tar_digest = pack(b, a.output)
    print(f"{out}\n  sha256      {digest}\n  tar sha256  {tar_digest}")
    return 0


def cmd_verify(a) -> int:
    from graith.verify import verify_path

    paths = []
    for p in a.paths:
        pp = Path(p)
        paths += find_bundles(pp) if a.all and pp.is_dir() else [pp]
    if not paths:
        print("no bundles found")
        return 1
    ok, reports = True, []
    for p in paths:
        rep = verify_path(p, pubkeys=a.pubkey or [], require_signature=a.require_signature)
        ok &= rep.passed
        reports.append(rep)
        if not a.json:
            print(rep.render())
    if a.json:
        print(json.dumps([r.to_json() for r in reports], indent=1))
    return 0 if ok else 1


def cmd_scan(a) -> int:
    from graith.scan import render, scan

    b = open_bundle(a.path)
    findings = scan(b)
    if a.json:
        print(json.dumps([f.__dict__ for f in findings], indent=1))
    else:
        print(render(b, findings))
    levels = {"high": {"high"}, "review": {"high", "review"}, "never": set()}[a.fail_on]
    return 1 if any(f.level in levels for f in findings) else 0


def cmd_eval(a) -> int:
    from graith import evaluate, shield_report
    from graith.evaluate import EvalError, comparison, make_receipt, render_comparison, write_receipt
    from graith.lock import lock
    from graith.receipts import expected_seeds, load_receipt

    results = []

    def message(text, **kwargs):
        if not a.json:
            print(text, **kwargs)

    def finish(code):
        if a.json:
            print(json.dumps(results, allow_nan=False))
        return code

    b = open_bundle(a.path)
    if a.write and b.archive:
        error = "--write needs a bundle folder, not an archive"
        results.append({"status": "error", "error": error})
        message(error)
        return finish(2)
    if a.write and a.limit is not None:
        error = "--write needs the full seed range; drop --limit"
        results.append({"status": "error", "error": error})
        message(error)
        return finish(2)
    evs = [b.evaluation(a.id)] if a.id else b.evaluations()
    if not evs:
        message(f"{b.label} declares no evaluation")
        return finish(1)
    ok = True
    for ev in evs:
        entry = {"id": ev["id"], "env_id": ev["env_id"]}
        if ev.get("needs") and not a.with_external:
            results.append({**entry, "status": "skipped", "needs": ev["needs"]})
            message(f"skip {ev['id']}: needs {ev['needs']} (pass --with-external to run it)\n")
            continue
        seeds = expected_seeds(ev)
        if a.limit:
            seeds = seeds[: a.limit]
        message(f"running {ev['id']}: {ev['env_id']}, {len(seeds)} seed(s) "
              f"({seeds[0]}-{seeds[-1]}){', shielded' if ev.get('shielded') else ''}", flush=True)
        try:
            if ev.get("shield_report") and ev.get("shielded"):
                rows, fresh = evaluate.run_evaluation_with_report(b, ev, seeds, jobs=a.jobs)
            else:
                rows, fresh = evaluate.run_evaluation(b, ev, seeds, jobs=a.jobs), None
        except (EvalError, RuntimeError, ImportError) as e:
            results.append({**entry, "status": "error", "error": str(e)})
            message(f"  error: {e}")
            ok = False
            continue
        if a.write:
            lock(b.root)
            b = open_bundle(b.root)
            rec = make_receipt(b, ev, rows, ev["command"])
            path = write_receipt(b, ev, rec)
            written = {"path": str(path)}
            if fresh is not None:
                shield_report.write(b, ev, fresh)
                written["shield_report"] = str(b.path(ev["shield_report"]))
            lock(b.root)
            b = open_bundle(b.root)
            results.append({**entry, "status": "written", **written})
            also = f" and {written['shield_report']}" if fresh is not None else ""
            message(f"  wrote {path}{also} and re-locked [files]")
            continue
        if not b.path(ev["results"]).is_file():
            results.append({**entry, "status": "error", "error": f"no receipt at {ev['results']}"})
            message(f"  no receipt at {ev['results']}: run with --write to create it")
            ok = False
            continue
        receipt = load_receipt(b, ev)
        result = comparison(ev, receipt, rows)
        if fresh is not None:
            if b.path(ev["shield_report"]).is_file():
                committed = shield_report.load(b, ev)
                if a.limit:
                    committed = shield_report.restrict(committed, seeds)
                sr = shield_report.compare_totals(ev, committed, fresh)
            else:
                sr = {"path": ev["shield_report"], "reproduced": False, "error": "missing"}
            result["shield_report"] = sr
            result["reproduced"] = result["reproduced"] and sr["reproduced"]
        if a.json:
            results.append({**result, "status": "reproduced" if result["reproduced"] else "different"})
        else:
            print(render_comparison(result, ev, receipt, rows))
            sr = result.get("shield_report")
            if sr and sr.get("error"):
                print(f"  no shield report at {sr['path']}: run with --write to create it")
            elif sr:
                print(shield_report.render(sr))
            print()
        ok &= result["reproduced"]
    return finish(0 if ok else 1)


def cmd_run(a) -> int:
    from graith.envs import check_spaces, make_env
    from graith.evaluate import check_seed_use, run_episode
    from graith.policies import load_policy
    from graith.scan import scan

    b = open_bundle(a.path)
    m = b.manifest
    high = [f for f in scan(b) if f.level == "high"]
    if high and not a.force:
        for f in high:
            print(f"blocked by scan: {f.check}: {f.message}", file=sys.stderr)
        print("refusing to run (graith scan reports high findings); --force overrides", file=sys.stderr)
        return 1
    env_id = a.env_id or m["target"]["env_ids"][0]
    warn = check_seed_use(b, a.seed)
    if warn:
        print(f"warning: {warn}", file=sys.stderr)
    env = make_env(b, env_id)
    check_spaces(b, env)
    policy = load_policy(b)
    saf = m["safety"]
    has_rules = bool(saf.get("rules") or saf.get("instance_rules"))
    shielded = has_rules and not a.no_shield
    if a.no_shield and saf.get("require_shield"):
        print("this skill requires its shield; --no-shield is refused", file=sys.stderr)
        return 1
    if shielded:
        if getattr(policy, "delegates", False):
            print("this policy delegates to the simulator's controller; the shield cannot judge it", file=sys.stderr)
            return 1
        from graith.shield import wrap

        env = wrap(b, env)
    ep = run_episode(env, policy, a.seed, a.max_steps)
    last = ep["infos"][-1]
    h = last.get("haud", {}) if isinstance(last.get("haud"), dict) else {}
    out = {"skill": b.name, "version": b.version, "env_id": env_id, "seed": a.seed, "shielded": shielded,
           "return": round(ep["return"], 6), "steps": ep["steps"], "decisions": ep["decisions"],
           "ended_by": ep["ended_by"]}
    if shielded:
        out.update(interventions=h.get("interventions", 0), shield_violations=h.get("violations", 0),
                   env_violations=h.get("env_violations", 0), rules=h.get("rules") or ep["infos"][0]
                   .get("haud", {}).get("rules"))
    for ev in b.evaluations():
        if ev["env_id"] == env_id:
            from graith.evaluate import episode_row

            out["metrics"] = {k: v for k, v in episode_row(ev, a.seed, ep).items() if k != "seed"}
            break
    if a.json:
        print(json.dumps(out, indent=1))
    else:
        for k, v in out.items():
            print(f"{k:18} {v}")
    return 0


def cmd_card(a) -> int:
    from graith.card import render
    from graith.scan import scan

    b = open_bundle(a.path)
    _out(render(b, [f for f in scan(b) if f.level != "info"]), a.output)
    return 0


def cmd_skill_md(a) -> int:
    from graith.lock import lock
    from graith.skillmd import render

    b = open_bundle(a.path)
    text = render(b)
    if a.write:
        b.path(b.manifest["skill_md"]).write_text(text, encoding="utf-8")
        lock(b.root)
        print(f"wrote {b.manifest['skill_md']} and re-locked [files]")
    else:
        print(text)
    return 0


def cmd_index(a) -> int:
    from graith.index import write

    jp, mp = write(a.folder, a.output)
    data = json.loads(jp.read_text())
    bad = [s["name"] for s in data["skills"] if not s["verified"]] + [e["path"] for e in data["errors"]]
    print(f"wrote {jp} and {mp} ({len(data['skills'])} skill(s))")
    if bad:
        print(f"these do not verify: {bad}")
        return 1
    return 0


def cmd_fingerprint(a) -> int:
    import importlib

    import gymnasium as gym

    from graith.envs import fingerprint

    for mod in a.import_ or []:
        importlib.import_module(mod)
    fp = fingerprint(gym.make(a.env_id))
    print("[target.spaces]")
    for k in ("observation", "action", "sha256"):
        print(f"{k} = {json.dumps(fp[k])}")
    return 0


def cmd_deps(a) -> int:
    b = open_bundle(a.path)
    seen = []
    for p in b.manifest["target"].get("provider", []):
        seen.append(p["source"])
    sh = b.manifest["safety"].get("shield")
    if sh and sh["source"] not in seen:
        seen.append(sh["source"])
    print("\n".join(seen))
    return 0


def cmd_keygen(a) -> int:
    from graith.sign import keygen

    k, p = keygen(a.prefix)
    print(f"private key {k} (keep it secret)\npublic key  {p}: {p.read_text().strip()}")
    return 0


def cmd_sign(a) -> int:
    from graith.sign import sign

    b = open_bundle(a.path)
    if b.archive:
        print("sign a bundle folder, then pack it")
        return 2
    print(f"wrote {sign(b, a.key)}")
    return 0


def cmd_export(a) -> int:
    from graith.tracking import ExportError, export

    b = open_bundle(a.path)
    if a.to == "mlflow":
        kw = {"tracking_uri": a.tracking_uri, "experiment": a.experiment or "graith", "run_name": a.run_name}
    else:
        kw = {"project": a.project, "entity": a.entity, "mode": a.mode, "directory": a.dir,
              "run_name": a.run_name}
    try:
        ids = export(b, a.to, eval_id=a.id, force=a.force, **kw)
    except ExportError as e:
        print(f"graith: {e}", file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps({"tracker": a.to, "runs": ids}))
    else:
        for i in ids:
            print(f"{a.to} run {i}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="graith", description=f"Robot skill bundles ({SPEC}).")
    p.add_argument("--version", action="version", version=f"graith {__version__} ({SPEC})")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("new", help="scaffold a skill bundle")
    s.add_argument("path")
    s.add_argument("--name")
    s.add_argument("--env-id", default="MyPackage/MyTask-v0")
    s.add_argument("--package", default="my-package")
    s.add_argument("--module", default="my_package")
    s.set_defaults(fn=cmd_new)

    s = sub.add_parser("lock", help="write the sha256 of every file into [files]")
    s.add_argument("path")
    s.set_defaults(fn=cmd_lock)

    s = sub.add_parser("pack", help="write a deterministic .graith archive")
    s.add_argument("path")
    s.add_argument("-o", "--output")
    s.add_argument("--force", action="store_true", help="pack even if verify fails")
    s.set_defaults(fn=cmd_pack)

    s = sub.add_parser("verify", help="check schema, hashes, rules, receipts, card and signatures")
    s.add_argument("paths", nargs="+")
    s.add_argument("--all", action="store_true", help="treat each path as a folder of bundles")
    s.add_argument("--pubkey", action="append", help="trusted public key (base64 or file); repeatable")
    s.add_argument("--require-signature", action="store_true")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_verify)

    s = sub.add_parser("scan", help="pre-run review: code execution, pickles, models, missing envelope")
    s.add_argument("path")
    s.add_argument("--fail-on", choices=["high", "review", "never"], default="high")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_scan)

    s = sub.add_parser("eval", help="re-run the declared evaluations and diff against the receipts")
    s.add_argument("path")
    s.add_argument("--id", help="only this evaluation")
    s.add_argument("--jobs", type=int, default=1)
    s.add_argument("--limit", type=int, help="only the first N seeds (a quick check)")
    s.add_argument("--write", action="store_true", help="write the receipt instead of comparing")
    s.add_argument("--with-external", action="store_true", help="also run evaluations that need an external resource")
    s.add_argument("--json", action="store_true", help="emit one JSON list of evaluation results")
    s.set_defaults(fn=cmd_eval)

    s = sub.add_parser("run", help="run one episode, behind the shield when the bundle has one")
    s.add_argument("path")
    s.add_argument("--env-id")
    s.add_argument("--seed", type=int, default=0)
    s.add_argument("--max-steps", type=int, default=100_000)
    s.add_argument("--no-shield", action="store_true", help="run without optional rules (refused if required)")
    s.add_argument("--force", action="store_true", help="run despite high scan findings")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_run)

    s = sub.add_parser("export", help="log the receipts to an experiment tracker (MLflow or W&B)")
    s.add_argument("path")
    s.add_argument("--to", required=True, choices=["mlflow", "wandb"])
    s.add_argument("--id", help="only this evaluation")
    s.add_argument("--run-name", help="run name (default: <skill>-<version>/<evaluation>)")
    s.add_argument("--force", action="store_true", help="export even if verify fails (tagged graith.verified=false)")
    s.add_argument("--json", action="store_true")
    g = s.add_argument_group("MLflow")
    g.add_argument("--tracking-uri", help="MLflow tracking URI (default: MLFLOW_TRACKING_URI or MLflow's default)")
    g.add_argument("--experiment", help="MLflow experiment name (default: graith)")
    g = s.add_argument_group("Weights & Biases")
    g.add_argument("--project", default="graith")
    g.add_argument("--entity")
    g.add_argument("--mode", choices=["offline", "online"], help="default: WANDB_MODE, else offline")
    g.add_argument("--dir", help="where W&B writes its run folder (default: ./wandb)")
    s.set_defaults(fn=cmd_export)

    s = sub.add_parser("card", help="render the skill card as markdown")
    s.add_argument("path")
    s.add_argument("-o", "--output")
    s.set_defaults(fn=cmd_card)

    s = sub.add_parser("skill-md", help="render SKILL.md (Agent Skills format) from the bundle")
    s.add_argument("path")
    s.add_argument("--write", action="store_true")
    s.set_defaults(fn=cmd_skill_md)

    s = sub.add_parser("index", help="build index.json, INDEX.md and cards/ for a folder of bundles")
    s.add_argument("folder")
    s.add_argument("-o", "--output")
    s.set_defaults(fn=cmd_index)

    s = sub.add_parser("fingerprint", help="print the [target.spaces] table for an environment ID")
    s.add_argument("env_id")
    s.add_argument("--import", dest="import_", action="append", help="module that registers the ID")
    s.set_defaults(fn=cmd_fingerprint)

    s = sub.add_parser("deps", help="print the pip requirements a bundle's target and shield need")
    s.add_argument("path")
    s.set_defaults(fn=cmd_deps)

    s = sub.add_parser("keygen", help="make an Ed25519 key pair for signing")
    s.add_argument("prefix")
    s.set_defaults(fn=cmd_keygen)

    s = sub.add_parser("sign", help="sign a bundle's manifest (and so its receipts)")
    s.add_argument("path")
    s.add_argument("--key", required=True)
    s.set_defaults(fn=cmd_sign)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.fn(args) or 0)
    except BundleError as e:
        if args.fn is cmd_eval and args.json:
            print(json.dumps([{"status": "error", "error": str(e)}]))
            return 2
        print(f"graith: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
