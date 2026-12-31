#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
视频出片 v1.0
====================================================================
把即梦下载回来的分段 mp4 + 透明字幕 PNG，拼成一条 16:9 母版，
再按投放位派生出各自合规的成片。

它替代什么
--------------------------------------------------------------------
替代「在剪映里手工拼一遍，再手工导出三次」这一段。
手工导三次最容易出的错是三份规格不一致，而这些错要到上传时才被平台拒。

⛔ 它不替代剪映：调节奏、配乐、转场、精修仍然在剪映做。
   典型用法是二选一 ——
     A. 用本脚本一把出三个投放位的片子（节奏简单的产品片够用）
     B. 在剪映精修完导出一条 16:9 母版，再用本脚本只做「派生 + 校验」
        （--from-master 母版.mp4）

用法
--------------------------------------------------------------------
    python 视频出片.py 出片配置.yaml
    python 视频出片.py 出片配置.yaml --from-master 剪映导出的母版.mp4
    python 视频出片.py 出片配置.yaml --keep-temp     # 保留中间文件排查用

依赖：ffmpeg / ffprobe（winget install --id Gyan.FFmpeg -e）

退出码：0 全部成片且合规｜1 有成片不合规｜2 配置或依赖问题

作者：坚哥｜跨境者说干货 · 星空的跨境圈子｜Codex亚马逊实战
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import yaml
except ImportError:                                          # pragma: no cover
    sys.exit("[缺依赖] 请先安装：pip install pyyaml")

SPECS_DEFAULT = (Path(__file__).resolve().parent.parent
                 / "templates" / "video_placement_specs.example.yaml")


def need(tool: str) -> None:
    if shutil.which(tool) is None:
        sys.exit(f"[缺依赖] 找不到 {tool}。Windows 安装：\n"
                 f"      winget install --id Gyan.FFmpeg -e")


def run(cmd: list[str], desc: str) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        tail = "\n".join((r.stderr or "").strip().splitlines()[-12:])
        sys.exit(f"[ffmpeg 失败] {desc}\n{tail}")


def probe(path: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json",
                        "-show_format", "-show_streams", str(path)],
                       capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        sys.exit(f"[读不出视频] {path}")
    return json.loads(r.stdout)


def has_audio(path: Path) -> bool:
    return any(s.get("codec_type") == "audio" for s in probe(path).get("streams", []))


def duration(path: Path) -> float:
    return float(probe(path).get("format", {}).get("duration", 0) or 0)


def hex_of(tokens: dict | None, token_name: str, fallback: str = "#000000") -> str:
    if tokens:
        v = (tokens.get("palette") or {}).get(token_name)
        if v:
            return v
    return fallback


# ------------------------------------------------------- 各步骤

def normalize(src: Path, dst: Path, W: int, H: int, fps, pad_hex: str,
              vbr: str, abr: str) -> None:
    """统一到母版规格，并保证有音轨。
    即梦各段的分辨率/帧率/有无音轨可能不一致，不统一就没法 concat。"""
    color = "0x" + pad_hex.lstrip("#")
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=decrease,"
          f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color={color},"
          f"fps={fps},setsar=1,format=yuv420p")
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src)]
    if has_audio(src):
        amap = ["-map", "0:a:0"]
    else:
        # SBV 要求必须有音轨；缺的段补静音，否则 concat 会掉轨
        cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
        amap = ["-map", "1:a:0"]
    cmd += ["-vf", vf, "-map", "0:v:0"] + amap + [
        "-c:v", "libx264", "-preset", "medium", "-b:v", vbr,
        "-c:a", "aac", "-b:a", abr, "-ar", "44100", "-ac", "2",
        "-shortest", str(dst)]
    run(cmd, f"归一化 {src.name}")


def concat(parts: list[Path], dst: Path, tmp: Path) -> None:
    lst = tmp / "concat_list.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-f", "concat", "-safe", "0", "-i", str(lst),
         "-c", "copy", str(dst)], "拼接分段")


def mix_music(src: Path, music: Path, volume: float, dst: Path,
              vbr: str, abr: str) -> None:
    """垫一条贯穿全片的背景音乐。

    为什么这一步几乎是必须的：AAC 编数字静音几乎不耗码率，
    只要片子里有一段是静音（即梦某些段就没有音轨），
    整片的**平均**音频码率就会被拉到 Amazon 的 96kbps 下限以下 ——
    实测 16s 片子含 6s 静音时，即便 -b:a 192k，平均也只有 94kbps。
    调高码率治不好，垫一条连续音乐才治得好。
    """
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-i", str(src), "-stream_loop", "-1", "-i", str(music),
         "-filter_complex",
         f"[1:a]volume={volume}[bed];[0:a][bed]amix=inputs=2:duration=first:"
         f"dropout_transition=0:normalize=0[a]",
         "-map", "0:v", "-map", "[a]",
         "-c:v", "copy", "-c:a", "aac", "-b:a", abr, "-ar", "44100",
         str(dst)], "混入背景音乐")


