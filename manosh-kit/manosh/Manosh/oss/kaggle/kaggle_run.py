"""Kaggle GPU job (free tier, GPU T4 x2, internet ON) — pushed by kaggle_job.py; do not run locally.

Reads the attached dataset (jobs.json + stills + comfy_client.py + comfy_graphs.py), installs ComfyUI +
ComfyUI-GGUF, downloads only the models the jobs need (Q4 GGUF Qwen-Image 2512 / Wan 2.2 I2V 14B), starts
one ComfyUI per GPU and runs every job. Results + run_log.txt land in /kaggle/working/out (the kernel output).
Env overrides exist only for the local dry run: KG_INPUT, KG_OUT, KG_WORK, HF_BASE, KG_CPU=1, KG_GPUS.
"""
import glob, json, os, shutil, subprocess, sys, time, urllib.request

INPUT = os.environ.get("KG_INPUT", "/kaggle/input")
OUT = os.environ.get("KG_OUT", "/kaggle/working/out")
WORK = os.environ.get("KG_WORK", "/tmp/manosh")       # models here, NOT in /kaggle/working (that is saved output)
HF = os.environ.get("HF_BASE", "https://huggingface.co")
CPU = os.environ.get("KG_CPU") == "1"
PY = sys.executable
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "run_log.txt"), "a")
T0 = time.time()


def log(*a):
    line = f"[{time.time() - T0:7.0f}s] " + " ".join(str(x) for x in a)
    print(line, flush=True)
    LOG.write(line + "\n")
    LOG.flush()


def sh(cmd, **kw):
    log("$", cmd if isinstance(cmd, str) else " ".join(cmd))
    r = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, **kw)
    if r.returncode:
        log("  exit", r.returncode, (r.stdout + r.stderr)[-1500:])
    return r


jobs_file = (glob.glob(f"{INPUT}/**/jobs.json", recursive=True) or [None])[0]
if not jobs_file:
    log("no jobs.json in", INPUT)
    sys.exit(1)
DS = os.path.dirname(jobs_file)
sys.path.insert(0, DS)
jobs = json.load(open(jobs_file))
for j in jobs:
    if j.get("image"):
        j["image"] = os.path.join(DS, j["image"])
kinds = {j["kind"] for j in jobs}
log("jobs:", len(jobs), sorted(kinds), "dataset:", DS)
sh("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader; free -g | head -2; df -h /tmp | tail -1")

# --- ComfyUI + GGUF node ---------------------------------------------------------------------------------------
C = os.path.join(WORK, "ComfyUI")
os.makedirs(WORK, exist_ok=True)
if not os.path.isdir(C):
    sh(["git", "clone", "-q", "--depth", "1", "https://github.com/comfyanonymous/ComfyUI.git", C])
    sh(["git", "clone", "-q", "--depth", "1", "https://github.com/city96/ComfyUI-GGUF.git", f"{C}/custom_nodes/ComfyUI-GGUF"])
# keep Kaggle's preinstalled torch: install the rest only
req = []
for line in open(f"{C}/requirements.txt"):
    line = line.split("#")[0].strip()
    if line and not line.startswith(("torch", "-")):
        req.append(line)
sh([PY, "-m", "pip", "install", "-q", *req, "gguf>=0.13.0"])

# --- models (only what the jobs need) ---------------------------------------------------------------------------
W = f"{HF}/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files"
Q = f"{HF}/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files"
G = f"{HF}/QuantStack/Wan2.2-I2V-A14B-GGUF/resolve/main"
need = []
if "image" in kinds:
    need += [(f"{HF}/unsloth/Qwen-Image-2512-GGUF/resolve/main/qwen-image-2512-Q4_K_M.gguf", "diffusion_models"),
             (f"{Q}/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors", "text_encoders"),
             (f"{Q}/vae/qwen_image_vae.safetensors", "vae")]
if "video" in kinds:
    need += [(f"{G}/HighNoise/Wan2.2-I2V-A14B-HighNoise-Q4_K_M.gguf", "diffusion_models"),
             (f"{G}/LowNoise/Wan2.2-I2V-A14B-LowNoise-Q4_K_M.gguf", "diffusion_models"),
             (f"{W}/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors", "loras"),
             (f"{W}/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors", "loras"),
             (f"{W}/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors", "text_encoders"),
             (f"{W}/vae/wan_2.1_vae.safetensors", "vae")]
procs = []
for url, sub in need:
    dst = f"{C}/models/{sub}/{os.path.basename(url)}"
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if not os.path.exists(dst):
        procs.append((dst, subprocess.Popen(["wget", "-q", "-c", "-O", dst, url])))
for dst, p in procs:
    p.wait()
    log("model", os.path.basename(dst), "ok" if p.returncode == 0 else f"FAILED ({p.returncode})",
        f"{os.path.getsize(dst) / 1e9:.1f} GB" if os.path.exists(dst) else "")
log("models ready")

# --- one ComfyUI per GPU -----------------------------------------------------------------------------------------
n = int(os.environ.get("KG_GPUS", "1" if CPU else "2"))
servers, servs = [], []
for i in range(n):
    port = 8188 + i
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(i))
    args = [PY, "main.py", "--listen", "127.0.0.1", "--port", str(port)] + (["--cpu"] if CPU else [])
    servs.append(subprocess.Popen(args, cwd=C, env=env, stdout=open(f"{OUT}/comfy_gpu{i}.log", "w"), stderr=subprocess.STDOUT))
    servers.append(f"http://127.0.0.1:{port}")
for s in servers:
    for _ in range(120):
        try:
            urllib.request.urlopen(s + "/system_stats", timeout=5)
            break
        except Exception:
            time.sleep(5)
    log("ComfyUI up:", s)

# --- run (images first so both GPUs share the same model files in page cache) ------------------------------------
jobs.sort(key=lambda j: j["kind"] != "image")
os.environ["MANOSH_GGUF"] = "1"
import comfy_client
try:
    comfy_client.run(",".join(servers), jobs, OUT)
    log("ALL DONE")
except SystemExit as e:
    log("finished with failures:", e)
finally:
    sh("nvidia-smi --query-gpu=name,memory.used --format=csv,noheader; free -g | head -2")
    for p in servs:
        p.terminate()
