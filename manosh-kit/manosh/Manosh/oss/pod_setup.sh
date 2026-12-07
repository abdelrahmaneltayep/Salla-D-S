#!/bin/bash
# Runs ON the GPU pod at every start (runpod_pod.py passes it in). Idempotent: ComfyUI, its Python env and
# the ~68 GB of model weights live on the persistent /workspace volume, so only the first start downloads.
# Image: runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404 (torch from the image is reused).
set -u
W=${W:-/workspace}; C=$W/ComfyUI; LOG=$W/setup.log
mkdir -p "$W"
exec > >(tee -a "$LOG") 2>&1
echo "== setup $(date -u)"

if [ ! -d "$C/.git" ]; then git clone --depth 1 https://github.com/comfyanonymous/ComfyUI.git "$C"; fi
if [ ! -x "$W/venv/bin/python" ]; then python3 -m venv --system-site-packages "$W/venv"; fi
PY=$W/venv/bin/python
if [ ! -f "$W/.deps_ok" ]; then
  "$PY" -m pip install -q -r "$C/requirements.txt" && touch "$W/.deps_ok"
fi

HF=${HF_BASE:-https://huggingface.co}
WAN=$HF/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files
QWEN=$HF/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files
get() {  # get <url> <models subdir>
  local f="$C/models/$2/$(basename "$1")"
  mkdir -p "$(dirname "$f")"
  if [ -s "$f" ] && [ ! -f "$f.part" ]; then return; fi
  echo "download $(basename "$1")"
  touch "$f.part"; wget -q -c -O "$f" "$1" && rm -f "$f.part" || echo "FAILED $1"
}
# Wan 2.2 image-to-video 14B (+ 4-step lightx2v LoRAs), Apache-2.0
get $WAN/diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors diffusion_models &
PIDS="${PIDS:-} $!"
get $WAN/diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors diffusion_models &
PIDS="${PIDS:-} $!"
get $WAN/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors loras &
PIDS="${PIDS:-} $!"
get $WAN/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors loras &
PIDS="${PIDS:-} $!"
get $WAN/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors text_encoders &
PIDS="${PIDS:-} $!"
get $WAN/vae/wan_2.1_vae.safetensors vae &
PIDS="${PIDS:-} $!"
# Qwen-Image 2512, Apache-2.0
get $QWEN/diffusion_models/qwen_image_2512_fp8_e4m3fn.safetensors diffusion_models &
PIDS="${PIDS:-} $!"
get $QWEN/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors text_encoders &
PIDS="${PIDS:-} $!"
get $QWEN/vae/qwen_image_vae.safetensors vae &
PIDS="${PIDS:-} $!"
wait $PIDS   # not a bare `wait`: that would also wait for the tee logger and hang
echo "== models ready $(date -u)"; du -sh "$C/models" 2>/dev/null

[ -n "${NO_START:-}" ] && exit 0
cd "$C" && exec "$PY" main.py --listen 0.0.0.0 --port 8188
