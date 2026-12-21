"""Update the guild's public boss progress. Credentials never enter the site."""
import argparse
import base64
import datetime as dt
import json
import os
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "dist/progression.json"
CACHE = ROOT / ".cache/wcl-progress.json"
GUILD_ID = 835152
ZONE_SLUGS = {3001: "onyxia", 3002: "hyjal", 3003: "barrow"}

def validate(data):
    if data.get("guildId") != GUILD_ID or not data.get("checkedAt"):
        raise ValueError("Invalid guild or timestamp in progress snapshot")
    raids = data.get("raids", [])
    if {r["zoneId"] for r in raids} != set(ZONE_SLUGS):
        raise ValueError("Progress snapshot must contain all three Forever raids")
    for raid in raids:
        encounters = raid["encounters"]
        if raid["slug"] != ZONE_SLUGS[raid["zoneId"]] or not encounters:
            raise ValueError("Invalid raid definition")
        ids = [e["id"] for e in encounters]
        if len(set(ids)) != len(ids) or any(type(e["killed"]) is not bool for e in encounters):
            raise ValueError("Invalid encounter states")
    return data

def previous_snapshot():
    for path in (CACHE, SEED):
        if path.exists():
            try:
                return validate(json.loads(path.read_text()))
            except (ValueError, KeyError, TypeError):
                continue
    raise ValueError("No valid previous progress snapshot")

def read_json(request):
    try:
        with urllib.request.urlopen(request, timeout=40) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        # Never echo HTTP response bodies or credentials.
        raise RuntimeError("Warcraft Logs returned HTTP " + str(error.code)) from None

def fetch_reports():
    client_id = os.environ.get("WCL_CLIENT_ID", "")
    secret = os.environ.get("WCL_CLIENT_SECRET", "")
    if not client_id or not secret:
        raise RuntimeError("WCL repository secrets are missing")
    auth = base64.b64encode((client_id + ":" + secret).encode()).decode()
    token = read_json(urllib.request.Request(
        "https://www.warcraftlogs.com/oauth/token",
        data=b"grant_type=client_credentials",
        headers={"Authorization": "Basic " + auth,
                 "Content-Type": "application/x-www-form-urlencoded",
                 "Accept": "application/json"})).get("access_token")
    if not token:
        raise RuntimeError("Warcraft Logs did not return an access token")
    reports = []
    for page in range(1, 21):
        query = """query GuildProgress($page:Int!) {
          guildData { guild(id:835152) { id name } }
          reportData { reports(guildID:835152,limit:50,page:$page) {
            data { code visibility zone { id name encounters { id name } }
                   fights { encounterID kill } }
            has_more_pages
          } }
        }"""
        response = read_json(urllib.request.Request(
            "https://www.warcraftlogs.com/api/v2/client",
            data=json.dumps({"query": query, "variables": {"page": page}}).encode(),
            headers={"Authorization": "Bearer " + token,
                     "Content-Type": "application/json", "Accept": "application/json"}))
        if response.get("errors") or not response.get("data"):
            raise RuntimeError("Warcraft Logs rejected the progress query")
        data = response["data"]
        guild = data["guildData"]["guild"]
        if not guild or guild["id"] != GUILD_ID or guild["name"] != "Golden Company":
            raise RuntimeError("Unexpected guild returned by Warcraft Logs")
        batch = data["reportData"]["reports"]
        if batch is None:
            raise RuntimeError("Guild reports were unavailable")
        reports.extend(r for r in batch["data"] if r.get("visibility") == "public")
        if not batch["has_more_pages"]:
            return reports
    raise RuntimeError("Report page limit reached; keeping previous progress")

def aggregate(reports, previous):
    result = json.loads(json.dumps(previous))
    if not reports:
        raise RuntimeError("No public guild reports returned")
    by_zone = {r["zoneId"]: r for r in result["raids"]}
    known_kills = {e["id"] for r in result["raids"] for e in r["encounters"] if e["killed"]}
    # A report can contain multiple raids. Match kills by encounter ID, not report.zone.
    known_kills.update(f["encounterID"] for r in reports for f in (r.get("fights") or [])
                       if f.get("kill") is True and f.get("encounterID", 0) > 0)
    for report in reports:
        zone = report.get("zone") or {}
        if zone.get("id") in by_zone and zone.get("encounters"):
            raid = by_zone[zone["id"]]
            raid["encounters"] = [dict(e, killed=e["id"] in known_kills)
                                  for e in zone["encounters"]]
    for raid in result["raids"]:
        for encounter in raid["encounters"]:
            encounter["killed"] = encounter["id"] in known_kills
    result["checkedAt"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    return validate(result)

def render(data, html):
    validate(data)
    for raid in data["raids"]:
        killed = sum(e["killed"] for e in raid["encounters"])
        total = len(raid["encounters"])
        pattern = r'(<article class="raid-card ' + re.escape(raid["slug"]) + r'">)(.*?)(</article>)'
        def card(match):
            body = match[2]
            body = re.sub(r'<strong>\d+<span>/\d+</span></strong>',
                          f'<strong>{killed}<span>/{total}</span></strong>', body, count=1)
            body = re.sub(r'aria-label="\d+ of \d+ bosses defeated"',
                          f'aria-label="{killed} of {total} bosses defeated"', body, count=1)
            body = re.sub(r'style="width:[\d.]+%"',
                          f'style="width:{100*killed/total:.2f}%"', body, count=1)
            if killed == total:
                body = re.sub(r'<p class="raid-status[^"]*">[^<]*</p>',
                              '<p class="raid-status cleared">CLEARED</p>', body, count=1)
            return match[1] + body + match[3]
        html, count = re.subn(pattern, card, html, flags=re.S)
        if count != 1:
            raise ValueError("Expected exactly one card for " + raid["slug"])
    timestamp = dt.datetime.fromisoformat(data["checkedAt"].replace("Z", "+00:00"))
    stamp = timestamp.astimezone(dt.timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    note = '<p class="small-note progress-note">Updated from Warcraft Logs · ' + stamp + '.</p>'
    html, count = re.subn(r'<p class="small-note progress-note">.*?</p>', note, html, flags=re.S)
    if count != 1:
        raise ValueError("Progress status note missing")
    return html

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--render-only", action="store_true")
    args = parser.parse_args()
    previous = previous_snapshot()
    if args.render_only:
        updated = previous
    else:
        updated = aggregate(fetch_reports(), previous)
    html_path = ROOT / "dist/index.html"
    html = render(updated, html_path.read_text())
    serialized = json.dumps(updated, indent=2, ensure_ascii=False) + "\n"
    SEED.write_text(serialized)
    html_path.write_text(html)
    if not args.render_only:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(serialized)
    for raid in updated["raids"]:
        print(raid["name"] + ": " + str(sum(e["killed"] for e in raid["encounters"])) +
              "/" + str(len(raid["encounters"])))
    print("Progress snapshot: " + updated["checkedAt"])

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("::warning::Progress sync failed; retaining previous snapshot. " + str(error))
        sys.exit(1)
