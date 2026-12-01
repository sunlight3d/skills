#!/usr/bin/env python3
"""Chèn đề bài (chữ đen nền trắng) vào dự án CapCut, ngay dưới video.

Ví dụ:
  python3 insert_questions.py --project "Toán 11-Ôn tập hình học không gian 01" \
      --docx "/path/de.docx" --starts "1=0,2=178,3=396.883,4=647.483,5=870.967"
  # --docx cũng nhận link Google Drive/Docs (cần CLI `gdrive`).
"""
import argparse, copy, html, json, os, re, shutil, subprocess, sys, tempfile, time, uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from docx_questions import parse_questions

DRAFTS = os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")
CHROMES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Vivaldi.app/Contents/MacOS/Vivaldi",
]

CSS = """
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1920px;height:1080px;background:transparent;overflow:hidden;
 font-family:"Times New Roman","Liberation Serif",Georgia,serif}
.wrap{position:absolute;left:0;right:0;bottom:0;padding:0 14px 4px 14px}
.card{background:#fff;color:#000;border:1.5px solid #333;border-radius:8px;padding:6px 18px;
 box-shadow:0 2px 10px rgba(0,0,0,.16);font-size:%(fs)spx;line-height:1.22;text-wrap:pretty}
.part{margin-top:2px}.ip{margin-right:28px}
.lab{font-weight:700}
.bar{border-top:1.9px solid #000;display:inline-block;line-height:1}
.frac{display:inline-block;vertical-align:middle;text-align:center;margin:0 2px}
.frac .num{display:block;border-bottom:1.5px solid #000;padding:0 2px;line-height:1.1}
.frac .den{display:block;padding:0 2px;line-height:1.1}
.hat{position:relative;display:inline-block}
.hat::after{content:"^";position:absolute;left:0;right:0;top:-.45em;text-align:center}
"""


def die(msg):
    sys.exit("❌ " + msg)


def log(msg):
    print(msg, flush=True)


def get_docx(src):
    if re.match(r"^https?://", src):
        m = re.search(r"/d/([A-Za-z0-9_-]+)", src) or re.search(r"[?&]id=([A-Za-z0-9_-]+)", src)
        if not m:
            die("Không tách được file ID từ link Drive")
        out = os.path.join(tempfile.mkdtemp(), "de.docx")
        r = subprocess.run(["gdrive", "readonly", "download", m.group(1), "--out", out])
        if r.returncode or not os.path.exists(out):
            die("Tải file từ Drive thất bại (kiểm tra `gdrive` đã đăng nhập chưa)")
        return out
    p = os.path.expanduser(src)
    if not os.path.exists(p):
        die(f"Không thấy file Word: {p}")
    return p


def card_html(q, fs, inline_limit):
    stmt_plain = len(re.sub(r"<[^>]+>", "", q["statement"]))
    parts = q["parts"]
    plain_lens = [len(re.sub(r"<[^>]+>", "", p)) for p in parts]
    total_chars = stmt_plain + sum(plain_lens)
    # Tự co nhẹ cỡ chữ nếu đề quá dài (vd Câu 9 > 350 ký tự) để tránh che chữ dưới bảng
    if total_chars >= 350 and fs >= 28:
        eff_fs = max(24, fs - 4)
    elif total_chars >= 310 and fs >= 28:
        eff_fs = max(25, fs - 2)
    else:
        eff_fs = fs
    stmt = f'<div><span class="lab">Câu {q["num"]}.</span> {q["statement"]}</div>'
    if 1 < len(parts) <= 3 and (sum(plain_lens) <= inline_limit or total_chars >= 350):
        body = '<div class="part">' + "".join(f'<span class="ip">{p}</span>' for p in parts) + "</div>"
    elif len(parts) == 3 and (plain_lens[1] + plain_lens[2]) <= inline_limit:
        body = (f'<div class="part">{parts[0]}</div>'
                f'<div class="part"><span class="ip">{parts[1]}</span><span class="ip">{parts[2]}</span></div>')
    else:
        body = "".join(f'<div class="part">{p}</div>' for p in parts)
    return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS % {"fs": eff_fs}}</style></head>'
            f'<body><div class="wrap"><div class="card">{stmt}{body}</div></div></body></html>')


def render_png(chrome, html_text, out_png):
    tmp = tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8")
    tmp.write(html_text)
    tmp.close()
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--default-background-color=00000000",
                    "--hide-scrollbars", "--window-size=1920,1080", f"--screenshot={out_png}",
                    f"file://{tmp.name}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    os.unlink(tmp.name)
    if not os.path.exists(out_png):
        die("Chrome không tạo được ảnh overlay")


