# First GPU test — Reflection ("If God is one…"), 2026-12-07

The two Reflection scenes Kling could not animate within the rules (both made a man and a woman touch;
credits ran out before re-rolls) + the same two scenes as Qwen-Image stills, to compare with gpt-image-2.

Run from `manosh-kit/manosh/Manosh/oss/` once the pod is up (see ../README.md):
```
COMFY_URL=https://<podId>-8188.proxy.runpod.net python3 comfy_client.py batch first_test/jobs.json first_test/out
python3 runpod_pod.py stop
```
QC exactly like Kling clips: step through every clip frame-by-frame for any man–woman contact (it often starts
after 1 s), zoom on heads and hems, look for morphing/floating objects. Compare art with `YF_still.jpg`,
`VN_still.jpg` (gpt-image-2) and motion with `kling_reference_YD.mp4` (an approved Kling clip).
Pass → switch the next video to the open-source engine. Fail → note why here; ElevenLabs stays the fallback.
