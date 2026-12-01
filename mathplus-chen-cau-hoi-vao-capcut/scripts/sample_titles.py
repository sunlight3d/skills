#!/usr/bin/env python3
"""Hỗ trợ tìm mốc bắt đầu từng câu: cắt dải tiêu đề (đầu bảng, nơi thầy viết "Câu N: ...")
của video trên timeline CapCut theo từng bước giây, ghép thành các ảnh contact-sheet để xem.

  python3 sample_titles.py --project "Toán 11-..." --step 20            # quét toàn bộ
  python3 sample_titles.py --project "..." --from 170 --to 185 --step 1  # soi chi tiết 1 mốc
In ra: đường dẫn từng sheet + danh sách mốc thời gian (giây trên timeline) theo thứ tự từ trên xuống.
Mốc Câu N = giây đầu tiên mà dải tiêu đề đổi sang "Câu N" (lúc sang bảng mới).
"""
import argparse, json, os, subprocess, tempfile

DRAFTS = os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--step", type=float, default=20)
    ap.add_argument("--from", dest="t0", type=float, default=0)
    ap.add_argument("--to", dest="t1", type=float, default=None)
    ap.add_argument("--strip", type=int, default=150, help="Chiều cao dải đầu video (px, video 1080p)")
    ap.add_argument("--per-sheet", type=int, default=10)
    ap.add_argument("--out")
    a = ap.parse_args()

    proj = a.project if os.path.exists(os.path.join(a.project, "draft_info.json")) else os.path.join(DRAFTS, a.project)
    d = json.load(open(os.path.join(proj, "draft_info.json"), encoding="utf-8"))
    vids = {v["id"]: v for v in d["materials"]["videos"]}
    track = next(t for t in d["tracks"] if t["type"] == "video" and vids.get(t["segments"][0]["material_id"], {}).get("type") != "photo")
    out = a.out or tempfile.mkdtemp(prefix="titles_")
    os.makedirs(out, exist_ok=True)

    frames = []  # (timeline_sec, path)
    for s in track["segments"]:
        tl0 = s["target_timerange"]["start"] / 1e6
        dur = s["target_timerange"]["duration"] / 1e6
        src0 = s["source_timerange"]["start"] / 1e6
        path = vids[s["material_id"]]["path"]
        t = max(a.t0, tl0)
        end = min(a.t1 if a.t1 is not None else tl0 + dur, tl0 + dur)
        while t < end:
            fp = os.path.join(out, f"t_{t:08.2f}.jpg")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{src0 + t - tl0:.3f}", "-i", path,
                            "-frames:v", "1", "-vf", f"crop=iw:{a.strip}:0:0,scale=1280:-1", fp])
            if os.path.exists(fp):
                frames.append((t, fp))
            t += a.step
    for i in range(0, len(frames), a.per_sheet):
        chunk = frames[i:i + a.per_sheet]
        lst = os.path.join(out, "list.txt")
        with open(lst, "w") as f:
            for _, fp in chunk:
                f.write(f"file '{fp}'\nduration 1\n")
        sheet = os.path.join(out, f"sheet_{i // a.per_sheet:02d}.jpg")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                        "-vf", f"tile=1x{len(chunk)}", "-frames:v", "1", sheet])
        print(sheet)
        for k, (t, _) in enumerate(chunk):
            print(f"   hàng {k + 1}: {t:.2f}s")


if __name__ == "__main__":
    main()
