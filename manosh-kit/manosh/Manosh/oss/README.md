# Open-source engine (replaces ElevenLabs for images + clips)

| Job | Model (repo) | Licence | Replaces |
|---|---|---|---|
| Storyboard images | Qwen-Image 2512 — github.com/QwenLM/Qwen-Image | Apache-2.0 | gpt-image-2 |
| Animated clips | Wan 2.2 I2V 14B (+ lightx2v 4-step LoRA) — github.com/Wan-Video/Wan2.2 | Apache-2.0 | Kling 2.5 Turbo |
| Runner | ComfyUI — github.com/comfyanonymous/ComfyUI | GPL-3.0 | ElevenLabs flow |

Models are the Comfy-Org repackaged fp8 files on Hugging Face (list in `pod_setup.sh`, ~68 GB).
They need an NVIDIA GPU with 24–48 GB (a MacBook M2 Pro 16 GB cannot run Wan 14B), so they run on a
RunPod GPU pod that is **billed per second only while running**.

## Files
- `comfy_graphs.py` — the two ComfyUI workflows (API format), validated against ComfyUI 0.47.
- `comfy_client.py` — runs image / clip jobs on any ComfyUI server (stdlib only). `batch jobs.json OUT_DIR`.
- `pod_setup.sh` — runs on the pod at every start: installs ComfyUI + downloads models once onto the
  persistent `/workspace` volume, then starts ComfyUI on port 8188.
- `runpod_pod.py` — create / start / stop / delete the pod (RunPod REST API v2, Bearer key).

## One-time setup (you)
1. Create an account at runpod.io and add credit ($10 is plenty to start).
2. Settings → API Keys → create a key (read/write).
3. In the Claude session, save it through the secure credential form for host `api.runpod.io`
   (never paste it in chat). Claude then runs `runpod_pod.py create`, which picks a 48 GB GPU
   (L40S / RTX 6000 Ada / A6000), a 120 GB volume, and starts the first download (~10–20 min).
4. The pod's ComfyUI URL is `https://<podId>-8188.proxy.runpod.net`; that exact host must be added to
   the cloud environment's allowed hosts (Claude proposes it; you approve).

## Per video (Claude)
```
python3 runpod_pod.py start && python3 runpod_pod.py wait
COMFY_URL=https://<podId>-8188.proxy.runpod.net python3 comfy_client.py batch jobs.json out/
python3 runpod_pod.py stop            # always — a running pod keeps billing
```
`jobs.json` holds every image (`"kind": "image"`, aspect `16:9` / `9:16` / `4:5`) and every clip
(`"kind": "video"`, `"image"`: the approved still). Results land as `<name>.png` / `<name>.mp4`;
re-running skips what already exists, so re-rolls = delete the file, change seed/prompt, run again.
Clips come out 720p, 16 fps, 81 frames (5.06 s); `storyboard_hybrid.py` scales them to 1080p and
interpolates to 30 fps exactly like the Kling clips.

## Modes for clips
- `fast` (default): 4 steps, cfg 1 → **the negative prompt is ignored**. Every rule (faceless, hijab
  covers hair, hem to the ground, no touching) must be written **positively in the prompt**.
- `quality`: 20 steps, cfg 3.5, negative prompt active, ~5× slower. Use it for any scene with a man and a
  woman together, crowds, or a clip that failed QC in `fast`.

## Cost (estimates, check the live price in `runpod_pod.py gpus`)
48 GB GPU ≈ $0.8–1.0/hour. Rough timing on an L40S: image ≈ 30–60 s, fast clip ≈ 2–4 min,
quality clip ≈ 10–15 min. A 75-s story (≈23 images + ≈16 clips) ≈ 1–1.5 h ≈ **$1–2**, vs ≈ $9–10
(≈45k credits) on ElevenLabs. Idle stopped pod: only the volume (~120 GB) is billed — delete the pod
between projects if it will sit unused for weeks (re-download ≈ 15 min).

## Not yet proven
The workflows, client and setup script are tested here (graph validation, end-to-end client on a CPU
ComfyUI, setup run against a mock download server). The first real GPU run must still check:
the pod `args` start command, model download speed, timings, and — most of all — **art quality vs
gpt-image-2 / Kling** on 2 scenes before switching a whole video.
