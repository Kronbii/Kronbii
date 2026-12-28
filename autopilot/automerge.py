#!/usr/bin/env python3
"""Look after the Dependabot PRs of Kronbii's public repos, so that none needs a person. Try it with --dry-run.

Merge   approve and merge one PR per repo and run, when it has a build or test check, every check passes and there is no conflict. New
        releases must have had some days to be found bad: the repos' Dependabot config holds them back for 7 days
        ("cooldown"); a PR from before that, or from a repo without it, has to be 3 days old.
Retry   failed checks once, and a conflict that Dependabot has not solved by itself.
Close   what still cannot be merged after 3 days, and major updates after 1 day. Dependabot offers the next version.
Only PRs opened by Dependabot are touched.
"""
import datetime as dt, json, re, subprocess, sys, time

DRY = "--dry-run" in sys.argv
NOW = dt.datetime.now(dt.timezone.utc)
DAY = dt.timedelta(days=1)
NOT_A_BUILD = {".github/dependabot.yml", ".github/dependabot.yaml", "Vercel Preview Comments"}
FIELDS = "number,title,url,createdAt,headRefName,mergeable,statusCheckRollup,headRefOid,comments,latestReviews"
RECREATE = "@dependabot recreate"


def gh(*args):
    r = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[-200:])
    return r.stdout


def when(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def cooldown_since(repo):
    """When this repo's config got its cooldown, or None. PRs opened before that have not waited."""
    for path in (".github/dependabot.yml", ".github/dependabot.yaml"):
        r = subprocess.run(["gh", "api", f"repos/Kronbii/{repo}/contents/{path}", "-H", "Accept: application/vnd.github.raw"],
                           capture_output=True, text=True, timeout=60)
        if r.returncode == 0 and "cooldown:" in r.stdout:
            return when(json.loads(gh("api", f"repos/Kronbii/{repo}/commits?path={path}&per_page=1"))[0]["commit"]["committer"]["date"])
    return None


def decide(p, since):
    """(action, reason) for one PR; action is merge, wait, rerun, recreate or close."""
    age = NOW - when(p["createdAt"])
    checks = {(c.get("name") or c.get("context")): c for c in p["statusCheckRollup"]}
    result = {k: (c.get("conclusion") or c.get("state") or "RUNNING") for k, c in checks.items()}
    bad = [k for k, v in result.items() if v in ("FAILURE", "ERROR", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE")]
    going = [k for k, v in result.items() if v not in ("SUCCESS", "SKIPPED", "NEUTRAL") and k not in bad]
    late = "close" if age > 3 * DAY else "wait"
    m = re.search(r"from v?(\d+)\S* to v?(\d+)", p["title"])
    if m and m[1] != m[2] and not p["headRefName"].startswith("dependabot/github_actions/"):
        return ("close" if age > DAY else "wait"), "a major update, which can need code changes"
    if p["mergeable"] == "CONFLICTING":
        asked = [when(c["createdAt"]) for c in p["comments"] if c["body"].strip() == RECREATE]
        if asked:
            return ("close" if NOW - max(asked) > DAY else "wait"), "it conflicts with the main branch"
        return ("recreate" if age > DAY else "wait"), "it conflicts with the main branch"
    if bad:
        runs = {re.search(r"/actions/runs/(\d+)", checks[k].get("detailsUrl") or "") for k in bad} - {None}
        return ("rerun" if runs else late), f"these checks fail: {', '.join(bad)}"
    if going:
        return late, f"these checks do not finish: {', '.join(going)}"
    if not set(checks) - NOT_A_BUILD:
        return late, "there is no build or test check"
    if p["mergeable"] != "MERGEABLE":
        return "wait", "GitHub is still working out if it can be merged"
    if age < 3 * DAY and not (since and when(p["createdAt"]) > since):
        return "wait", "younger than 3 days"
    return "merge", "all checks pass"


def rerun(repo, p):
    """Start the failed runs again; False when each of them has had its second try."""
    ids = {m[1] for c in p["statusCheckRollup"] if (m := re.search(r"/actions/runs/(\d+)", c.get("detailsUrl") or ""))
           and c.get("conclusion") not in ("SUCCESS", "SKIPPED", "NEUTRAL")}
    first = [i for i in ids if json.loads(gh("api", f"repos/{repo}/actions/runs/{i}"))["run_attempt"] == 1]
    if not DRY:
        for i in first:
            gh("api", "-X", "POST", f"repos/{repo}/actions/runs/{i}/rerun-failed-jobs")
    return bool(first)


def approve(repo, p):
    """A review that says what the decision rests on. The merge does not depend on it."""
    if any(r["author"]["login"] == "Kronbii" and r["state"] == "APPROVED" for r in p["latestReviews"]):
        return
    checks = sorted({(c.get("name") or c.get("context")) for c in p["statusCheckRollup"]} - NOT_A_BUILD)
    action = p["headRefName"].startswith("dependabot/github_actions/")
    body = (f"Approved automatically by my merge rules: {'an update of a GitHub action' if action else 'not a major update'}, no conflict, and "
            f"{'this check passes' if len(checks) == 1 else f'these {len(checks)} checks pass'}: {', '.join(checks)}.")
    try:
        gh("pr", "review", str(p["number"]), "-R", repo, "--approve", "--body", body)
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        print(f"{NOW:%F %H:%M} {p['url']} no review: {e}", flush=True)


def pull_requests(repo, *args):
    """The open pull requests, once GitHub knows which of them conflict.

    It only works that out when somebody asks, and forgets it whenever the main branch changes, so the first answer is
    often UNKNOWN. Asking again a few seconds later gets the real one.
    """
    for left in range(5, -1, -1):
        found = json.loads(gh("pr", "list", "-R", repo, *args))
        if not left or all(p["mergeable"] != "UNKNOWN" for p in found):
            return found
        time.sleep(5)


def look_after(name):
    repo, merged = f"Kronbii/{name}", False
    since = cooldown_since(name)
    for p in pull_requests(repo, "--author", "app/dependabot", "--limit", "50", "--json", FIELDS):
        n = str(p["number"])
        try:
            action, reason = decide(p, since)
            if action == "rerun" and not rerun(repo, p):
                action = "close" if NOW - when(p["createdAt"]) > 3 * DAY else "wait"
            if action == "merge" and merged:
                action, reason = "wait", "one merge per repo and run"
            print(f"{NOW:%F %H:%M} {p['url']} {action}: {reason}", flush=True)
            if action == "merge":
                merged = True
                if not DRY:
                    approve(repo, p)
                    gh("pr", "merge", n, "-R", repo, "--merge", "--match-head-commit", p["headRefOid"])
            elif action == "recreate" and not DRY:
                gh("pr", "comment", n, "-R", repo, "--body", RECREATE)
            elif action == "close" and not DRY:
                gh("pr", "close", n, "-R", repo, "--delete-branch", "--comment", f"Closed automatically: {reason}. The next version gets its own PR.")
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            print(f"{NOW:%F %H:%M} {p['url']} error, tried again next time: {e}", flush=True)


def main():
    public = {r["name"] for r in json.loads(gh("repo", "list", "Kronbii", "--visibility", "public", "--source", "--no-archived", "--limit", "300", "--json", "name"))}
    prs = json.loads(gh("search", "prs", "--owner", "Kronbii", "--author", "app/dependabot", "--state", "open", "--limit", "200", "--json", "repository"))
    for name in sorted({p["repository"]["name"] for p in prs} & public):
        try:
            look_after(name)
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            print(f"{NOW:%F %H:%M} {name}: error, tried again next time: {e}", flush=True)


if __name__ == "__main__":
    main()