def derive(master: Path, dst: Path, spec: dict, mode: str, pad_hex: str,
           vbr: str, abr: str, subs: list[dict], base: Path) -> None:
    """按投放位派生：先改画幅，**再**叠该画幅专属的字幕层。

    ⛔ 顺序很重要。早期版本是先把字幕烧进母版再缩放，
    结果竖版里的字幕跟着画面一起被缩小，挤在中间那条带里，
    上下补出来的空带全浪费 —— 那就是「横版加黑边」。
    字幕按画幅分别渲染、派生后再叠，竖版才能把补出来的带用起来。
    """
    TW, TH = spec["width"], spec["height"]
    color = "0x" + pad_hex.lstrip("#")
    info = probe(master)
    v = next(s for s in info["streams"] if s.get("codec_type") == "video")
    sw, sh = int(v["width"]), int(v["height"])
    fps = spec["fps_allowed"][-1]
    dur = float(info.get("format", {}).get("duration", 0) or 0)

    if abs((sw / sh) - (TW / TH)) / (TW / TH) <= 0.02:
        reframe = f"scale={TW}:{TH},setsar=1"
    elif mode == "crop":
        reframe = (f"crop=min(iw\\,ih*{TW}/{TH}):min(ih\\,iw*{TH}/{TW}),"
                   f"scale={TW}:{TH},setsar=1")
    else:
        reframe = (f"scale={TW}:{TH}:force_original_aspect_ratio=decrease,"
                   f"pad={TW}:{TH}:(ow-iw)/2:(oh-ih)/2:color={color},setsar=1")

    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(master)]
    for s in subs:
        p = base / s["png"]
        if not p.exists():
            sys.exit(f"[字幕图不存在] {s['png']}\n"
                     f"  先跑：python 00-工具包基础/scripts/叠字渲染器.py "
                     f"{{产品目录}}/生成报告/overlay_tasks.yaml")
        # ⛔ -loop 1 不能省。单帧 PNG 不 loop 时流很快结束，
        #   overlay 到后半段就无图可画 —— 实测：叠在 1–5s 正常，
        #   叠在 12.5–16s 静默失效，收尾卡直接不出现，且不报任何错。
        cmd += ["-loop", "1", "-i", str(p)]

    chain = [f"[0:v]{reframe}[bg]"]
    cur = "[bg]"
    for i, s in enumerate(subs, start=1):
        out = f"[v{i}]"
        chain.append(f"{cur}[{i}:v]overlay=0:0:"
                     f"enable='between(t,{float(s['start'])},{float(s['end'])})'{out}")
        cur = out
    # ⛔ fps 必须放在所有 overlay **之后**。放前面的话，
    #   -loop 1 的图片输入会把输出帧时序带偏 —— 实测 16.03s 变成 18.07s、
    #   帧率变成 29.335（不在 Amazon 允许列表里），而且不报错。
    chain.append(f"{cur}fps={fps},format=yuv420p[vout]")

    cmd += ["-filter_complex", ";".join(chain), "-map", "[vout]", "-map", "0:a:0",
            "-c:v", "libx264", "-preset", "medium", "-b:v", vbr,
            "-c:a", "aac", "-b:a", abr, "-ar", "44100",
            # 图片输入是无限流，用母版时长显式收尾比 -shortest 更确定
            "-t", f"{dur:.3f}", "-movflags", "+faststart", str(dst)]
    run(cmd, f"派生 {dst.name}")


def subs_for(spec: dict, cfg_subs) -> list[dict]:
    """按投放位画幅挑对应的字幕集。
    支持两种写法：按 canvas 分组的 dict，或旧的扁平 list（当作 16:9）。"""
    if not cfg_subs:
        return []
    if isinstance(cfg_subs, list):
        return cfg_subs if spec["aspect_ratio"] == "16:9" else []
    key = {"16:9": "video_16x9", "9:16": "video_9x16"}.get(spec["aspect_ratio"])
    return cfg_subs.get(key, []) if key else []


# ------------------------------------------------------- 入口

