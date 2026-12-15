# -*- coding: utf-8 -*-
import json, os, subprocess, sys, time, urllib.request, urllib.error, shutil, tempfile, pathlib

ROOT = pathlib.Path(r"D:\项目\REA\REA\重构\老友粉店")
data = pathlib.Path(tempfile.mkdtemp(prefix="laoyou-e2e48-"))
port = 8790
tok = "mb48-selftest-token"
env = dict(os.environ)
env["LAOYOU_ADMIN_TOKEN"] = tok
log = open(ROOT / "runs" / ".tmp_e2e48_server.log", "w", encoding="utf-8")
p = subprocess.Popen([sys.executable, "-X", "utf8", str(ROOT / "server" / "app.py"),
                      "--host", "127.0.0.1", "--port", str(port), "--data", str(data), "--offline"],
                     stdout=log, stderr=subprocess.STDOUT, env=env, cwd=str(ROOT))
base = f"http://127.0.0.1:{port}"
out = {}

def get(path, token=None):
    req = urllib.request.Request(base + path, headers=({} if token is None else {"x-admin-token": token}))
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")

try:
    ok = False
    for _ in range(60):
        try:
            s, b = get("/health")
            if s == 200:
                ok = True
                break
        except Exception:
            pass
        time.sleep(0.5)
    out["health_ok"] = ok
    if not ok:
        raise SystemExit("server did not start")
    body = {"device": "mb48-selftest", "summary": {"bowls": 30, "minutes": 120}, "days": [{"d": 1, "bowls": 30}]}
    req = urllib.request.Request(base + "/playtest", data=json.dumps(body).encode("utf-8"),
                                 headers={"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        out["post_status"] = r.status
        out["post_body"] = r.read().decode("utf-8")[:300]
    s, b = get("/playtest", tok)
    out["list_status"] = s
    out["list_has_device"] = "mb48-selftest" in b
    out["list_len"] = len(b)
    s, b = get("/stats", tok)
    out["stats_status"] = s
    try:
        out["stats_json"] = json.loads(b)
    except Exception:
        out["stats_json"] = b[:300]
    s, b = get("/playtest", None)
    out["no_token_status"] = s
    s, b = get("/playtest", "wrong-token")
    out["wrong_token_status"] = s
    # CLI
    def run_cli(args, env_extra):
        e = dict(os.environ)
        e.pop("LAOYOU_ADMIN_TOKEN", None)
        e.update(env_extra)
        r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools" / "ops" / "fetch_playtests.py")] + args,
                           capture_output=True, text=True, env=e, cwd=str(ROOT))
        return r.returncode, (r.stdout + r.stderr).strip()[:200]
    out["cli_no_token_rc"] = run_cli(["stats", "--base", base], {})[0]
    out["cli_wrong_token_rc"] = run_cli(["stats", "--base", base], {"LAOYOU_ADMIN_TOKEN": "wrong-token"})[0]
    rc, txt = run_cli(["stats", "--base", base], {"LAOYOU_ADMIN_TOKEN": tok})
    out["cli_good_rc"] = rc
    out["cli_good_text"] = txt
    rc, txt = run_cli(["list", "--base", base, "--limit", "5"], {"LAOYOU_ADMIN_TOKEN": tok})
    out["cli_list_rc"] = rc
    out["cli_list_text"] = txt[:200]
finally:
    p.terminate()
    try:
        p.wait(timeout=10)
    except Exception:
        p.kill()
    log.close()
    shutil.rmtree(data, ignore_errors=True)
print(json.dumps(out, ensure_ascii=False, indent=1))
