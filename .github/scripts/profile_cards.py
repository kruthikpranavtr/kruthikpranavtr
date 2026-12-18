#!/usr/bin/env python3
"""Generates two self-hosted profile cards from LIVE GitHub data (no third-party image service):

  dist/activity-graph.svg   daily contribution activity, last 60 days
  dist/trophies.svg         trophy cards computed from real account numbers

Run by .github/workflows/snake.yml with GITHUB_TOKEN. Only the standard library is used.
`python profile_cards.py --demo` renders sample data for a local look-and-feel check.
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

LOGIN = os.environ.get("PROFILE_LOGIN", "kruthikpranavtr")
OUT = os.environ.get("OUT_DIR", "dist")

BG, PANEL, BORDER = "#070707", "#0e0e0f", "#2b1608"
OR, OR2, OR3, RED = "#ff6a00", "#ff8c1a", "#ffb347", "#c4130f"
TXT, GREY, DIM = "#f2f2f2", "#9a9a9a", "#5a5a5a"
FONT = "'JetBrains Mono','Fira Code','SF Mono',Consolas,'DejaVu Sans Mono','Courier New',monospace"

QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes { stargazerCount }
    }
    contributionsCollection {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def fetch():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-cards"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if payload.get("errors") or not payload.get("data", {}).get("user"):
        sys.exit(f"GitHub API error: {payload.get('errors')}")
    return payload["data"]["user"]


def demo_data():
    import random
    random.seed(7)
    today = dt.date.today()
    days = [{"date": (today - dt.timedelta(days=i)).isoformat(), "contributionCount": random.choice([0, 0, 1, 2, 3, 5, 8, 12])}
            for i in range(370, -1, -1)]
    return {
        "createdAt": "2024-08-01T00:00:00Z",
        "followers": {"totalCount": 7},
        "pullRequests": {"totalCount": 12},
        "issues": {"totalCount": 3},
        "repositories": {"totalCount": 14, "nodes": [{"stargazerCount": 4}, {"stargazerCount": 2}]},
        "contributionsCollection": {
            "totalCommitContributions": 140,
            "contributionCalendar": {"totalContributions": sum(d["contributionCount"] for d in days),
                                     "weeks": [{"contributionDays": days}]},
        },
    }


def text(s, x, y, size, fill=TXT, weight="normal", anchor="start"):
    return (f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}">{escape(str(s))}</text>')


DEFS = f"""
<linearGradient id="line" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{OR}"/><stop offset="0.6" stop-color="{RED}"/><stop offset="1" stop-color="{RED}" stop-opacity="0"/></linearGradient>
<linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{OR}" stop-opacity="0.45"/><stop offset="1" stop-color="{RED}" stop-opacity="0"/></linearGradient>
<filter id="glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="3"/></filter>
"""


def wrap(w, h, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
            f'<title>{escape(title)}</title><defs>{DEFS}</defs>'
            f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="14" fill="{PANEL}" stroke="{BORDER}" stroke-width="2"/>'
            f'{body}<rect x="1" y="{h-5}" width="{w-2}" height="3" fill="url(#line)"/></svg>')


def activity_svg(user, days_shown=60):
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [d for wk in cal["weeks"] for d in wk["contributionDays"]]
    days.sort(key=lambda d: d["date"])
    today = dt.date.today().isoformat()
    days = [d for d in days if d["date"] <= today][-days_shown:]
    counts = [d["contributionCount"] for d in days]
    W, H = 1280, 360
    L, R, T, B = 70, 40, 80, 60
    pw, ph = W - L - R, H - T - B
    ymax = max(max(counts, default=0), 4)
    ymax = ((ymax + 3) // 4) * 4
    n = max(len(counts) - 1, 1)
    pts = [(L + pw * i / n, T + ph - ph * c / ymax) for i, c in enumerate(counts)]
    line = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(pts))
    area = f"{line} L{pts[-1][0]:.1f},{T+ph} L{pts[0][0]:.1f},{T+ph} Z" if pts else ""
    grid = ""
    for k in range(5):
        gy = T + ph - ph * k / 4
        grid += f'<line x1="{L}" y1="{gy:.1f}" x2="{W-R}" y2="{gy:.1f}" stroke="{OR}" stroke-opacity="0.10"/>'
        grid += text(round(ymax * k / 4), L - 12, gy + 5, 14, DIM, anchor="end")
    labels = ""
    for i in range(0, len(days), 10):
        d = dt.date.fromisoformat(days[i]["date"])
        labels += text(d.strftime("%b %d"), pts[i][0], H - 26, 14, DIM, anchor="middle")
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="#fff"/>' for (x, y), c in zip(pts, counts) if c)
    total = sum(counts)
    body = (
        f'<rect x="1" y="1" width="6" height="{H-2}" rx="3" fill="{OR}"/>'
        + text("$ git log --activity --days=%d" % days_shown, 32, 44, 18, OR, "bold")
        + text(f"{total} contributions", W - 40, 44, 18, TXT, "bold", "end")
        + grid
        + (f'<path d="{area}" fill="url(#area)"/>' if pts else "")
        + (f'<path d="{line}" fill="none" stroke="{OR}" stroke-width="5" opacity="0.55" filter="url(#glow)"/>'
           f'<path d="{line}" fill="none" stroke="{OR2}" stroke-width="2.5" stroke-linejoin="round"/>' if pts else "")
        + dots + labels
    )
    return wrap(W, H, body, f"Contribution activity of {LOGIN}, last {days_shown} days")


RANKS = ["-", "C", "B", "A", "AA", "S"]
RANK_COLORS = [DIM, "#b34700", "#e65c00", OR, OR2, OR3]
TROPHY = ["########", "#.####.#", "#.####.#", ".######.", "..####..", "...##...", "..####..", ".######."]


def trophies_svg(user):
    created = dt.datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))
    years = (dt.datetime.now(dt.timezone.utc) - created).days // 365
    stars = sum(n["stargazerCount"] for n in user["repositories"]["nodes"])
    items = [
        ("Stars", stars, [1, 10, 30, 100, 500]),
        ("Commits", user["contributionsCollection"]["totalCommitContributions"], [1, 100, 500, 1000, 2000]),
        ("Followers", user["followers"]["totalCount"], [1, 5, 20, 50, 100]),
        ("Issues", user["issues"]["totalCount"], [1, 5, 20, 50, 100]),
        ("Pull Requests", user["pullRequests"]["totalCount"], [1, 10, 30, 100, 300]),
        ("Repositories", user["repositories"]["totalCount"], [1, 5, 15, 30, 60]),
        ("Experience (yrs)", years, [1, 2, 3, 5, 8]),
    ]
    W, H = 1280, 200
    gap = 12
    cw = (W - 40 - gap * (len(items) - 1)) / len(items)
    body, x = "", 20
    for title, value, th in items:
        idx = sum(1 for t in th if value >= t)
        col = RANK_COLORS[idx]
        icon = ""
        for r, row in enumerate(TROPHY):
            for c, ch in enumerate(row):
                if ch == "#":
                    icon += f'<rect x="{x + cw/2 - 28 + c*7:.1f}" y="{26 + r*7}" width="5.6" height="5.6" fill="{col}"/>'
        body += (
            f'<rect x="{x:.1f}" y="16" width="{cw:.1f}" height="{H-36}" rx="10" fill="{BG}" stroke="{BORDER}" stroke-width="2"/>'
            f'<ellipse cx="{x + cw/2:.1f}" cy="52" rx="48" ry="30" fill="{col}" opacity="0.12" filter="url(#glow)"/>'
            + icon
            + text(RANKS[idx], x + cw / 2, 108, 24, col, "bold", "middle")
            + text(value, x + cw / 2, 140, 22, TXT, "bold", "middle")
            + text(title, x + cw / 2, 164, 14, GREY, anchor="middle")
        )
        x += cw + gap
    return wrap(W, H, body, f"GitHub trophies of {LOGIN}")


def main():
    user = demo_data() if "--demo" in sys.argv else fetch()
    os.makedirs(OUT, exist_ok=True)
    for name, content in (("activity-graph.svg", activity_svg(user)), ("trophies.svg", trophies_svg(user))):
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(content)
        print("wrote", os.path.join(OUT, name))


if __name__ == "__main__":
    main()
