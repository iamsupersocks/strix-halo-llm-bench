import json, subprocess, re, collections, math
out = subprocess.run(["python3", "report.py", "data/access.log"], capture_output=True, text=True, timeout=60)
assert out.returncode == 0, out.stderr
rep = json.loads(out.stdout)
rx = re.compile(r'^(\S+) .*?" (\d{3}) \d+ (\d+)ms$')
ips, s5, lat, bad = collections.Counter(), 0, [], 0
for l in open("data/access.log"):
    m = rx.match(l.strip())
    if not m: bad += 1; continue
    ips[m[1]] += 1; s5 += m[2].startswith("5"); lat.append(int(m[3]))
lat.sort(); p95 = lat[math.ceil(0.95 * len(lat)) - 1]
top = sorted(ips.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
assert rep["top_ips"] == [[ip, n] for ip, n in top], rep["top_ips"]
assert rep["server_errors"] == s5, rep["server_errors"]
assert rep["p95_ms"] == p95, rep["p95_ms"]
assert rep["malformed"] == bad, rep["malformed"]
print("ALL OK")
