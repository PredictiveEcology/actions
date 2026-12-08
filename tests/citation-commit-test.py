"""citation.yaml's commit step lands CITATION.cff when the branch moved after the run started.

Run: python3 tests/citation-commit-test.py [WORKFLOW]   (needs PyYAML and git; no network)

The `Commit results` step runs as written, in a shallow clone like the one actions/checkout
makes, against a local bare repository standing in for GitHub, as in render-commit-test.py.
WORKFLOW defaults to .github/workflows/citation.yaml; give an older copy of the file to see
a case fail.
"""
import atexit
import os
import shutil
import subprocess
import sys
import tempfile

import yaml

WF = sys.argv[1] if len(sys.argv) > 1 else ".github/workflows/citation.yaml"
BRANCH = "main"
REPO = "owner/repo"


def check(cond, what):
    if not cond:
        raise SystemExit("FAIL: " + what)
    print("ok:", what)


with open(WF) as f:
    job = yaml.safe_load(f)["jobs"]["commit"]
step = next(s for s in job["steps"] if s.get("name") == "Commit results")
download = next(s for s in job["steps"]
                if str(s.get("uses", "")).startswith("actions/download-artifact"))
check(set(step.get("env", {})) <= {"GH_TOKEN"} and "${{" not in step["run"],
      "the step needs only the inputs this test supplies")
cond = job.get("if", "")
check("github.ref_type == 'branch'" in cond and "pull_request" in cond,
      "the commit job runs only on a branch, and not for a pull request")

T = tempfile.mkdtemp()
atexit.register(shutil.rmtree, T, True)
remote = os.path.join(T, "github", REPO + ".git")
seed = os.path.join(T, "seed")
with open(os.path.join(T, ".gitconfig"), "w") as f:
    f.write('[url "file://%s/github/"]\n' % T
            + "\tinsteadOf = https://x-access-token:token@github.com/\n")
ENV = {"PATH": os.environ["PATH"], "HOME": T, "GIT_CONFIG_NOSYSTEM": "1",
       "GIT_ALLOW_PROTOCOL": "file", "GIT_TERMINAL_PROMPT": "0"}


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@example.com"]
                          + list(args), cwd=cwd, env=ENV, check=True, capture_output=True,
                          text=True).stdout


def push(files, message):
    """Commit `files` ({path: text}) on the branch tip in the seed clone and push them."""
    if git(remote, "branch", "--list", BRANCH).strip():
        git(seed, "fetch", "-q", "file://" + remote, BRANCH)
        git(seed, "reset", "-q", "--hard", "FETCH_HEAD")
    for path, text in files.items():
        with open(os.path.join(seed, path), "w") as f:
            f.write(text)
        git(seed, "add", path)
    git(seed, "commit", "-q", "-m", message)
    git(seed, "push", "-q", "file://" + remote, "HEAD:" + BRANCH)


def checkout(name):
    """The branch as it is now, shallow, as actions/checkout leaves it for a push run."""
    git(T, "clone", "-q", "--depth=1", "--branch", BRANCH, "file://" + remote, name)
    return os.path.join(T, name)


def run_step(clone, cff):
    """Put `cff` where download-artifact puts it, then run the step in `clone`."""
    temp = tempfile.mkdtemp(dir=T)
    path = download["with"].get("path", ".").replace("${{ runner.temp }}", temp)
    if "${{" in path:
        raise SystemExit("FAIL: cannot resolve the download path " + path)
    dest = os.path.join(clone, path)
    os.makedirs(dest, exist_ok=True)
    with open(os.path.join(dest, "CITATION.cff"), "w") as f:
        f.write(cff)
    with open(os.path.join(temp, "step.sh"), "w") as f:
        f.write(step["run"])
    env = dict(ENV, GH_TOKEN="token", GITHUB_REPOSITORY=REPO, GITHUB_REF_NAME=BRANCH,
               RUNNER_TEMP=temp)
    r = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail",
                        os.path.join(temp, "step.sh")], cwd=clone, env=env,
                       capture_output=True, text=True)
    if r.returncode:
        print(r.stdout + r.stderr)
    return r.returncode == 0


def on_branch(files):
    try:
        return all(git(remote, "show", "%s:%s" % (BRANCH, p)) == t for p, t in files.items())
    except subprocess.CalledProcessError:
        return False


os.makedirs(remote)
git(remote, "init", "-q", "--bare", "-b", BRANCH)
git(T, "init", "-q", "-b", BRANCH, seed)
push({"DESCRIPTION": "Version: 1.0.0\n", "CITATION.cff": "version: 1.0.0\n"}, "Release 1.0.0")

# 1. DESCRIPTION changes, the run starts, and another commit lands before its push.
push({"DESCRIPTION": "Version: 1.0.1\n"}, "Bump the version")
run = checkout("bump-run")
push({"NEWS.md": "Something else.\n"}, "Merge pull request #2")
check(run_step(run, "version: 1.0.1\n")
      and on_branch({"CITATION.cff": "version: 1.0.1\n", "NEWS.md": "Something else.\n"}),
      "a branch that moved during the run still gets the new CITATION.cff, on top")

# 2. A push rejected once is tried again on a fresh fetch.
hook = os.path.join(remote, "hooks", "pre-receive")
with open(hook, "w") as f:
    f.write("#!/bin/sh\n[ -e once ] && exit 0\ntouch once\n"
            "echo 'test: rejected once' >&2\nexit 1\n")
os.chmod(hook, 0o755)
check(run_step(checkout("retry-run"), "version: 1.0.2\n")
      and on_branch({"CITATION.cff": "version: 1.0.2\n"}),
      "a rejected push is tried again and lands")
os.remove(hook)

# 3. Nothing changed: no commit, and the step succeeds.
tip = git(remote, "rev-parse", BRANCH)
check(run_step(checkout("same-run"), "version: 1.0.2\n") and git(remote, "rev-parse", BRANCH) == tip,
      "an unchanged CITATION.cff makes no commit")
