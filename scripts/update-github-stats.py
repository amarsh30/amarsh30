"""Generate a repository-hosted card using public GitHub data only."""

import json
import os
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

USERNAME = os.environ.get('PROFILE_USERNAME', 'amarsh30')
ROOT = Path(__file__).resolve().parents[1]


def github(path):
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'github-profile-statistics'}
    token = os.environ.get('GITHUB_TOKEN')
    if token:
        headers['Authorization'] = f'Bearer {token}'
    with urlopen(Request(f'https://api.github.com{path}', headers=headers), timeout=30) as response:
        return json.load(response)


def generate():
    user = github(f'/users/{USERNAME}')
    repositories = []
    page = 1
    while True:
        batch = github(f'/users/{USERNAME}/repos?type=owner&per_page=100&page={page}')
        repositories.extend(repo for repo in batch if not repo['private'])
        if len(batch) < 100:
            break
        page += 1

    def public_count(kind):
        query = urlencode({'q': f'author:{USERNAME} type:{kind} is:public', 'per_page': 1})
        return github(f'/search/issues?{query}')['total_count']

    original_repositories = [repo for repo in repositories if not repo['fork']]
    metrics = [
        ('Public repositories', len(repositories)),
        ('Stars received', sum(repo['stargazers_count'] for repo in original_repositories)),
        ('Followers', user['followers']),
        ('Forks received', sum(repo['forks_count'] for repo in original_repositories)),
        ('Public pull requests', public_count('pr')),
        ('Public issues', public_count('issue')),
    ]
    cells = []
    for index, (label, value) in enumerate(metrics):
        x = 28 + (index % 2) * 300
        y = 100 + (index // 2) * 64
        cells.append(f'<text x="{x}" y="{y}" class="value">{value:,}</text>')
        cells.append(f'<text x="{x + 80}" y="{y - 1}" class="label">{escape(label)}</text>')
    updated = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="640" height="288" viewBox="0 0 640 288" role="img" aria-labelledby="title description">
<title id="title">GitHub Stats for {escape(USERNAME)}</title>
<desc id="description">Public GitHub statistics, updated {updated}. Private repositories are excluded.</desc>
<style>text{{font-family:Segoe UI,Arial,sans-serif}}.value{{font-size:25px;font-weight:700;fill:#edf4ff}}.label{{font-size:14px;fill:#bfd0e4}}</style>
<rect x="1" y="1" width="638" height="286" rx="18" fill="#192b41" stroke="#344b67"/>
<text x="28" y="40" fill="#a8c8eb" font-size="21" font-weight="700">GitHub Stats</text>
<text x="612" y="39" text-anchor="end" fill="#8daac9" font-size="14">@{escape(USERNAME)}</text>
<path d="M28 59H612" stroke="#344b67"/>
{''.join(cells)}
<text x="28" y="266" fill="#8daac9" font-size="12">Public activity only · Updated {updated} UTC</text>
</svg>'''
    target = ROOT / 'assets' / 'github-stats.svg'
    target.parent.mkdir(exist_ok=True)
    target.write_text(svg, encoding='utf-8')
    print(f'Updated public GitHub statistics for {USERNAME}.')


if __name__ == '__main__':
    generate()