def parse_starts(s):
    res = {}
    for item in s.split(","):
        item = item.strip()
        if not item:
            continue
        k, v = item.split("=")
        res[int(k)] = float(v)
    return res


def uid():
    return str(uuid.uuid4()).upper()


def quit_capcut():
    if subprocess.run(["pgrep", "-x", "CapCut"], capture_output=True).returncode != 0:
        return
    subprocess.run(["osascript", "-e", 'tell application "CapCut" to quit'], capture_output=True)
    for _ in range(40):
        if subprocess.run(["pgrep", "-x", "CapCut"], capture_output=True).returncode != 0:
            return
        time.sleep(0.5)
    die("CapCut chưa thoát, hãy đóng CapCut rồi chạy lại")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True, help="Tên dự án CapCut (hoặc đường dẫn thư mục dự án)")
    ap.add_argument("--docx", required=True, help="File Word chứa câu hỏi (đường dẫn hoặc link Drive)")
    ap.add_argument("--starts", help='Giây bắt đầu từng câu trên timeline, vd "1=0,2=178,3=396.9". Câu 1 mặc định = 0')
    ap.add_argument("--only", help="Chỉ làm các câu này, vd 1,2")
    ap.add_argument("--font-size", type=int, default=29)
    ap.add_argument("--inline-limit", type=int, default=150, help="Tổng ký tự tối đa để xếp a), b) cùng 1 dòng")
    ap.add_argument("--out-dir", help="Thư mục lưu ảnh overlay (mặc định <thư mục video>/overlays)")
    ap.add_argument("--keep-existing", action="store_true", help="Giữ nguyên các overlay đã chèn; bỏ qua khoảng thời gian đã có ảnh")
    ap.add_argument("--render-only", action="store_true", help="Chỉ tạo ảnh overlay, không sửa CapCut")
    ap.add_argument("--no-restart", action="store_true", help="Không mở lại CapCut sau khi xong")
    a = ap.parse_args()

    chrome = next((c for c in CHROMES if os.path.exists(c)), None)
    if not chrome:
        die("Cần cài Google Chrome (hoặc Chromium/Edge/Vivaldi) để dựng ảnh overlay")

    questions = parse_questions(get_docx(a.docx))
    if a.only:
        keep = {int(x) for x in a.only.split(",")}
        questions = [q for q in questions if q["num"] in keep]
    if not questions:
        die("Không tìm thấy câu hỏi nào trong file Word")
    log(f"📄 Tìm thấy {len(questions)} câu: {[q['num'] for q in questions]}")

    proj = a.project if os.path.exists(os.path.join(a.project, "draft_info.json")) else os.path.join(DRAFTS, a.project)
    info_p = os.path.join(proj, "draft_info.json")
    if not os.path.exists(info_p):
        die(f"Không thấy dự án CapCut: {proj}")
    with open(info_p, encoding="utf-8") as f:
        draft = json.load(f)

    vids = {v["id"]: v for v in draft["materials"]["videos"]}
    main_track = next((t for t in draft["tracks"] if t["type"] == "video" and t["segments"]
                       and vids.get(t["segments"][0]["material_id"], {}).get("type") != "photo"), None)
    if not main_track:
        die("Không thấy track video chính trong dự án")
    total_us = max(s["target_timerange"]["start"] + s["target_timerange"]["duration"] for s in main_track["segments"])
    first_media = vids[main_track["segments"][0]["material_id"]]["path"]
    out_dir = a.out_dir or os.path.join(os.path.dirname(first_media), "overlays")
    os.makedirs(out_dir, exist_ok=True)

    # ---- 1. Dựng ảnh overlay
    pngs = {}
    for q in questions:
        out = os.path.join(out_dir, f"cau_{q['num']:02d}.png")
        render_png(chrome, card_html(q, a.font_size, a.inline_limit), out)
        pngs[q["num"]] = out
        log(f"🖼  Câu {q['num']} -> {out}")
    if a.render_only:
        return

    # ---- 2. Mốc thời gian
    starts = parse_starts(a.starts) if a.starts else {}
    nums = [q["num"] for q in questions]
    if nums[0] not in starts:
        starts[nums[0]] = 0.0
    plan = [(n, starts[n]) for n in nums if n in starts]
    skipped = [n for n in nums if n not in starts]
    if skipped:
        log(f"⚠️  Bỏ qua câu {skipped} vì thiếu mốc trong --starts")
    plan.sort(key=lambda x: x[1])
    if not plan:
        die("Cần --starts")
    intervals = []
    for i, (n, st) in enumerate(plan):
        en = plan[i + 1][1] if i + 1 < len(plan) else total_us / 1e6
        if en <= st:
            die(f"Mốc câu {n} không hợp lệ ({st}s >= {en}s)")
        intervals.append((n, int(round(st * 1e6)), int(round(en * 1e6))))

    # ---- 3. Sửa draft (đóng CapCut trước)
    quit_capcut()
    backup = os.path.join(proj, ".backup_before_overlay")
    os.makedirs(backup, exist_ok=True)
    for fn in ("draft_info.json", "draft_meta_info.json", "draft_virtual_store.json"):
        if os.path.exists(os.path.join(proj, fn)):
            shutil.copy2(os.path.join(proj, fn), os.path.join(backup, fn))
    with open(info_p, encoding="utf-8") as f:
        draft = json.load(f)  # đọc lại sau khi CapCut đã lưu/thoát
    mats = draft["materials"]

    old = set()
    existing_track = None
    existing_spans = []
    vids_now = {v["id"]: v for v in mats["videos"]}
    if a.keep_existing:
        for t in draft["tracks"]:
            if t["id"] != main_track["id"] and t["type"] == "video" and any(
                vids_now.get(s["material_id"], {}).get("type") == "photo" for s in t["segments"]
            ):
                existing_track = t
                for s in t["segments"]:
                    tr = s["target_timerange"]
                    existing_spans.append((tr["start"], tr["start"] + tr["duration"]))
                break
        filtered = []
        for n, st, en in intervals:
            for est, een in existing_spans:
                if abs(st - een) <= 100_000:
                    st = een
            if any(min(en, een) - max(st, est) > 100_000 for est, een in existing_spans):
                log(f"⏭  Câu {n} ({st/1e6:.2f}s→{en/1e6:.2f}s) đã có ảnh trên timeline, giữ nguyên")
            else:
                filtered.append((n, st, en))
        intervals = filtered
        if not intervals:
            log("ℹ️  Tất cả khoảng thời gian đã có overlay, không cần chèn thêm.")
            if not a.no_restart:
                subprocess.run(["open", "-a", "CapCut"])
            return
    else:
        # gỡ overlay cũ (idempotent)
        old = {v["id"] for v in mats["videos"] if v.get("type") == "photo" and str(v.get("material_name", "")).startswith("cau_")}
        drop_refs = set()
        for t in draft["tracks"]:
            keep = []
            for s in t["segments"]:
                if s["material_id"] in old:
                    drop_refs.update(s.get("extra_material_refs", []))
                else:
                    keep.append(s)
            t["segments"] = keep
        draft["tracks"] = [t for t in draft["tracks"] if t["segments"]]
        mats["videos"] = [v for v in mats["videos"] if v["id"] not in old]
        for k in ("speeds", "placeholder_infos", "canvases", "sound_channel_mappings", "material_colors", "loudnesses", "vocal_separations"):
            mats[k] = [x for x in mats.get(k, []) if x.get("id") not in drop_refs]

    main_track = next(t for t in draft["tracks"] if t["id"] == main_track["id"])
    tpl_mat = copy.deepcopy(next(v for v in mats["videos"] if v["id"] == main_track["segments"][0]["material_id"]))
    tpl_seg = copy.deepcopy(main_track["segments"][0])
    tpl_color = copy.deepcopy(mats["material_colors"][0]) if mats.get("material_colors") else None

    segs, meta_new, vs_new = [], [], []
    now_s = int(time.time())
    for n, st, en in intervals:
        mid = uid()
        m = copy.deepcopy(tpl_mat)
        m.update({"id": mid, "type": "photo", "path": pngs[n], "material_name": os.path.basename(pngs[n]),
                  "has_audio": False, "duration": 10_800_000_000, "width": 1920, "height": 1080})
        mats["videos"].append(m)
        sp, ph, cv, sc, mc, ld, vs = [uid() for _ in range(7)]
        mats["speeds"].append({"id": sp, "type": "speed", "mode": 0, "speed": 1.0, "curve_speed": None})
        mats["placeholder_infos"].append({"id": ph, "type": "placeholder_info", "meta_type": "none", "res_path": "", "res_text": "", "error_path": "", "error_text": ""})
        mats["canvases"].append({"id": cv, "type": "canvas_color", "color": "", "blur": 0.0, "image": "", "album_image": "", "image_id": "", "image_name": "", "source_platform": 0, "team_id": ""})
        mats["sound_channel_mappings"].append({"id": sc, "type": "none", "audio_channel_mapping": 0, "is_config_open": False})
        col = copy.deepcopy(tpl_color) if tpl_color else {"is_color_clip": False, "is_gradient": False, "solid_color": "", "gradient_colors": [], "gradient_percents": [], "gradient_angle": 90.0, "width": 0.0, "height": 0.0}
        col["id"] = mc
        mats["material_colors"].append(col)
        mats["loudnesses"].append({"id": ld, "enable": False, "time_range": None, "file_id": "", "target_loudness": 0.0, "loudness_param": None})
        mats["vocal_separations"].append({"id": vs, "type": "vocal_separation", "choice": 0, "removed_sounds": [], "time_range": None, "production_path": "", "final_algorithm": "", "enter_from": ""})
        seg = copy.deepcopy(tpl_seg)
        seg.update({"id": uid(), "material_id": mid, "volume": 1.0, "last_nonzero_volume": 1.0,
                    "source_timerange": {"start": 0, "duration": en - st},
                    "target_timerange": {"start": st, "duration": en - st},
                    "uniform_scale": {"on": True, "value": 1.0},
                    "extra_material_refs": [sp, ph, cv, sc, mc, ld, vs],
                    "render_index": 100, "track_render_index": 1,
                    "clip": {"scale": {"x": 1.0, "y": 1.0}, "rotation": 0.0, "transform": {"x": 0.0, "y": 0.0},
                             "flip": {"vertical": False, "horizontal": False}, "alpha": 1.0}})
        segs.append(seg)
        meta_new.append({"ai_group_type": "", "create_time": now_s, "duration": 5000000, "enter_from": 0,
                         "extra_info": os.path.basename(pngs[n]), "file_Path": pngs[n], "height": 1080, "id": mid,
                         "import_time": now_s, "import_time_ms": now_s * 1000, "item_source": 1, "md5": "",
                         "metetype": "photo", "roughcut_time_range": {"duration": -1, "start": -1},
                         "sub_time_range": {"duration": -1, "start": -1}, "type": 0, "width": 1920})
        vs_new.append({"child_id": mid, "parent_id": ""})

    if existing_track is not None:
        existing_track["segments"].extend(segs)
        existing_track["segments"].sort(key=lambda s: s["target_timerange"]["start"])
    else:
        draft["tracks"].append({"id": uid(), "type": "video", "flag": 0, "attribute": 0, "name": "", "is_default_name": True, "segments": segs})
    now_us = int(time.time() * 1_000_000)
    draft["update_time"] = now_us

    targets = [info_p, info_p + ".bak"]
    tl_id = None
    pj = os.path.join(proj, "Timelines", "project.json")
    if os.path.exists(pj):
        tl_id = json.load(open(pj, encoding="utf-8")).get("main_timeline_id")
    if tl_id:
        tl = os.path.join(proj, "Timelines", tl_id)
        targets += [os.path.join(tl, "draft_info.json"), os.path.join(tl, "draft_info.json.bak")]
    for t in targets:
        if os.path.isdir(os.path.dirname(t)):
            with open(t, "w", encoding="utf-8") as f:
                json.dump(draft, f, ensure_ascii=False)

    meta_p = os.path.join(proj, "draft_meta_info.json")
    if os.path.exists(meta_p):
        meta = json.load(open(meta_p, encoding="utf-8"))
        for dm in meta.get("draft_materials", []):
            if dm.get("type") == 0:
                dm["value"] = [x for x in dm["value"] if x.get("id") not in old] + meta_new
                break
        meta["tm_draft_modified"] = now_us
        json.dump(meta, open(meta_p, "w", encoding="utf-8"), ensure_ascii=False)
    vs_p = os.path.join(proj, "draft_virtual_store.json")
    if os.path.exists(vs_p):
        vs = json.load(open(vs_p, encoding="utf-8"))
        for e in vs.get("draft_virtual_store", []):
            if e.get("type") == 1:
                e["value"] = [x for x in e["value"] if x.get("child_id") not in old] + vs_new
                break
        json.dump(vs, open(vs_p, "w", encoding="utf-8"), ensure_ascii=False)
    rm_p = os.path.join(DRAFTS, "root_meta_info.json")
    if os.path.exists(rm_p):
        rm = json.load(open(rm_p, encoding="utf-8"))
        for it in rm.get("all_draft_store", []):
            if it.get("draft_fold_path") == proj or it.get("draft_name") == os.path.basename(proj):
                it["tm_draft_modified"] = now_us
        json.dump(rm, open(rm_p, "w", encoding="utf-8"), ensure_ascii=False)

    log("✅ Đã chèn overlay vào dự án: " + os.path.basename(proj))
    for n, st, en in intervals:
        log(f"   Câu {n}: {st/1e6:.3f}s → {en/1e6:.3f}s")
    log(f"💾 Bản sao lưu: {backup}")
    if not a.no_restart:
        subprocess.run(["open", "-a", "CapCut"])
        log("🚀 Đã mở lại CapCut")


if __name__ == "__main__":
    main()
