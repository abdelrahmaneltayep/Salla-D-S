#!/usr/bin/env python3
"""Run a Manosh jobs.json on Kaggle's FREE GPUs (T4 x2, ~30 GPU-hours/week) with the official `kaggle` CLI.

  python3 kaggle_job.py submit JOBS.json [--user KAGGLE_USERNAME] [--res 480p|720p]
  python3 kaggle_job.py status  [--user ...]
  python3 kaggle_job.py fetch OUT_DIR [--user ...]
  python3 kaggle_job.py run JOBS.json OUT_DIR [--user ...]      # submit + wait + fetch

submit packs jobs.json, every still it references, comfy_client.py and comfy_graphs.py into the private dataset
<user>/manosh-jobs (new version each time), then pushes and runs the private GPU script <user>/manosh-gen
(kaggle_run.py, internet on). Results come back as <name>.png / <name>.mp4 plus run_log.txt.

Auth: KAGGLE_API_TOKEN (from kaggle.com/settings/api). In a cloud session where the token is a network secret
for api.kaggle.com, a dummy value is used and the proxy injects the real one. Username: --user or KAGGLE_USERNAME.
One-time on kaggle.com: phone-verify the account (needed for GPU + internet in notebooks).
"""
import argparse, json, os, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
OSS = os.path.dirname(HERE)
DATASET, KERNEL = "manosh-jobs", "manosh-gen"
os.environ.setdefault("KAGGLE_API_TOKEN", "injected-by-proxy")


def kg(*args, check=True):
    r = subprocess.run(["kaggle", *args], capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip()
    if check and r.returncode:
        sys.exit(f"kaggle {' '.join(args)} failed:\n{out[-1500:]}")
    return out


def submit(jobs_path, user, res):
    jobs = json.load(open(jobs_path))
    base = os.path.dirname(os.path.abspath(jobs_path))
    ds = tempfile.mkdtemp(prefix="manosh_ds_")
    for j in jobs:
        if j.get("image"):
            src = next((p for p in (j["image"], os.path.join(base, j["image"]), os.path.join(OSS, j["image"]))
                        if os.path.exists(p)), None)
            if not src:
                sys.exit(f"still not found for {j['name']}: {j['image']}")
            shutil.copy(src, os.path.join(ds, os.path.basename(src)))
            j["image"] = os.path.basename(src)
        if j["kind"] == "video":
            j.setdefault("res", res)
    json.dump(jobs, open(os.path.join(ds, "jobs.json"), "w"), indent=1, ensure_ascii=False)
    for f in ("comfy_client.py", "comfy_graphs.py"):
        shutil.copy(os.path.join(OSS, f), ds)
    json.dump({"title": DATASET, "id": f"{user}/{DATASET}", "licenses": [{"name": "CC0-1.0"}]},
              open(os.path.join(ds, "dataset-metadata.json"), "w"))
    exists = "ready" in kg("datasets", "status", f"{user}/{DATASET}", check=False).lower()
    if exists:
        print(kg("datasets", "version", "-p", ds, "-m", f"{len(jobs)} jobs {time.strftime('%Y-%m-%d %H:%M')}"))
    else:
        print(kg("datasets", "create", "-p", ds))          # private by default
    for _ in range(60):                                     # wait until the new version is processed
        if "ready" in kg("datasets", "status", f"{user}/{DATASET}", check=False).lower():
            break
        time.sleep(10)
    kd = tempfile.mkdtemp(prefix="manosh_kernel_")
    shutil.copy(os.path.join(HERE, "kaggle_run.py"), kd)
    json.dump({"id": f"{user}/{KERNEL}", "title": KERNEL, "code_file": "kaggle_run.py", "language": "python",
               "kernel_type": "script", "is_private": "true", "enable_gpu": "true", "enable_internet": "true",
               "machine_shape": "NvidiaTeslaT4", "dataset_sources": [f"{user}/{DATASET}"],
               "competition_sources": [], "kernel_sources": [], "model_sources": []},
              open(os.path.join(kd, "kernel-metadata.json"), "w"), indent=1)
    print(kg("kernels", "push", "-p", kd, "--accelerator", "NvidiaTeslaT4"))
    print(f"running: https://www.kaggle.com/code/{user}/{KERNEL}")


def status(user):
    return kg("kernels", "status", f"{user}/{KERNEL}", check=False)


def wait(user, poll=120):
    while True:
        s = status(user)
        print(time.strftime("%H:%M"), s.splitlines()[-1] if s else s, flush=True)
        low = s.lower()
        if any(k in low for k in ("complete", "error", "cancel")):
            return s
        time.sleep(poll)


def fetch(user, out):
    os.makedirs(out, exist_ok=True)
    print(kg("kernels", "output", f"{user}/{KERNEL}", "-p", out, "-o"))
    log = os.path.join(out, "out", "run_log.txt")
    if os.path.exists(log):
        print(open(log).read()[-3000:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["submit", "status", "fetch", "run"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--user", default=os.environ.get("KAGGLE_USERNAME"))
    ap.add_argument("--res", default="480p", choices=["480p", "720p"])
    a = ap.parse_args()
    if not a.user:
        sys.exit("give --user or set KAGGLE_USERNAME")
    if a.cmd == "submit":
        submit(a.args[0], a.user, a.res)
    elif a.cmd == "status":
        print(status(a.user))
    elif a.cmd == "fetch":
        fetch(a.user, a.args[0])
    elif a.cmd == "run":
        submit(a.args[0], a.user, a.res)
        time.sleep(60)
        print(wait(a.user))
        fetch(a.user, a.args[1])


if __name__ == "__main__":
    main()
