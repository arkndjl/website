"""Let GitHub Actions runners GET the team ratings files on arkndjl.net past Cloudflare's challenge.

TEMPORARY (Noah, Nov 30 2026): TLS Fantasy's daily job pulls /data/teams/*.json from a GitHub runner, and since Nov 13 the
zone's challenge has refused its first request (runners sit in Azure and AWS ranges). The private TLS feed launches Dec 31;
after UNTIL this script takes the rule and the list down again and does nothing else, so delete it and its step then.

Two pieces, both kept by this script (site-stats.yml, every 6 hours, so the list follows GitHub's changes):
  1. an account IP list `github_actions` = api.github.com/meta "actions", collapsed (IPv6 widened to /64, Cloudflare's limit);
  2. one zone WAF custom rule (ref RULE_REF), first in the custom phase: skip the rest of the custom rules, the managed
     rules, rate limits, Browser Integrity Check and Security Level when the source is in the list AND the method is GET
     AND the path starts with one of PATHS. Everything else keeps every protection.

Token: CLOUDFLARE_WAF_TOKEN (else CLOUDFLARE_API_TOKEN) with Account > Account Filter Lists > Edit, Zone > Zone WAF > Edit and
Zone > Zone > Read on arkndjl.net. Without those it prints what is missing and exits 0 (the stats job carries on).
Bot Fight Mode on the Free plan cannot be skipped by any rule; if the probe still gets "cf-mitigated: challenge" with the
rule in place, Bot Fight Mode is the cause (README "Runner exception").

  python3 scripts/gh_runner_allow.py          sync (list + rule)
  python3 scripts/gh_runner_allow.py --dry    print what it would send
  python3 scripts/gh_runner_allow.py --test   offline checks
"""
import datetime as dt, ipaddress, json, os, sys, time, urllib.error, urllib.request

ZONE = "arkndjl.net"
LIST = "github_actions"
RULE_REF = "tls_ratings_gh_runners"
PATHS = ["/data/teams/"]            # the ARK team ratings files TLS reads; GET only
UNTIL = dt.date(2027, 1, 1)          # private feed launches Dec 31 2026
API = "https://api.cloudflare.com/client/v4/"


def expression(paths=PATHS, name=LIST):
    p = " or ".join(f'starts_with(http.request.uri.path, "{x}")' for x in paths)
    return f'(ip.src in ${name} and http.request.method eq "GET" and ({p}))'


def rule():
    return {
        "ref": RULE_REF,
        "description": "TEMPORARY until Dec 31 2026 (TLS private feed): GitHub Actions runners may GET the team ratings files",
        "expression": expression(),
        "action": "skip",
        "action_parameters": {
            "ruleset": "current",
            "phases": ["http_ratelimit", "http_request_firewall_managed"],
            "products": ["bic", "hot", "securityLevel", "uaBlock", "zoneLockdown"],
        },
        "logging": {"enabled": True},
        "enabled": True,
    }


def collapse(cidrs):
    """GitHub's ranges as Cloudflare list items: valid networks, IPv6 no longer than /64, collapsed, IPv4 first."""
    v4, v6 = [], []
    for c in cidrs:
        n = ipaddress.ip_network(c.strip(), strict=False)
        if n.version == 6:
            v6.append(n.supernet(new_prefix=64) if n.prefixlen > 64 else n)
        else:
            v4.append(n)
    return [str(n) for n in ipaddress.collapse_addresses(v4)] + [str(n) for n in ipaddress.collapse_addresses(v6)]


def github_actions_ranges():
    h = {"Accept": "application/vnd.github+json", "User-Agent": "arkndjl-runner-allow"}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request("https://api.github.com/meta", headers=h), timeout=30) as r:
        return json.load(r)["actions"]


class Denied(Exception):
    pass


