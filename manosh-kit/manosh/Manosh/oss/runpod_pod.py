#!/usr/bin/env python3
"""Create / start / stop the Manosh GPU pod on RunPod (REST API v2, as used by the official runpod-python SDK).

  python3 runpod_pod.py gpus                 # GPU types with memory + price, cheapest suitable first
  python3 runpod_pod.py create [--gpu ID]    # first time: 48 GB GPU, 120 GB persistent volume, ComfyUI on port 8188
  python3 runpod_pod.py status               # state + the ComfyUI URL
  python3 runpod_pod.py wait                 # block until ComfyUI answers (first start downloads ~68 GB of models)
  python3 runpod_pod.py stop | start | delete

Key: RUNPOD_API_KEY env var, or nothing at all in a cloud session where the key is a network secret that the
proxy injects (then a dummy value is sent and replaced). The pod id is remembered in ~/.manosh_pod.json.
Stop the pod when a batch is done: a running pod is billed per second; a stopped one only for its volume.
"""
import argparse, base64, json, os, sys, time, urllib.error, urllib.request

API = os.environ.get("RUNPOD_API_BASE_URL", "https://api.runpod.io").rstrip("/")
IMAGE = "runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404"
STATE = os.path.expanduser("~/.manosh_pod.json")
HERE = os.path.dirname(os.path.abspath(__file__))
# 48 GB cards first: Qwen-Image (20 GB) + its encoder (9 GB) or Wan 14B fp8 (14 GB per expert) fit without offloading.
PREFER = ["L40S", "RTX 6000 Ada", "A6000", "L40", "A40", "RTX 4090", "RTX 5090"]


def req(method, path, body=None):
    key = os.environ.get("RUNPOD_API_KEY", "injected-by-proxy")
    r = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                               headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                                        "User-Agent": "manosh-kit"})
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            t = resp.read()
            return json.loads(t) if t else {}
    except urllib.error.HTTPError as e:
        sys.exit(f"RunPod {method} {path} -> HTTP {e.code}: {e.read()[:800].decode(errors='replace')}")


def pod_id():
    if not os.path.exists(STATE):
        sys.exit("no pod yet: run `runpod_pod.py create`")
    return json.load(open(STATE))["id"]


def url(pid):
    return f"https://{pid}-8188.proxy.runpod.net"


def gpus():
    g = req("GET", "/v2/catalog/gpus").get("gpus", [])
    def rank(x):
        name = json.dumps(x)
        hit = [i for i, p in enumerate(PREFER) if p.lower() in name.lower()]
        return hit[0] if hit else 99
    return sorted(g, key=rank)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["gpus", "create", "status", "wait", "start", "stop", "delete"])
    ap.add_argument("--gpu", help="GPU type id from `gpus` (default: first preferred one)")
    ap.add_argument("--cloud", default="SECURE", choices=["SECURE", "COMMUNITY", "ALL"])
    ap.add_argument("--volume", type=int, default=120)
    a = ap.parse_args()

    if a.cmd == "gpus":
        for x in gpus()[:15]:
            print(json.dumps(x)[:300])
        return
    if a.cmd == "create":
        if os.path.exists(STATE):
            sys.exit(f"pod already recorded in {STATE}; use start/status or delete it first")
        gid = a.gpu or gpus()[0]["id"]
        setup = base64.b64encode(open(os.path.join(HERE, "pod_setup.sh"), "rb").read()).decode()
        body = {
            "name": "manosh-comfyui", "image": IMAGE, "startSsh": False,
            "args": "bash -c 'echo $MANOSH_SETUP | base64 -d > /manosh_setup.sh && bash /manosh_setup.sh'",
            "disk": 40, "ports": ["8188/http"], "env": {"MANOSH_SETUP": setup},
            "mounts": {"persistent": {"size": a.volume, "path": "/workspace"}},
            "gpu": {"id": gid, "count": 1},
        }
        if a.cloud != "ALL":
            body["cloud"] = a.cloud
        p = req("POST", "/v2/pods", body)
        pid = p.get("id") or p.get("pod", {}).get("id")
        if not pid:
            sys.exit(f"unexpected response: {json.dumps(p)[:800]}")
        json.dump({"id": pid, "gpu": gid}, open(STATE, "w"))
        print(json.dumps({"id": pid, "gpu": gid, "comfy_url": url(pid)}))
        return
    pid = pod_id()
    if a.cmd == "status":
        p = req("GET", f"/v2/pods/{pid}")
        keep = {k: p.get(k) for k in ("id", "name", "status", "desiredStatus", "costPerHr", "gpu", "image") if k in p}
        print(json.dumps({**keep, "comfy_url": url(pid)}, indent=1))
    elif a.cmd in ("start", "stop"):
        print(json.dumps(req("POST", f"/v2/pods/{pid}/action", {"action": a.cmd}))[:400])
    elif a.cmd == "delete":
        req("DELETE", f"/v2/pods/{pid}")
        os.remove(STATE)
        print("deleted", pid)
    elif a.cmd == "wait":
        t0 = time.time()
        while True:
            try:
                with urllib.request.urlopen(url(pid) + "/system_stats", timeout=20) as r:
                    print("ComfyUI ready:", url(pid), json.loads(r.read()).get("devices", [{}])[0].get("name"))
                    return
            except Exception as e:
                print(f"  waiting ({time.time() - t0:.0f}s): {str(e)[:80]}")
                time.sleep(30)


if __name__ == "__main__":
    main()
