"""Every check a PredictiveEcology branch requires from a reusable workflow here still exists.

A branch rule (a ruleset, or classic branch protection) names a required check as
`<caller job> / <job name>`. Rename a job here and that check never reports, so the
caller's pull requests wait on it forever (#110). This reads the required checks on the
default, main, master and development branches of every public, unarchived
PredictiveEcology repository, finds the caller job each one names, and fails if the
reusable workflow that job calls -- as written in this checkout -- has no job that could
report under that name.

A job name with `${{ }}` matches any value built from the string literals in it (a
`format()` placeholder matches anything); an expression with no literal matches anything.
Private repositories are skipped: a workflow's GITHUB_TOKEN cannot read them.

Run: GITHUB_TOKEN=... python3 tests/required-checks-test.py [WORKFLOW_DIR]   (needs PyYAML)
Without a token the API allows 60 requests an hour, too few for the whole organisation.
"""
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request

import yaml

ORG = "PredictiveEcology"
W = sys.argv[1] if len(sys.argv) > 1 else ".github/workflows"
PREFIX = ORG + "/actions/.github/workflows/"


def check(cond, what):
    if not cond:
        raise SystemExit("FAIL: " + what)
    print("ok:", what)


def name_pattern(name):
    """A regex for every check name a job `name:` can produce."""
    rx = ""
    for p in re.split(r"(\$\{\{.*?\}\})", str(name)):
        if not p.startswith("${{"):
            rx += re.escape(p)
            continue
        lits = re.findall(r"'((?:[^']|'')*)'", p)
        alts = [".+".join(re.escape(s) for s in re.split(r"\{\d+\}", lit.replace("''", "'")))
                for lit in lits]
        rx += "(?:" + "|".join(alts) + ")" if alts else ".+"
    return rx


def matches(name, check_name):
    return re.fullmatch(name_pattern(name), check_name) is not None


# The matching itself, offline. #99 named the job `${{ matrix.config.os }} (${{ matrix.config.r }})`,
# which can never report as `Test module`; #111 named it back.
OLD = "${{ matrix.config.os }} (${{ matrix.config.r }})"
NEW = ("${{ matrix.config.default && 'Test module' || "
       "format('Test module ({0}, {1})', matrix.config.os, matrix.config.r) }}")
check(matches("Test module", "Test module") and not matches("Test module", "Test modules"),
      "a literal job name matches only itself")
check(not matches(OLD, "Test module") and matches(OLD, "ubuntu-latest (release)"),
      "the #99 job name cannot report as `Test module`")
check(matches(NEW, "Test module") and matches(NEW, "Test module (windows-latest, release)")
      and not matches(NEW, "ubuntu-latest (release)"),
      "the #111 job name reports as `Test module` and `Test module (<os>, <r>)`")


def api(path):
    """GET a GitHub API path, every page of a list; None on 404."""
    url, out = "https://api.github.com/" + path, None
    while url:
        req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
        if os.environ.get("GITHUB_TOKEN"):
            req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
        try:
            with urllib.request.urlopen(req) as r:
                data = json.load(r)
                nxt = re.search(r'<([^>]+)>; rel="next"', r.headers.get("Link", ""))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise
        out = data if out is None else out + data
        url = nxt.group(1) if nxt else None
    return out


def on(doc):
    return doc.get("on", doc.get(True)) or {}  # PyYAML reads a bare `on:` key as True


# What each reusable workflow here can report, from this checkout.
reports = {}
for f in sorted(os.listdir(W)):
    if f.endswith((".yaml", ".yml")):
        with open(os.path.join(W, f)) as fh:
            doc = yaml.safe_load(fh)
        if isinstance(on(doc), dict) and "workflow_call" in on(doc):
            reports[f] = [j.get("name", jid) for jid, j in doc["jobs"].items()]
check("testthat-module.yaml" in reports, "the reusable workflows here are found")


def required(repo, branch):
    """The required check names on a branch, from rulesets and from branch protection."""
    ctx = set()
    for rule in api(f"repos/{ORG}/{repo}/rules/branches/{branch}") or []:
        if rule["type"] == "required_status_checks":
            ctx |= {c["context"] for c in rule["parameters"]["required_status_checks"]}
    b = api(f"repos/{ORG}/{repo}/branches/{branch}") or {}
    rsc = (b.get("protection") or {}).get("required_status_checks") or {}
    ctx |= set(rsc.get("contexts") or []) | {c["context"] for c in rsc.get("checks") or []}
    return ctx


def callers(repo, branch):
    """(caller job name, called workflow file) for each job calling a workflow here."""
    out = []
    for f in api(f"repos/{ORG}/{repo}/contents/.github/workflows?ref={branch}") or []:
        if not f["name"].endswith((".yaml", ".yml")):
            continue
        raw = base64.b64decode(api(f"repos/{ORG}/{repo}/contents/{f['path']}?ref={branch}")["content"])
        try:
            doc = yaml.safe_load(raw)
        except yaml.YAMLError:
            continue
        for jid, j in ((doc or {}).get("jobs") or {}).items():
            uses = (j or {}).get("uses", "")
            if uses.startswith(PREFIX):
                out.append((j.get("name", jid), uses[len(PREFIX):].split("@")[0]))
    return out


repos = [r for r in api(f"orgs/{ORG}/repos?per_page=100&type=public") if not r["archived"]]
broken, seen = [], 0
for r in repos:
    names = {b["name"] for b in api(f"repos/{ORG}/{r['name']}/branches?per_page=100") or []}
    for branch in sorted({r["default_branch"], "main", "master", "development"} & names):
        ctx = [c for c in required(r["name"], branch) if " / " in c]
        if not ctx:
            continue
        calls = callers(r["name"], branch)
        for c in ctx:
            left, right = c.split(" / ", 1)
            for caller, wf in calls:
                # A caller job with a matrix reports as `<name> (<values>) / ...`.
                if wf in reports and re.fullmatch(name_pattern(caller) + r"(?: \(.+\))?", left):
                    seen += 1
                    if not any(matches(n, right) for n in reports[wf]):
                        broken.append(f"{r['name']}@{branch} requires `{c}`, but {wf} has no "
                                      f"job that reports as `{right}`")

print(f"{len(repos)} public repositories; {seen} required checks come from workflows here")
for b in broken:
    print("FAIL:", b)
if broken:
    sys.exit(1)
print("ok: every required check from a workflow here still exists")
