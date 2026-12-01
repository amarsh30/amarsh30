"""Render GitHub contribution activity as repository-hosted SVG cards."""

import json
import os
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen

USERNAME = os.environ.get('PROFILE_USERNAME', 'amarsh30')
ROOT = Path(__file__).resolve().parents[1]
QUERY = '''query Activity($login: String!) {
  user(login: $login) {
    contributionsCollection {
      startedAt
      endedAt
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalPullRequestReviewContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            contributionLevel
            date
            weekday
          }
        }
      }
    }
  }
}'''
COLORS = {
    'NONE': '#24364a', 'FIRST_QUARTILE': '#275780',
    'SECOND_QUARTILE': '#397fb2', 'THIRD_QUARTILE': '#69a5d5',
    'FOURTH_QUARTILE': '#a8c8eb',
}


def fetch_activity():
    token = os.environ.get('GITHUB_TOKEN')
    if not token:
        raise RuntimeError('GITHUB_TOKEN is required to read the GitHub contribution calendar.')
    payload = json.dumps({'query': QUERY, 'variables': {'login': USERNAME}}).encode()
    headers = {
        'Authorization': f'Bearer {token}', 'Content-Type': 'application/json',
        'Accept': 'application/vnd.github+json', 'User-Agent': 'github-profile-statistics',
    }
    with urlopen(Request('https://api.github.com/graphql', data=payload, headers=headers), timeout=30) as response:
        result = json.load(response)
    if result.get('errors'):
        raise RuntimeError('; '.join(error['message'] for error in result['errors']))
    return result['data']['user']['contributionsCollection']


def streaks(days):
    longest = run = 0
    for day in days:
        run = run + 1 if day['contributionCount'] else 0
        longest = max(longest, run)
    # A day without contributions does not end the current streak until that day ends.
    today = datetime.now(timezone.utc).date().isoformat()
    completed_days = days[:-1] if days and days[-1]['date'] == today and not days[-1]['contributionCount'] else days
    current = 0
    for day in reversed(completed_days):
        if not day['contributionCount']:
            break
        current += 1
    return current, longest


def card(title, body, height, description):
    updated = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="{height}" viewBox="0 0 880 {height}" role="img" aria-labelledby="title description">
<title id="title">{escape(title)} for {escape(USERNAME)}</title>
<desc id="description">{escape(description)}</desc>
<style>text{{font-family:Segoe UI,Arial,sans-serif}}.value{{font-size:25px;font-weight:700;fill:#edf4ff}}.label{{font-size:14px;fill:#bfd0e4}}</style>
<rect x="1" y="1" width="878" height="{height-2}" rx="18" fill="#192b41" stroke="#344b67"/>
<text x="28" y="39" fill="#a8c8eb" font-size="21" font-weight="700">{escape(title)}</text>
<text x="852" y="38" text-anchor="end" fill="#8daac9" font-size="14">@{escape(USERNAME)}</text>
{body}
<text x="28" y="{height-18}" fill="#8daac9" font-size="12">Past 12 months · Updated {updated} UTC</text>
</svg>'''


def generate():
    activity = fetch_activity()
    calendar = activity['contributionCalendar']
    days = [day for week in calendar['weeks'] for day in week['contributionDays']]
    current, longest = streaks(days)
    metrics = [
        ('Commit contributions', activity['totalCommitContributions']),
        ('Total contributions', calendar['totalContributions']),
        ('Active days', sum(day['contributionCount'] > 0 for day in days)),
        ('Current streak (days)', current),
        ('Longest streak (days)', longest),
        ('Pull requests', activity['totalPullRequestContributions']),
    ]
    cells = []
    for index, (label, value) in enumerate(metrics):
        x = 28 + (index % 3) * 285
        y = 95 + (index // 3) * 76
        cells.append(f'<text x="{x}" y="{y}" class="value">{value:,}</text>')
        cells.append(f'<text x="{x}" y="{y+23}" class="label">{escape(label)}</text>')
    summary = card('GitHub Coding Activity', ''.join(cells), 238,
                   'Commit contributions and overall contribution activity during the past 12 months.')
    graph = []
    for week_index, week in enumerate(calendar['weeks']):
        for day in week['contributionDays']:
            date = datetime.fromisoformat(day['date'])
            if date.day == 1 and week_index < len(calendar['weeks']) - 2:
                graph.append(f'<text x="{62 + week_index*15}" y="83" class="label">{date.strftime("%b")}</text>')
            x, y = 62 + week_index*15, 98 + day['weekday']*15
            count = day['contributionCount']
            graph.append(f'<rect x="{x}" y="{y}" width="11" height="11" rx="2" fill="{COLORS[day["contributionLevel"]]}"><title>{count} contributions on {day["date"]}</title></rect>')
    for weekday, label in [(1, 'Mon'), (3, 'Wed'), (5, 'Fri')]:
        graph.append(f'<text x="28" y="{107+weekday*15}" fill="#8daac9" font-size="11">{label}</text>')
    total = calendar['totalContributions']
    graph.append(f'<text x="28" y="61" fill="#bfd0e4" font-size="14">{total:,} contributions · Commits, pull requests, issues and reviews</text>')
    graph.append('<text x="688" y="222" fill="#8daac9" font-size="12">Less</text>')
    for index, color in enumerate(COLORS.values()):
        graph.append(f'<rect x="{723+index*15}" y="212" width="11" height="11" rx="2" fill="{color}"/>')
    graph.append('<text x="804" y="222" fill="#8daac9" font-size="12">More</text>')
    heatmap = card('Contribution Calendar', ''.join(graph), 267,
                   'Daily GitHub contributions during the past 12 months. This calendar includes commits, pull requests, issues and reviews.')
    assets = ROOT / 'assets'
    assets.mkdir(exist_ok=True)
    (assets / 'github-stats.svg').write_text(summary, encoding='utf-8')
    (assets / 'contribution-calendar.svg').write_text(heatmap, encoding='utf-8')
    print(f'Updated commit activity and contribution calendar for {USERNAME}.')


if __name__ == '__main__':
    generate()
