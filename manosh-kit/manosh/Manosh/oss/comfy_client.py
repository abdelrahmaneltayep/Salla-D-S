#!/usr/bin/env python3
"""Run Manosh image / clip jobs on any ComfyUI server (RunPod GPU pod, a local GPU PC, ...). Stdlib only.

  python3 comfy_client.py --server URL check
  python3 comfy_client.py --server URL image --prompt "..." [--negative ..] [--aspect 16:9] [--seed 1] --out a.png
  python3 comfy_client.py --server URL video --image still.png --prompt "..." [--aspect 16:9] [--mode fast|quality] --out a.mp4
  python3 comfy_client.py --server URL batch jobs.json OUT_DIR

jobs.json: [{"name": "YD", "kind": "image"|"video", "prompt": "...", "negative"?: "...", "aspect"?: "16:9",
             "seed"?: 1, "image"?: "path/still.png" (video), "mode"?: "fast"|"quality" (video)}, ...]
All jobs are queued at once (ComfyUI runs them in order) and each result is saved as OUT_DIR/<name>.png|.mp4
as soon as it is ready, so a re-run skips names that already exist.
The server URL may also come from the COMFY_URL environment variable; several URLs, comma-separated, share the jobs.
MANOSH_GGUF=1 switches to the Q4 GGUF models (16 GB cards such as Kaggle's free T4 x2).
"""
import argparse, json, os, sys, time, uuid, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comfy_graphs as G

GGUF = os.environ.get("MANOSH_GGUF") == "1"   # Q4 GGUF models (16 GB cards, e.g. Kaggle T4)


def call(server, path, data=None, headers=None, raw=False, timeout=120):
    req = urllib.request.Request(server.rstrip("/") + path, data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read()
    return body if raw else json.loads(body or b"{}")


def upload(server, path):
    name = f"{uuid.uuid4().hex[:8]}_{os.path.basename(path)}"
    b = uuid.uuid4().hex
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{name}\"\r\n"
            f"Content-Type: image/png\r\n\r\n").encode() + open(path, "rb").read() + \
           f"\r\n--{b}\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n--{b}--\r\n".encode()
    return call(server, "/upload/image", body, {"Content-Type": f"multipart/form-data; boundary={b}"})["name"]


def queue(server, graph):
    r = call(server, "/prompt", json.dumps({"prompt": graph, "client_id": "manosh"}).encode(),
             {"Content-Type": "application/json"})
    if r.get("node_errors"):
        raise RuntimeError(json.dumps(r["node_errors"], indent=1))
    return r["prompt_id"]


def outputs(entry):
    for node in entry.get("outputs", {}).values():
        for v in node.values():
            if isinstance(v, list):
                for f in v:
                    if isinstance(f, dict) and "filename" in f:
                        yield f


def wait(server, pid, poll=5):
    while True:
        h = call(server, f"/history/{pid}")
        if pid in h:
            e = h[pid]
            st = e.get("status", {})
            if st.get("status_str") == "error":
                msgs = [m for m in st.get("messages", []) if m[0] == "execution_error"]
                raise RuntimeError(json.dumps(msgs[-1][1] if msgs else st, indent=1)[:2000])
            if st.get("completed") or list(outputs(e)):
                return e
        time.sleep(poll)


def fetch(server, f, out):
    q = urllib.parse.urlencode({"filename": f["filename"], "subfolder": f.get("subfolder", ""), "type": f.get("type", "output")})
    data = call(server, f"/view?{q}", raw=True, timeout=600)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    open(out, "wb").write(data)
    return out


def graph_for(server, j):
    if j["kind"] == "image":
        return G.qwen_image(j["prompt"], j.get("negative", ""), j.get("aspect", "16:9"), j.get("seed", 1),
                            prefix=f"manosh/{j['name']}", gguf=GGUF)
    name = upload(server, j["image"])
    return G.wan_i2v(name, j["prompt"], j.get("negative", ""), j.get("aspect", "16:9"), j.get("seed", 1),
                     j.get("frames", 81), j.get("mode", "fast"), prefix=f"manosh/{j['name']}",
                     res=j.get("res", "720p"), gguf=GGUF)


def run(server, jobs, out_dir):
    """server: one URL or several, comma-separated (e.g. one ComfyUI per GPU); jobs are spread round-robin."""
    servers = [x.strip() for x in server.split(",") if x.strip()]
    pending = []
    for j in jobs:
        out = os.path.join(out_dir, j["name"] + (".png" if j["kind"] == "image" else ".mp4"))
        if os.path.exists(out):
            print("skip (exists)", out)
            continue
        srv = servers[len(pending) % len(servers)]
        pending.append((j, out, srv, queue(srv, graph_for(srv, j))))
        print("queued", j["name"], "on", srv)
    failed, t0 = [], time.time()
    while pending:
        for item in list(pending):
            j, out, srv, pid = item
            try:
                h = call(srv, f"/history/{pid}")
                if pid not in h:
                    continue
                st = h[pid].get("status", {})
                if st.get("status_str") == "error":
                    msgs = [m for m in st.get("messages", []) if m[0] == "execution_error"]
                    raise RuntimeError(json.dumps(msgs[-1][1] if msgs else st)[:1500])
                files = list(outputs(h[pid]))
                if not (st.get("completed") or files):
                    continue
                fetch(srv, files[0], out)
                print(f"done {j['name']} -> {out}  ({time.time() - t0:.0f}s since start)", flush=True)
            except Exception as ex:  # keep going; report at the end
                failed.append(j["name"])
                print(f"FAILED {j['name']}: {ex}", flush=True)
            pending.remove(item)
        if pending:
            time.sleep(5)
    if failed:
        sys.exit(f"failed: {failed}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", default=os.environ.get("COMFY_URL"))
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("check")
    for k in ("image", "video"):
        p = sp.add_parser(k)
        p.add_argument("--prompt", required=True)
        p.add_argument("--negative", default="")
        p.add_argument("--aspect", default="16:9")
        p.add_argument("--seed", type=int, default=1)
        p.add_argument("--out", required=True)
        if k == "video":
            p.add_argument("--image", required=True)
            p.add_argument("--mode", default="fast", choices=["fast", "quality"])
            p.add_argument("--frames", type=int, default=81)
    b = sp.add_parser("batch")
    b.add_argument("jobs")
    b.add_argument("out_dir")
    a = ap.parse_args()
    if not a.server:
        sys.exit("give --server or set COMFY_URL")
    if a.cmd == "check":
        s = call(a.server, "/system_stats")
        print(json.dumps({"comfyui": s.get("system", {}).get("comfyui_version"),
                          "devices": [(d.get("name"), round(d.get("vram_total", 0) / 2**30, 1)) for d in s.get("devices", [])]}))
        return
    if a.cmd == "batch":
        run(a.server, json.load(open(a.jobs)), a.out_dir)
        return
    j = {"name": os.path.splitext(os.path.basename(a.out))[0], "kind": a.cmd, "prompt": a.prompt,
         "negative": a.negative, "aspect": a.aspect, "seed": a.seed}
    if a.cmd == "video":
        j.update(image=a.image, mode=a.mode, frames=a.frames)
    run(a.server, [j], os.path.dirname(os.path.abspath(a.out)))


if __name__ == "__main__":
    main()
