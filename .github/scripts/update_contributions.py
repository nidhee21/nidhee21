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

def fetch_public_profile():
    request = urllib.request.Request(
        f"https://api.github.com/users/{LOGIN}",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "nidhee21-profile-stats",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        profile = json.loads(response.read())
    required = ("public_repos", "followers", "created_at")
    if any(key not in profile for key in required):
        raise RuntimeError("GitHub user API response is missing required profile fields.")
    return profile

def generate_stats_card(profile):
    created = dt.datetime.fromisoformat(profile["created_at"].replace("Z", "+00:00"))
    member_since = created.strftime("%b %Y")
    repos = int(profile["public_repos"])
    followers = int(profile["followers"])
    if repos < 0 or followers < 0:
        raise RuntimeError("GitHub profile statistics failed validation.")
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="720" height="190" viewBox="0 0 720 190" role="img" aria-labelledby="title desc">
<title id="title">Nidhee's GitHub profile statistics</title>
<desc id="desc">Public repositories, followers, and GitHub member since date. Generated automatically by GitHub Actions.</desc>
<rect width="718" height="188" x="1" y="1" rx="14" fill="#0d1117" stroke="#30363d"/>
<text x="28" y="42" fill="#f0f6fc" font-family="Segoe UI, Arial, sans-serif" font-size="20" font-weight="700">GitHub Overview</text>
<text x="28" y="65" fill="#8b949e" font-family="Segoe UI, Arial, sans-serif" font-size="12">Profile data · refreshed daily</text>
<line x1="28" y1="83" x2="692" y2="83" stroke="#30363d"/>
<g font-family="Segoe UI, Arial, sans-serif">
<text x="42" y="121" fill="#58a6ff" font-size="27" font-weight="700">{repos}</text>
<text x="42" y="145" fill="#c9d1d9" font-size="13">Public repositories</text>
<text x="278" y="121" fill="#3fb950" font-size="27" font-weight="700">{followers}</text>
<text x="278" y="145" fill="#c9d1d9" font-size="13">Followers</text>
<text x="514" y="121" fill="#d2a8ff" font-size="27" font-weight="700">{member_since}</text>
<text x="514" y="145" fill="#c9d1d9" font-size="13">Member since</text>
</g>
</svg>
'''
    output = Path("assets/github-overview.svg")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(svg, encoding="utf-8")
    print(f"Generated GitHub overview card: {repos} public repositories, {followers} followers, member since {member_since}.")

def main():
    profile = graphql(
        "query($login:String!){user(login:$login){createdAt}}",
        {"login": LOGIN},
    )["user"]
    created = dt.datetime.fromisoformat(profile["createdAt"].replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)
    public_profile = fetch_public_profile()
    generate_stats_card(public_profile)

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
