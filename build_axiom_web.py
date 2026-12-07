"""Build a static, read-only AXIOM Web distribution from the local repository."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import tempfile

def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected frontend version: {old[:80]}")
    return text.replace(old, new, 1)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    repo, out = args.repo.resolve(), args.output.resolve()
    if out.exists() or out == repo or repo in out.parents:
        raise SystemExit("Use a NEW output directory outside the repository.")
    src = repo / "demo/static"
    html = (src / "index.html").read_text(encoding="utf-8-sig")
    js = (src / "app.js").read_text(encoding="utf-8-sig")
    css = (src / "app.css").read_text(encoding="utf-8-sig")
    html = replace_once(html, 'name="axiom-token" content="__TOKEN__"', 'name="axiom-token" content="public-read-only"')
    html = replace_once(html, '<div id="global-alert"', '<div class="public-mode" role="status">AXIOM Web · Recorded evidence only. No live inference or code execution. Run AXIOM Engine locally for verification.</div>\n<div id="global-alert"')
    html = replace_once(html, 'id="run-btn" type="button"', 'id="run-btn" type="button" disabled')
    html = replace_once(html, 'Replay the recorded repair, review the exact change, and decide whether it may run in an isolated container.', 'Inspect the recorded repair and verification results. Run AXIOM Engine locally to authorize a new isolated execution.')
    html = replace_once(html, 'Every report AXIOM has recorded, read directly from <code>results/raw</code>.', 'Published experiment reports, exported from <code>results/raw</code>.')
    js = replace_once(js, "const postAction = (name) => api(`/api/${name}`, { method: 'POST', headers: { 'X-Axiom-Token': TOKEN } });", "const postAction = async () => { throw new Error('Execution is available only in AXIOM Engine.'); };")
    js = replace_once(js, "api('/api/evidence'), api('/api/context').catch(() => null)", "api('/data/evidence.json'), api('/data/context.json')")
    js = replace_once(js, "$('#run-btn').disabled = busy;", "$('#run-btn').disabled = true;")
    js = replace_once(js, "$('#run-btn').textContent = busy ? 'Run in progress' : d.started ? 'Run again' : 'Run offline verification';", "$('#run-btn').textContent = 'Verification requires local engine';")
    js = replace_once(js, "status.textContent = messages[d.phase];", "status.textContent = 'Recorded evidence only. No verification runs in the web version.';")
    js = replace_once(js, "$('#ws-sub').textContent = meta.sub;", "$('#ws-sub').textContent = 'Recorded evidence · ' + meta.title;")
    js = js.replace("/api/evidence/raw?name=", "/data/raw/")
    js = js.replace("Check that demo/server.py is running.", "Check the published evidence files.")
    js = js.replace("Evidence unavailable. Start demo/server.py and reload.", "Published evidence unavailable. Reload the page.")
    js = js.replace("No output yet. Start a run with “Run offline verification”.", "No execution in web mode. See recorded results in the evidence explorer.")
    js = replace_once(js, "poll();\nsetInterval(() => { if (!document.hidden) poll(); }, 1200);", "// Public build: no backend polling or execution.")
    # All action listeners are removed as well, leaving evidence navigation intact.
    a = js.index("$('#run-btn').addEventListener")
    b = js.index("$('#ev-search').addEventListener", a)
    js = js[:a] + js[b:]
    css += "\n.public-mode { max-width: var(--max); margin: 16px auto 0; padding: 12px 20px; border-left: 3px solid #176B4D; background: #eef5ed; font-size: 14px; color: #103F32; }\n"
    # Import the exact existing read-only serializers; no server is started.
    spec = importlib.util.spec_from_file_location("axiom_local_server", repo/"demo/server.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    records = module.load_reports()
    context = module.load_context()
    required = {"EXP-002", "EXP-004", "EXP-008", "EXP-009", "EXP-010"}
    if not required <= {r.get("experiment_id") for r in records}:
        raise SystemExit("Required recorded evidence missing.")
    if not any(r.get("experiment_id") == "EXP-010" and r.get("status") == "verified" for r in records):
        raise SystemExit("No verified EXP-010 report found.")
    # Fail closed on obvious credentials; this is not a replacement for manual review.
    secrets = re.compile(r"(?i)(-----BEGIN [A-Z ]*PRIVATE KEY-----|gh[pousr]_[a-z0-9]{30,}|AKIA[A-Z0-9]{16}|Bearer\s+[a-z0-9._-]{25,}|(?:api[_-]?key|sie_api_key)\s*[\"']?\s*[:=]\s*[\"'][a-z0-9._-]{20,}[\"'])")
    def check(data, name):
        if secrets.search(data.decode("utf-8-sig", errors="replace")):
            raise ValueError(f"Potential credential in {name}; manual review required.")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        root = Path(tmp)/"web"; root.mkdir()
        for folder in ("static", "data/raw", "figures"):
            (root/folder).mkdir(parents=True)
        for name, content in (("index.html",html),("static/app.js",js),("static/app.css",css)):
            check(content.encode(), name)
            (root/name).write_text(content, encoding="utf-8")
        for r in records:
            name = r["_filename"]
            if not module.RAW_NAME.fullmatch(name):
                raise ValueError("Unexpected report filename")
            path = module.REPORTS/name
            for source in (path, path.with_suffix(".jsonl")):
                if source.is_file():
                    data = source.read_bytes()
                    check(data, source.name)
                    (root/"data/raw"/source.name).write_bytes(data)
        # Hide absent trace links rather than publishing broken links.
        context["public_trace_files"] = [p.name for p in (root/"data/raw").glob("*.jsonl")]
        js = (root/"static/app.js").read_text(encoding="utf-8")
        js = replace_once(js, "if (r.experiment_id === 'EXP-006' || r.experiment_id === 'EXP-007' || r.experiment_id === 'EXP-008') {", "if ((store.context?.public_trace_files || []).includes(jsonl)) {")
        (root/"static/app.js").write_text(js, encoding="utf-8")
        for fig in context["figures"]:
            name = fig["name"]
            data = (module.FIGURES/name).read_bytes()
            if hashlib.sha256(data).hexdigest() != fig["sha256"]:
                raise ValueError(f"Figure hash mismatch: {name}")
            check(data, name)
            (root/"figures"/name).write_bytes(data)
        for name, obj in (("evidence",records),("context",context)):
            data = json.dumps(obj, ensure_ascii=False, indent=2).encode()
            check(data,name)
            (root/"data"/(name+".json")).write_bytes(data)
        config = {"framework": None, "headers": [{"source": "/(.*)", "headers": [
            {"key":"Content-Security-Policy","value":module.SECURITY_POLICY},
            {"key":"X-Content-Type-Options","value":"nosniff"},
            {"key":"X-Frame-Options","value":"DENY"},
            {"key":"Referrer-Policy","value":"no-referrer"}]}]}
        (root/"vercel.json").write_text(json.dumps(config,indent=2),encoding="utf-8")
        shutil.move(str(root),str(out))
    print(f"Built {out}: {len(records)} reports, {len(context['figures'])} figures.")
    print("No live inference, Docker calls, Git changes or deployment performed.")
    print("Review all exported evidence before publishing.")

if __name__ == "__main__":
    main()
