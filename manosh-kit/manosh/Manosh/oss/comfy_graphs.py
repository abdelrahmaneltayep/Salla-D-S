"""ComfyUI API-format graphs for the open-source Manosh engine (replaces ElevenLabs gpt-image-2 + Kling).

Images  : Qwen-Image 2512 (Apache-2.0)  — github.com/QwenLM/Qwen-Image
Clips   : Wan 2.2 I2V 14B (Apache-2.0)   — github.com/Wan-Video/Wan2.2
Runner  : ComfyUI                         — github.com/comfyanonymous/ComfyUI

Model files are the Comfy-Org repackaged ones (see pod_setup.sh for the download list).
"""

QWEN = {
    "unet": "qwen_image_2512_fp8_e4m3fn.safetensors",
    "clip": "qwen_2.5_vl_7b_fp8_scaled.safetensors",
    "vae": "qwen_image_vae.safetensors",
}
WAN = {
    "high": "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors",
    "low": "wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors",
    "lora_high": "wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors",
    "lora_low": "wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors",
    "clip": "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
    "vae": "wan_2.1_vae.safetensors",
}

# Qwen-Image native sizes (≈1.6 MP). The video pipeline upscales to 1080p.
QWEN_SIZES = {"16:9": (1664, 928), "9:16": (928, 1664), "1:1": (1328, 1328), "4:5": (1184, 1472)}
# Wan 2.2 14B 720p.
WAN_SIZES = {"16:9": (1280, 720), "9:16": (720, 1280)}


def qwen_image(prompt, negative="", aspect="16:9", seed=1, steps=40, cfg=4.0, prefix="manosh/img"):
    w, h = QWEN_SIZES[aspect]
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": QWEN["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": QWEN["clip"], "type": "qwen_image", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": QWEN["vae"]}},
        "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.1}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": prompt}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": negative}},
        "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
        "8": {"class_type": "KSampler", "inputs": {
            "model": ["4", 0], "seed": seed, "steps": steps, "cfg": cfg, "sampler_name": "euler",
            "scheduler": "simple", "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0], "denoise": 1.0}},
        "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
        "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": prefix}},
    }


def wan_i2v(image_name, prompt, negative="", aspect="16:9", seed=1, frames=81, mode="fast", prefix="manosh/clip"):
    """mode 'fast'   : lightx2v 4-step LoRA, cfg 1 (≈5x faster; the negative prompt is IGNORED at cfg 1,
                       so every rule must also be written positively in the prompt).
       mode 'quality': 20 steps, cfg 3.5, negative prompt active."""
    w, h = WAN_SIZES[aspect]
    fast = mode == "fast"
    steps, split, cfg = (4, 2, 1.0) if fast else (20, 10, 3.5)
    hi, lo = ["6", 0], ["7", 0]
    g = {
        "1": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": WAN["clip"], "type": "wan", "device": "default"}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": prompt}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": negative}},
        "5": {"class_type": "VAELoader", "inputs": {"vae_name": WAN["vae"]}},
        "6": {"class_type": "UNETLoader", "inputs": {"unet_name": WAN["high"], "weight_dtype": "default"}},
        "7": {"class_type": "UNETLoader", "inputs": {"unet_name": WAN["low"], "weight_dtype": "default"}},
    }
    if fast:
        g["8"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": hi, "lora_name": WAN["lora_high"], "strength_model": 1.0}}
        g["9"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": lo, "lora_name": WAN["lora_low"], "strength_model": 1.0}}
        hi, lo = ["8", 0], ["9", 0]
    g.update({
        "10": {"class_type": "ModelSamplingSD3", "inputs": {"model": hi, "shift": 5.0}},
        "11": {"class_type": "ModelSamplingSD3", "inputs": {"model": lo, "shift": 5.0}},
        "12": {"class_type": "WanImageToVideo", "inputs": {
            "positive": ["3", 0], "negative": ["4", 0], "vae": ["5", 0], "start_image": ["1", 0],
            "width": w, "height": h, "length": frames, "batch_size": 1}},
        "13": {"class_type": "KSamplerAdvanced", "inputs": {
            "model": ["10", 0], "add_noise": "enable", "noise_seed": seed, "steps": steps, "cfg": cfg,
            "sampler_name": "euler", "scheduler": "simple", "positive": ["12", 0], "negative": ["12", 1],
            "latent_image": ["12", 2], "start_at_step": 0, "end_at_step": split, "return_with_leftover_noise": "enable"}},
        "14": {"class_type": "KSamplerAdvanced", "inputs": {
            "model": ["11", 0], "add_noise": "disable", "noise_seed": seed, "steps": steps, "cfg": cfg,
            "sampler_name": "euler", "scheduler": "simple", "positive": ["12", 0], "negative": ["12", 1],
            "latent_image": ["13", 0], "start_at_step": split, "end_at_step": 10000, "return_with_leftover_noise": "disable"}},
        "15": {"class_type": "VAEDecode", "inputs": {"samples": ["14", 0], "vae": ["5", 0]}},
        "16": {"class_type": "CreateVideo", "inputs": {"images": ["15", 0], "fps": 16}},
        "17": {"class_type": "SaveVideo", "inputs": {"video": ["16", 0], "filename_prefix": prefix, "format": "mp4", "codec": "h264"}},
    })
    return g
