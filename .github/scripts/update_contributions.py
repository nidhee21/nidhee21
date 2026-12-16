import datetime as dt
import json
import os
import urllib.request
from pathlib import Path

LOGIN = "nidhee21"
FIRST_COMMIT_DATE = dt.date(2026, 1, 3)
OUTPUT = Path("assets/github-overview.svg")

def graphql(query, variables):
    token = os.environ["GH_TOKEN"]
    body = json.dumps({"query": query, "variables": variables}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "nidhee21-github-profile-stats",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read())
    if payload.get("errors"):
        raise RuntimeError(f"GitHub GraphQL errors: {payload['errors']}")
    return payload["data"]

def iso(value):
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")

def generate_contribution_card(total, repositories):
    since = FIRST_COMMIT_DATE.strftime("%b %-d, %Y")
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="360" height="144" viewBox="0 0 360 144" role="img" aria-labelledby="title desc">
<title id="title">GitHub profile statistics</title>
<desc id="desc">{total:,} total contributions and {repositories:,} public repositories since {since}.</desc>
<rect x="1" y="1" width="358" height="142" rx="12" fill="#0d1117" stroke="#30363d"/>
<line x1="180" y1="22" x2="180" y2="103" stroke="#30363d"/>
<text x="90" y="61" text-anchor="middle" fill="#58a6ff" font-family="Segoe UI, Arial, sans-serif" font-size="40" font-weight="700">{total:,}</text>
<text x="90" y="85" text-anchor="middle" fill="#e6edf3" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="600">Contributions</text>
<text x="270" y="61" text-anchor="middle" fill="#58a6ff" font-family="Segoe UI, Arial, sans-serif" font-size="40" font-weight="700">{repositories:,}</text>
<text x="270" y="85" text-anchor="middle" fill="#e6edf3" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="600">Public Repositories</text>
<text x="180" y="122" text-anchor="middle" fill="#8b949e" font-family="Segoe UI, Arial, sans-serif" font-size="11">Since {since}</text>
</svg>
'''
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(svg, encoding="utf-8")
    print(f"Generated profile stats card: {total:,} contributions, {repositories:,} public repositories.")

def main():
    profile_query = """
    query($login:String!) {
      user(login:$login) {
        createdAt
        repositories(ownerAffiliations: OWNER, privacy: PUBLIC, first: 1) {
          totalCount
        }
      }
    }
    """
    profile = graphql(profile_query, {"login": LOGIN})["user"]
    created = dt.datetime.fromisoformat(profile["createdAt"].replace("Z", "+00:00"))
    repository_count = profile["repositories"]["totalCount"]
    if not isinstance(repository_count, int) or repository_count < 0:
        raise RuntimeError(f"Invalid public repository count: {repository_count!r}")

    now = dt.datetime.now(dt.timezone.utc)
    contribution_query = """
    query($login:String!, $from:DateTime!, $to:DateTime!) {
      user(login:$login) {
        contributionsCollection(from:$from, to:$to) {
          contributionCalendar {
            totalContributions
          }
        }
      }
    }
    """
    total = 0
    year = created.year
    while year <= now.year:
        start = max(created, dt.datetime(year, 1, 1, tzinfo=dt.timezone.utc))
        end = min(now, dt.datetime(year + 1, 1, 1, tzinfo=dt.timezone.utc) - dt.timedelta(seconds=1))
        if start <= end:
            result = graphql(contribution_query, {"login": LOGIN, "from": iso(start), "to": iso(end)})
            count = result["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]
            if not isinstance(count, int) or count < 0:
                raise RuntimeError(f"Invalid contribution total for {year}: {count!r}")
            total += count
        year += 1

    generate_contribution_card(total, repository_count)

if __name__ == "__main__":
    main()
