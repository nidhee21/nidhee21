import datetime as dt
import json
import os
import urllib.request
from pathlib import Path

LOGIN = "nidhee21"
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
            "User-Agent": "nidhee21-lifetime-contributions",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read())
    if payload.get("errors"):
        raise RuntimeError(f"GitHub GraphQL errors: {payload['errors']}")
    return payload["data"]

def iso(value):
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")

def generate_contribution_card(total):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="720" height="210" viewBox="0 0 720 210" role="img" aria-labelledby="title desc">
<title id="title">Lifetime Contributions</title>
<desc id="desc">{total:,} lifetime GitHub contributions.</desc>
<rect x="1" y="1" width="718" height="208" rx="14" fill="#0d1117" stroke="#30363d"/>
<text x="360" y="55" text-anchor="middle" fill="#c9d1d9" font-family="Segoe UI, Arial, sans-serif" font-size="22" font-weight="600">Lifetime Contributions</text>
<text x="360" y="145" text-anchor="middle" fill="#58a6ff" font-family="Segoe UI, Arial, sans-serif" font-size="76" font-weight="700">{total:,}</text>
<text x="360" y="178" text-anchor="middle" fill="#8b949e" font-family="Segoe UI, Arial, sans-serif" font-size="16">contributions</text>
</svg>
'''
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(svg, encoding="utf-8")
    print(f"Generated lifetime contributions card: {total:,}.")

def main():
    profile = graphql(
        "query($login:String!){user(login:$login){createdAt}}",
        {"login": LOGIN},
    )["user"]
    created = dt.datetime.fromisoformat(profile["createdAt"].replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)

    query = """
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
            result = graphql(query, {"login": LOGIN, "from": iso(start), "to": iso(end)})
            count = result["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]
            if not isinstance(count, int) or count < 0:
                raise RuntimeError(f"Invalid contribution total for {year}: {count!r}")
            total += count
        year += 1

    if total < 0:
        raise RuntimeError("Lifetime contribution total failed validation.")

    generate_contribution_card(total)

if __name__ == "__main__":
    main()
