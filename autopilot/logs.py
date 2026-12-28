#!/usr/bin/env python3
"""Turn the data of my log repos into reports, issues and briefings. Runs every hour; what is there already is left alone.

Report     one pull request per log and finished day. A later run merges it when the tests pass.
Issue      one per event (a strong earthquake, a thunderstorm, a silent station...), closed when it is over.
Briefing   one discussion a day, from 05:00 UTC.
Each repo has a report.py and a watch.py that read its data and print what to say; they do not get the token.
"""
import datetime as dt, json, os, re, subprocess, sys, tempfile, time
from pathlib import Path

REPOS = ["lebanon-weather-log", "sky-and-ground-log"]
ME = "Kronbii"
NOW = dt.datetime.now(dt.timezone.utc)
KEY = "<!-- event: {} -->"


def run(*args, cwd=None, env=None):
    r = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(f"{' '.join(args[:3])}: {r.stderr.strip()[-250:]}")
    return r.stdout


def gh(*args):
    return run("gh", *args)


def ask(folder, *args):
    """What a script of the repo prints. It runs without the token."""
    return json.loads(run(sys.executable, *args, cwd=folder, env={k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN")}))


def say(repo, text):
    print(f"{NOW:%F %H:%M} {repo}: {text}", flush=True)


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


def merge(repo, p):
    """Merge a pull request. Main moves with every merge and every new reading, and GitHub then says to try again."""
    for left in range(3, -1, -1):
        try:
            return gh("pr", "merge", str(p["number"]), "-R", repo, "--merge", "--delete-branch", "--match-head-commit", p["headRefOid"])
        except RuntimeError:
            if not left:
                raise
            time.sleep(5)


def merge_reports(repo, folder):
    fields = "number,title,headRefName,headRefOid,createdAt,mergeable,statusCheckRollup,author,isCrossRepository"
    for p in pull_requests(repo, "--limit", "60", "--json", fields):
        # Only my own branches: anybody can open a pull request from a fork.
        if p["isCrossRepository"] or p["author"]["login"] != ME or not p["headRefName"].startswith("report/"):
            continue
        n, results = str(p["number"]), [c.get("conclusion") or c.get("state") for c in p["statusCheckRollup"]]
        passed = results and all(r == "SUCCESS" for r in results)
        if passed and p["mergeable"] != "CONFLICTING":
            try:
                merge(repo, p)
                say(repo, f"merged {p['title']}")
            except (RuntimeError, subprocess.TimeoutExpired) as e:
                print(f"::warning::{repo}: could not merge {p['title']}: {e}", flush=True)
        elif NOW - dt.datetime.fromisoformat(p["createdAt"].replace("Z", "+00:00")) > dt.timedelta(days=1):
            gh("pr", "close", n, "-R", repo, "--delete-branch", "--comment", "Closed automatically: it could not be merged within a day. A new one is opened if the day is still recent.")
            say(repo, f"closed {p['title']}")


def open_reports(repo, folder):
    git = lambda *a: run("git", *a, cwd=folder)
    git("fetch", "-q", "--depth", "1", "origin", "main")  # has the reports that were merged a moment ago
    branches = {line.split("refs/heads/")[1] for line in git("ls-remote", "--heads", "origin", "report/*").splitlines()}
    for back in (3, 2, 1):
        day = str(NOW.date() - dt.timedelta(days=back))
        if back == 1 and NOW.hour < 2:
            continue  # late readings
        for r in ask(folder, "report.py", day):
            branch = f"report/{r['log']}-{day}"
            if branch in branches or git("ls-tree", "--name-only", "origin/main", *r["files"]):
                continue
            git("switch", "-q", "-C", branch, "origin/main")
            git("add", *r["files"])
            git("commit", "-q", "-m", r["title"])
            git("push", "-q", "origin", branch)
            git("switch", "-q", "main")
            body = f"{r['body']}\n\nThe chart is in the changed files. Written from the data by `report.py`, and merged automatically when the tests pass."
            gh("pr", "create", "-R", repo, "--base", "main", "--head", branch, "--title", r["title"], "--body", body)
            say(repo, f"opened {r['title']}")


def issues(repo, folder):
    events = {e["key"]: e for e in ask(folder, "watch.py", "events")}
    known = {}  # found by the hidden key in their text, and only among mine; the label is for people
    for i in json.loads(gh("issue", "list", "-R", repo, "--author", ME, "--state", "all", "--limit", "300", "--json", "number,state,body,createdAt")):
        if m := re.search(KEY.format("(.+?)"), i["body"]):
            known[m[1]] = i
    fresh = [e for k, e in events.items() if k not in known and not e["over"]]
    if fresh and not known:
        gh("label", "create", "event", "-R", repo, "--force", "--color", "257DE0", "--description", "Opened and closed automatically from the data")
    for e in fresh[:5]:
        gh("issue", "create", "-R", repo, "--label", "event", "--title", e["title"], "--body", f"{e['body']}\n\nOpened automatically from the data in this repo; it is closed when it is over.\n{KEY.format(e['key'])}")
        say(repo, f"opened issue: {e['title']}")
    for key, i in known.items():
        e = events.get(key)
        old = NOW - dt.datetime.fromisoformat(i["createdAt"].replace("Z", "+00:00")) > dt.timedelta(days=4)
        if i["state"] == "OPEN" and (e["over"] if e else old):
            gh("issue", "close", str(i["number"]), "-R", repo, "--comment", e["ending"] if e else "Closed: this is older than the data the job looks at.")
            say(repo, f"closed issue {i['number']}: {key}")


def briefing(repo, folder):
    if NOW.hour < 5:
        return
    owner, name = repo.split("/")
    query = "query($o:String!,$n:String!){repository(owner:$o,name:$n){id discussionCategories(first:20){nodes{id slug}} discussions(first:10,orderBy:{field:CREATED_AT,direction:DESC}){nodes{title}}}}"
    r = json.loads(gh("api", "graphql", "-f", f"query={query}", "-f", f"o={owner}", "-f", f"n={name}"))["data"]["repository"]
    if any(d["title"].endswith(f"{NOW.day} {NOW:%B %Y}") for d in r["discussions"]["nodes"]):
        return
    b = ask(folder, "watch.py", "briefing")
    category = next((c["id"] for c in r["discussionCategories"]["nodes"] if c["slug"] == "announcements"), None)
    if not b["body"] or not category:
        return say(repo, "no briefing: no data, or discussions are off")
    make = "mutation($r:ID!,$c:ID!,$t:String!,$b:String!){createDiscussion(input:{repositoryId:$r,categoryId:$c,title:$t,body:$b}){discussion{url}}}"
    gh("api", "graphql", "-f", f"query={make}", "-f", f"r={r['id']}", "-f", f"c={category}", "-f", f"t={b['title']}", "-f", f"b={b['body']}\n\nWritten automatically from the data in this repo.")
    say(repo, f"opened discussion: {b['title']}")


def main():
    failed = 0
    for name in REPOS:
        repo = f"{ME}/{name}"
        with tempfile.TemporaryDirectory() as folder:
            try:
                run("git", "clone", "-q", "--depth", "1", "--no-single-branch", f"https://github.com/{repo}", folder)
                run("git", "config", "user.name", "kronbii", cwd=folder)
                run("git", "config", "user.email", "145912020+Kronbii@users.noreply.github.com", cwd=folder)
            except (RuntimeError, subprocess.TimeoutExpired) as e:
                print(f"::warning::{name}: {e}")
                failed += 1
                continue
            for part in (merge_reports, open_reports, issues, briefing):
                try:
                    part(repo, folder)
                except Exception as e:  # one part that fails must not stop the others
                    print(f"::warning::{name}, {part.__name__}: {str(e).splitlines()[0][:300] if str(e) else type(e).__name__}", flush=True)
                    failed += 1
    sys.exit(failed == 4 * len(REPOS))


if __name__ == "__main__":
    main()