def cf(tok, method, path, body=None):
    req = urllib.request.Request(API + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        txt = e.read().decode(errors="replace")[:400]
        if e.code in (401, 403):
            raise Denied(f"{method} {path.split('?')[0]}: {e.code} {txt}")
        if e.code == 404:
            return None
        raise RuntimeError(f"{method} {path}: {e.code} {txt}")


def find_list(tok, acc):
    for x in cf(tok, "GET", f"accounts/{acc}/rules/lists")["result"]:
        if x["name"] == LIST:
            return x
    return None


def wait_op(tok, acc, op):
    for _ in range(60):
        r = cf(tok, "GET", f"accounts/{acc}/rules/lists/bulk_operations/{op}")["result"]
        if r["status"] == "completed":
            return
        if r["status"] == "failed":
            raise RuntimeError("list update failed: " + str(r.get("error")))
        time.sleep(2)
    raise RuntimeError("list update still pending after 2 minutes")


def custom_entry(tok, zid):
    r = cf(tok, "GET", f"zones/{zid}/rulesets/phases/http_request_firewall_custom/entrypoint")
    return r["result"] if r else None


def sync(tok, dry=False):
    z = cf(tok, "GET", "zones?name=" + ZONE)["result"][0]
    zid, acc = z["id"], z["account"]["id"]
    entry = custom_entry(tok, zid)
    mine = [x for x in (entry or {}).get("rules", []) if x.get("ref") == RULE_REF]
    lst = find_list(tok, acc)

    if dt.date.today() >= UNTIL:   # the private feed is live: take the exception down
        if dry:
            print("past UNTIL: would delete the rule and the list"); return
        for x in mine:
            cf(tok, "DELETE", f"zones/{zid}/rulesets/{entry['id']}/rules/{x['id']}")
        if lst:
            cf(tok, "DELETE", f"accounts/{acc}/rules/lists/{lst['id']}")
        print("runner exception removed (past %s)" % UNTIL); return

    items = collapse(github_actions_ranges())
    print(f"github actions: {len(items)} ranges after collapsing")
    if dry:
        print(json.dumps(rule(), indent=1)); return
    if not lst:
        lst = cf(tok, "POST", f"accounts/{acc}/rules/lists", {"name": LIST, "kind": "ip",
                 "description": "GitHub Actions runner ranges (api.github.com/meta), scripts/gh_runner_allow.py; temporary until Dec 31 2026"})["result"]
    op = cf(tok, "PUT", f"accounts/{acc}/rules/lists/{lst['id']}/items", [{"ip": i} for i in items])["result"]["operation_id"]
    wait_op(tok, acc, op)
    print(f"list {LIST}: {len(items)} items")

    body = dict(rule(), position={"index": 1})
    if entry is None:
        cf(tok, "PUT", f"zones/{zid}/rulesets/phases/http_request_firewall_custom/entrypoint", {"rules": [rule()]})
        print("custom ruleset created with the runner rule")
    elif mine:
        cf(tok, "PATCH", f"zones/{zid}/rulesets/{entry['id']}/rules/{mine[0]['id']}", body)
        print("runner rule refreshed (first in the custom phase)")
    else:
        cf(tok, "POST", f"zones/{zid}/rulesets/{entry['id']}/rules", body)
        print("runner rule added (first in the custom phase)")


def test():
    e = expression()
    assert e == '(ip.src in $github_actions and http.request.method eq "GET" and (starts_with(http.request.uri.path, "/data/teams/")))', e
    assert expression(["/a/", "/b/"]).count("starts_with") == 2
    c = collapse(["4.148.0.0/16", "4.148.1.0/24", "2a01:111:f403:c000::/68", "2a01:111:f403:c000::/64", "13.64.0.0/16", "13.65.0.0/16"])
    assert c == ["4.148.0.0/16", "13.64.0.0/15", "2a01:111:f403:c000::/64"], c
    r = rule()
    assert r["action"] == "skip" and r["ref"] == RULE_REF and "GET" in r["expression"] and "Dec 31" in r["description"]
    assert UNTIL == dt.date(2027, 1, 1)
    print("gh_runner_allow: ok")


if __name__ == "__main__":
    if "--test" in sys.argv:
        test(); sys.exit(0)
    tok = (os.environ.get("CLOUDFLARE_WAF_TOKEN") or os.environ.get("CLOUDFLARE_API_TOKEN") or "").strip()
    if not tok:
        print("runner exception: no Cloudflare token, skipped"); sys.exit(0)
    try:
        sync(tok, dry="--dry" in sys.argv)
    except Denied as e:
        print("runner exception NOT synced: the token needs Account > Account Filter Lists > Edit, Zone > Zone WAF > Edit and "
              "Zone > Zone > Read on arkndjl.net (secret CLOUDFLARE_WAF_TOKEN). " + str(e))
        if dt.date.today() >= UNTIL:      # past its end the rule may still stand in Cloudflare: say so where the run shows it
            print("::warning::runner exception: past %s and this token cannot check or delete it. Look for the rule %s and the list %s "
                  "in the Cloudflare dashboard, then delete this script and its step" % (UNTIL, RULE_REF, LIST))
        sys.exit(0)