def main() -> None:
    ap = argparse.ArgumentParser(description="视频出片：分段 + 字幕 → 母版 → 各投放位成片")
    ap.add_argument("config", help="出片配置 YAML")
    ap.add_argument("--from-master", help="跳过拼接，直接用剪映导出的母版派生")
    ap.add_argument("--keep-temp", action="store_true", help="保留中间文件")
    args = ap.parse_args()

    need("ffmpeg"); need("ffprobe")

    cfg_path = Path(args.config).resolve()
    if not cfg_path.exists():
        sys.exit(f"[配置不存在] {cfg_path}")
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    base = cfg_path.parent

    sp = Path(cfg["specs"]) if cfg.get("specs") else SPECS_DEFAULT
    if not sp.is_absolute():
        sp = (base / sp).resolve()
    if not sp.exists():
        sys.exit(f"[规格文件不存在] {sp}")
    specs = yaml.safe_load(sp.read_text(encoding="utf-8"))

    tokens = None
    if cfg.get("style_tokens"):
        tp = base / cfg["style_tokens"]
        if tp.exists():
            tokens = yaml.safe_load(tp.read_text(encoding="utf-8"))

    m = cfg.get("master", {})
    W, H = int(m.get("width", 1920)), int(m.get("height", 1080))
    fps = m.get("fps", 30)
    # 音频默认给到 192k：AAC 对静音段几乎不耗码率，片子里只要有安静的段落，
    # 平均码率就会被拉低到 Amazon 的 96kbps 下限以下。给足余量。
    vbr, abr = m.get("video_bitrate", "6M"), m.get("audio_bitrate", "192k")

    vd = specs.get("vertical_derivation", {})
    mode = vd.get("mode", "pad")
    pad_hex = hex_of(tokens, vd.get("pad_color_token", "plate_bg"), "#000000")

    outdir = base / cfg.get("output_dir", "video_exports")
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="出片_"))

    try:
        # ---------- 母版 ----------
        if args.from_master:
            master = Path(args.from_master)
            if not master.is_absolute():
                master = base / master
            if not master.exists():
                sys.exit(f"[母版不存在] {master}")
            print(f"母版：直接用 {master.name}"
                  f"（{duration(master):.1f}s）—— 跳过拼接与字幕\n")
        else:
            clips = [base / c["file"] for c in cfg.get("clips", [])]
            missing = [c for c in clips if not c.exists()]
            if missing:
                sys.exit("[分段缺失]\n" + "\n".join(f"  {c}" for c in missing))
            if not clips:
                sys.exit("[没有分段] 配置里 clips 为空；"
                         "若要用剪映母版请加 --from-master")

            print(f"归一化 {len(clips)} 段 → {W}x{H} @{fps}fps")
            norm, silent = [], []
            for i, c in enumerate(clips):
                if not has_audio(c):
                    silent.append(c.name)
                d = tmp / f"norm_{i:02d}.mp4"
                normalize(c, d, W, H, fps, pad_hex, vbr, abr)
                print(f"  ✓ {c.name}" + ("  （无音轨，已补静音）" if c.name in silent else ""))
                norm.append(d)

            joined = tmp / "concat.mp4"
            concat(norm, joined, tmp)
            print(f"拼接完成 {duration(joined):.1f}s")

            # ---------- 背景音乐 ----------
            mus = cfg.get("music") or {}
            if mus.get("file"):
                mp = base / mus["file"]
                if not mp.exists():
                    sys.exit(f"[背景音乐不存在] {mus['file']}")
                mixed = tmp / "mixed.mp4"
                mix_music(joined, mp, float(mus.get("volume", 0.18)), mixed, vbr, abr)
                joined = mixed
                print(f"背景音乐已垫入（音量 {mus.get('volume', 0.18)}）")
            elif silent:
                print(f"\n  ⚠️  有 {len(silent)} 段没有音轨："
                      f"{', '.join(silent)}")
                print("      这些段会成为数字静音，把整片的**平均**音频码率拉低，")
                print("      很可能低于 Amazon 的 96kbps 下限而被拒。")
                print("      解法：在配置里加 music: 垫一条贯穿全片的背景音乐"
                      "（SBV 本来也要求有音轨）。\n")

            # ⛔ 母版**不烧字幕** —— 字幕在派生之后按各自画幅叠，
            #    否则竖版的字会跟着画面一起被缩小。
            master = joined
            keep = outdir / cfg.get("master_filename", "master__16x9.mp4")
            shutil.copy(master, keep)
            print(f"母版留档（无字幕）→ {keep.name}\n")

        # ---------- 派生 ----------
        made = []
        for o in cfg.get("outputs", []):
            key = o["placement"]
            spec = specs["placements"].get(key)
            if spec is None:
                sys.exit(f"[未知投放位] {key}")
            if spec.get("enabled") is False:
                print(f"  – {key} 已停用（enabled: false），跳过")
                continue
            dst = outdir / o.get("file", f"{cfg.get('slug','video')}__{key}.mp4")
            subs = subs_for(spec, cfg.get("subtitles"))
            derive(master, dst, spec, mode, pad_hex, vbr, abr, subs, base)
            print(f"  ✓ {dst.name}  [{key}]  {spec['aspect_ratio']} "
                  f"{spec['width']}x{spec['height']}  字幕 {len(subs)} 层")
            made.append(dst)

        if not made:
            print("\n没有产出任何成片 —— 检查配置里的 outputs")
            sys.exit(2)

        # ---------- 校验 ----------
        # 先 flush，否则子进程的输出会插到本脚本的日志前面，读起来是倒的
        print("\n" + "=" * 60, flush=True)
        sys.stdout.flush()
        checker = Path(__file__).resolve().parent / "视频规格校验.py"
        r = subprocess.run([sys.executable, str(checker), str(outdir),
                            "--specs", str(sp)],
                           text=True, encoding="utf-8", errors="replace")
        sys.exit(r.returncode)

    finally:
        if args.keep_temp:
            print(f"\n中间文件保留在 {tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
