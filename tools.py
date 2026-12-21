"""Helper for the render workflow.
  python3 tools.py plan N        -> prints a JSON list of N frame ranges (for the job matrix)
  python3 tools.py video [--voice]  -> frames/*.png + script.txt -> final.mp4
"""
import json, math, os, subprocess, sys

cfg = json.load(open("shots.json"))
FPS = cfg["fps"]
TOTAL = int(round(cfg["shots"][-1]["t1"] * FPS))


def plan(n):
    n = max(1, min(int(n), TOTAL))
    size = math.ceil(TOTAL / n)
    out, s = [], 1
    while s <= TOTAL:
        e = min(s + size - 1, TOTAL)
        out.append({"start": s, "end": e})
        s = e + 1
    print(json.dumps(out))


def ts(t):
    return f"{int(t // 3600):02}:{int(t % 3600 // 60):02}:{int(t % 60):02},{int((t % 1) * 1000):03}"


def probe_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def video(voice):
    dur = TOTAL / FPS
    text = open("script.txt").read().strip()
    words = text.split()
    have_vo = False
    cap_dur = dur
    if voice:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "edge-tts"], check=True)
        subprocess.run([sys.executable, "-m", "edge_tts", "--voice", cfg.get("voice", "en-US-GuyNeural"),
                        "--text", text, "--write-media", "vo.mp3"], check=True)
        have_vo = True
        cap_dur = min(probe_duration("vo.mp3"), dur)  # captions follow the voice length
    srt = ""
    for i, w in enumerate(words):  # one word at a time
        srt += f"{i + 1}\n{ts(cap_dur * i / len(words))} --> {ts(cap_dur * (i + 1) / len(words))}\n{w}\n\n"
    open("caps.srt", "w").write(srt)

    style = "Alignment=2,MarginV=63,FontSize=11,Bold=1,Outline=2,Shadow=1"
    cmd = ["ffmpeg", "-y", "-framerate", str(FPS), "-i", "frames/f_%04d.png"]
    if have_vo:
        cmd += ["-i", "vo.mp3", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-vf", f"subtitles=caps.srt:force_style='{style}'", "-t", f"{dur:.3f}",
            "-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", "final.mp4"]
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    if sys.argv[1] == "plan":
        plan(sys.argv[2])
    elif sys.argv[1] == "video":
        video("--voice" in sys.argv)
