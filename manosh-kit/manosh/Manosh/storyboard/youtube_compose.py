# YouTube (16:9) cinematic storyboard: overlays the Manosh widescreen subtitles, corner handle and endcard on a
# 1920x1080 base (built with storyboard_hybrid.py ... 1920 1080 30) and lays Menna's cleaned voice under it.
# Usage: python3 youtube_compose.py <config.json>
# config: {"base": "base_yt.mp4", "voice": "voice_clean.wav", "out": "Name_YouTube_1080.mp4",
#          "subs": [[start, end, "text with {{gold}}word{{/gold}}"], ...], "work": "yt_work"}
import json, os, subprocess, sys
K = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))           # .../Manosh
T = f"{K}/templates"; FPS = 30; END = 3.0; XF = 0.7
cfg = json.load(open(sys.argv[1])); W = cfg.get("work", "yt_work"); os.makedirs(W, exist_ok=True)
subs = cfg["subs"]
dur = lambda p: float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                                     capture_output=True, text=True).stdout)
# 1) render overlays (transparent 1920x1080 PNGs)
pairs = []
for i, (_, _, t) in enumerate(subs):
    subprocess.run(["node", f"{T}/subtitle_yt.js", f"{W}/s{i:03d}.html", t], check=True, stdout=subprocess.DEVNULL)
    pairs += [f"{W}/s{i:03d}.html", f"{W}/s{i:03d}.png"]
pairs += [f"{T}/watermark_yt.html", f"{W}/wm.png", f"{T}/endcard_yt.html", f"{W}/end.png"]
js = ("const {chromium}=require('playwright'),path=require('path');(async()=>{const a=process.argv.slice(1);"
      "const b=await chromium.launch();const p=await b.newPage({viewport:{width:1920,height:1080}});"
      "for(let i=0;i<a.length;i+=2){await p.goto('file://'+path.resolve(a[i]));await p.evaluate(()=>document.fonts.ready);"
      "await p.waitForTimeout(60);await p.screenshot({path:a[i+1],omitBackground:true});}await b.close();})();")
subprocess.run(["node", "-e", js, *pairs], check=True)
# 2) composite: base -> pills (fade 0.14 s + 60 px slide-up 0.16 s, fade-out 0.12 s) -> handle -> endcard (xfade smoothup)
vd = dur(cfg["voice"]); base_d = dur(cfg["base"]); body = min(vd, base_d) + 0.4; tot = body + END - XF
inputs = ["-t", f"{body:.3f}", "-i", cfg["base"]]; fc = [f"[0:v]fps={FPS},format=yuv420p,settb=1/{FPS}[b]"]; cur, n = "b", 1
for i, (s, e, _) in enumerate(subs):
    inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{body:.3f}", "-i", f"{W}/s{i:03d}.png"]
    fc.append(f"[{n}:v]format=rgba,fade=t=in:st={s:.2f}:d=0.14:alpha=1,fade=t=out:st={max(s, e - 0.12):.2f}:d=0.12:alpha=1[p{i}]")
    fc.append(f"[{cur}][p{i}]overlay=0:'if(lt(t-{s:.2f},0.16),60*(1-(t-{s:.2f})/0.16),0)':enable='between(t,{s:.2f},{e:.2f})'[o{i}]")
    cur = f"o{i}"; n += 1
inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{body:.3f}", "-i", f"{W}/wm.png"]
fc.append(f"[{cur}][{n}:v]overlay=0:0,format=yuv420p,settb=1/{FPS}[vw]"); n += 1
inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{END:.2f}", "-i", f"{W}/end.png"]
fc.append(f"[{n}:v]format=yuv420p,fps={FPS},settb=1/{FPS}[ec]"); n += 1
fc.append(f"[vw][ec]xfade=transition=smoothup:duration={XF}:offset={body - XF:.3f}[v]")
inputs += ["-i", cfg["voice"]]
fc.append(f"[{n}:a]aresample=48000,apad,atrim=0:{tot:.3f},afade=t=out:st={vd - 0.3:.2f}:d=0.6[a]")
open(f"{W}/graph.txt", "w").write(";\n".join(fc))
subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex_script", f"{W}/graph.txt", "-map", "[v]", "-map", "[a]",
                "-t", f"{tot:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", cfg["out"]], check=True)
print("youtube ->", cfg["out"], f"{tot:.2f}s")
