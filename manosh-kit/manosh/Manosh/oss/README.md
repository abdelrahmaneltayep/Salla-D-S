# Open-source engine (replaces ElevenLabs for images + clips) — runs FREE on Kaggle

| Job | Model (repo) | Licence | Replaces |
|---|---|---|---|
| Storyboard images | Qwen-Image 2512 — github.com/QwenLM/Qwen-Image | Apache-2.0 | gpt-image-2 |
| Animated clips | Wan 2.2 I2V 14B (+ lightx2v 4-step LoRA) — github.com/Wan-Video/Wan2.2 | Apache-2.0 | Kling 2.5 Turbo |
| Runner | ComfyUI — github.com/comfyanonymous/ComfyUI (+ github.com/city96/ComfyUI-GGUF) | GPL-3.0 / Apache-2.0 | ElevenLabs flow |

## Where it runs — FREE: Kaggle (default)
Kaggle (Google) gives every phone-verified account **free GPU time: T4 x2 (16 GB each), ~30 h/week, up to
12 h per run**. The models run there as **Q4 GGUF** builds (the same models, compressed to fit 16 GB):
`unsloth/Qwen-Image-2512-GGUF` (13.3 GB) and `QuantStack/Wan2.2-I2V-A14B-GGUF` (9.7 GB x2). They download
fresh each run (~50 GB, a few minutes). A MacBook M2 Pro 16 GB cannot run Wan 14B, so the Mac is not used.

```
cd manosh-kit/manosh/Manosh/oss/kaggle
python3 kaggle_job.py run JOBS.json OUT_DIR --user <kaggle-username>     # submit + wait + fetch
python3 kaggle_job.py status --user <kaggle-username>                  # while it runs
```
- `kaggle/kaggle_job.py` (runs in Claude's session, official `kaggle` CLI): uploads jobs + stills + client as the
  private dataset `<user>/manosh-jobs`, pushes + runs the private GPU script `<user>/manosh-gen`, waits, downloads.
- `kaggle/kaggle_run.py` (runs on Kaggle): installs ComfyUI + ComfyUI-GGUF, downloads only the models the jobs
  need, starts one ComfyUI per T4, runs all jobs (images first), writes `<name>.png|.mp4` + `run_log.txt`.
- Clips default to **480p** on Kaggle (≈2.5x faster than 720p on a T4); `--res 720p` when time allows.
  `storyboard_hybrid.py` upscales to 1080p and interpolates to 30 fps either way.

### One-time setup (you)
1. kaggle.com → sign up → Settings → **phone verification** (needed for GPU + internet).
2. Settings → API → **Generate New Token**.
3. Claude environment **Salla-D-S** → Edit → **Network secrets** → host `api.kaggle.com`, Authorization
   **Bearer** + the token (never paste it in chat). Start the next session on Salla-D-S and tell Claude your
   Kaggle username (not secret). If a Kaggle download host is blocked, Claude proposes allowing it once.

## Files
- `comfy_graphs.py` — the ComfyUI workflows (API format): Qwen-Image and Wan 2.2 I2V, fp8 or GGUF, 480p/720p.
- `comfy_client.py` — runs image / clip jobs on any ComfyUI server(s), stdlib only. Several servers
  comma-separated = one per GPU. `MANOSH_GGUF=1` = GGUF models. `batch jobs.json OUT_DIR`.
- `kaggle/` — the free route (above).
- `pod_setup.sh`, `runpod_pod.py` — optional paid route (below).
- `first_test/` — the first quality test (2 images + 2 clips from the Reflection video).

## jobs.json
```
[{"name": "YD", "kind": "image", "aspect": "16:9", "seed": 1, "prompt": "...", "negative": "..."},
 {"name": "YD_clip", "kind": "video", "image": "stills/YD.png", "aspect": "16:9", "mode": "fast",
  "res": "480p", "seed": 1, "prompt": "...", "negative": "..."}]
```
Results land as `<name>.png` / `<name>.mp4`; re-running skips names that already exist, so a re-roll = delete
the file, change seed/prompt, run again. Clips: 16 fps, 81 frames (5.06 s).

## Modes for clips
- `fast` (default): 4 steps, cfg 1 → **the negative prompt is ignored**. Every rule (faceless, hijab covers
  hair, hem to the ground, no touching) must be written **positively in the prompt**.
- `quality`: 20 steps, cfg 3.5, negative prompt active, ~5x slower. Use it for any scene with a man and a
  woman together, crowds, or a clip that failed QC in `fast`.

## Cost
**Kaggle: $0** within ~30 GPU-hours/week. T4 speed is the open question — the first test measures it.
Optional RunPod: 48 GB GPU ≈ $0.8–1.0/h, ≈ $1–2 per 75-s story. ElevenLabs for comparison ≈ 45k credits (~$9–10).

## Optional paid fallback: RunPod
`runpod_pod.py create|start|wait|stop|delete` + `pod_setup.sh` run the full fp8 models at 720p on a rented
48 GB GPU, billed per second while running (always `stop` after a batch). Key for host `api.runpod.io`.
`COMFY_URL=https://<podId>-8188.proxy.runpod.net python3 comfy_client.py batch jobs.json out/`

## Tested so far (no GPU here)
Graph validation (fp8 + GGUF, 480p/720p, fast/quality) on ComfyUI 0.47 + ComfyUI-GGUF; the client end to end
incl. two servers; `kaggle_run.py` dry run (clone, install, model download from a mock server, two ComfyUI
servers, jobs, logs); `kaggle_job.py` packing; RunPod calls against a mock. The first real Kaggle run must check
T4 speed per image/clip, RAM with two ComfyUIs (29 GB), Qwen-Image in fp16 on a T4 (black images are a known
fp16 risk → then images on one GPU with `--force-fp32`), and above all **art quality vs gpt-image-2 / Kling**
on 2 scenes before switching a whole video.
