import datetime as dt
import json
import os
import urllib.request
from pathlib import Path

LOGIN = "nidhee21"
README = Path("README.md")
START = "<!-- LIFETIME-CONTRIBUTIONS:START -->"
END = "<!-- LIFETIME-CONTRIBUTIONS:END -->"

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

    if not README.exists():
        raise RuntimeError("README.md was not found.")
    content = README.read_text(encoding="utf-8")
    section = (
        f"{START}\n"
        "### 🌱 Lifetime Contributions\n"
        f"**{total:,}** contributions since account creation\n"
        f"<sub>Recalculated from the account creation date using GitHub's contribution calendar · Updated {now:%Y-%m-%d}.</sub>\n"
        f"{END}"
    )
    if START in content and END in content:
        before, remainder = content.split(START, 1)
        _, after = remainder.split(END, 1)
        updated = before + section + after
    else:
        anchor = "# 📊 GitHub Stats:"
        if anchor in content:
            updated = content.replace(anchor, section + "\n\n" + anchor, 1)
        else:
            updated = content.rstrip() + "\n\n" + section + "\n"
    if updated != content:
        README.write_text(updated, encoding="utf-8")
        print(f"Updated README with {total:,} lifetime contributions.")
    else:
        print(f"Lifetime total verified: {total:,}; README already current.")

if __name__ == "__main__":
    main()
