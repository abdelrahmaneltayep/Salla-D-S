# First GPU test — Reflection ("If God is one…"), 2026-12-07

The two Reflection scenes Kling could not animate within the rules (both made a man and a woman touch;
credits ran out before re-rolls) + the same two scenes as Qwen-Image stills, to compare with gpt-image-2.

Run free on Kaggle (see ../README.md), from `manosh-kit/manosh/Manosh/oss/kaggle/`:
```
python3 kaggle_job.py run ../first_test/jobs.json ../first_test/out --user <kaggle-username>
```
Clips run at 480p by default; `run_log.txt` in the output gives the T4 time per image / clip.
QC exactly like Kling clips: step through every clip frame-by-frame for any man–woman contact (it often starts
after 1 s), zoom on heads and hems, look for morphing/floating objects. Compare art with `YF_still.jpg`,
`VN_still.jpg` (gpt-image-2) and motion with `kling_reference_YD.mp4` (an approved Kling clip).
Pass → switch the next video to the open-source engine. Fail → note why here; ElevenLabs stays the fallback.
