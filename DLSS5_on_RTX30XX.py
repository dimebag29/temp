# -*- coding: utf-8 -*-
"""
画像に「DLSS 5」（NVIDIAニューラルレンダリング、OSS再実装 OpenDLSS-NR）を適用して PNG を保存する。

使い方:
  1. 下の「設定」ブロックに INPUT_IMAGE / OUTPUT_IMAGE を書く
  2. このプログラムを実行する

仕組み:
  OpenDLSS-NR のブラウザ WebGPU ポートを headless Chrome で動かします。
  必要物: Node.js（PATH 上）、Chrome または Edge、このフォルダ内の
  OpenDLSS-NR\（ポート本体）と models\nr\（重み・モデル）。

VRAM に注意:
  解像度に比例して VRAM を使います（4K では数 GB）。空き VRAM が不足すると
  ドライバがシステム RAM とスワップしてフロズンし、Windows の TDR（GPU
  ウォッチドッグ）で実行が落ちます。ローカル LLM が VRAM を常驻させている
  場合は先に解放してください。開始時に空き VRAM を表示します。
"""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

# ============================== 設定 ==============================
# 適用したい画像（必須）
INPUT_IMAGE = r""
# 出力先（存在しないフォルダは自動作成）
OUTPUT_IMAGE = r""
# 0 = 元画像の解像度のまま。1920 などにすると幅を縮小して処理（VRAM 節約）
FIT_WIDTH = 0
# ノイズシード。変えると微かに違う結果になります
SEED = 0
# ---- 効きの強さ（ニューラルレンダリングのconditioningパラメータ）----
# 既定の 1 が「DLSS 5 標準の効き」。2 にするとかなり強くなります。
# TONE: ローカルトーン 0-2（階調・コントラストの調整量）
TONE = 2.0
# STRUCTURE: ローカルストラクチャ 0-2（ディテール/シャープの強調量）
STRUCTURE = 2.0
# SKIN: 肌のストラクチャ -1-2（-1 = マスクに自動追従、おまかせ）
SKIN = -1
# STYLE: 0=オフ 1=Natural 2=Cinematic（軽い色調.Grading。効きを強めるつまみではない）
STYLE = 0
# AUTO_MASK: True = 肌などを守って自動マスク（公式既定）。False にすると
# structure がネットワークへ直接入り、人物なしの画像ではわずかに強くなります
AUTO_MASK = True
# ==================================================================

WORKSPACE = Path(__file__).resolve().parent
PORT_DIR = WORKSPACE / "OpenDLSS-NR" / "ports" / "browser-webgpu"
WEIGHTS_DIR = WORKSPACE / "models" / "nr"
SERVED_INPUT = PORT_DIR / "photo" / "input.png"


def fail(message: str) -> None:
    print(f"[dlss5] エラー: {message}", file=sys.stderr)
    sys.exit(1)


def free_vram_mib():
    """nvidia-smi から空き VRAM（MiB）を取る。無ければ None。"""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        out = subprocess.run(
            [exe, "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=30,
        )
        return int(out.stdout.strip().splitlines()[0].strip())
    except Exception:
        return None


def main() -> None:
    # コマンドライン引数で設定を上書きできる: dlss5_apply.py [入力] [出力] [fit]
    input_image = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(INPUT_IMAGE)
    output_image = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(OUTPUT_IMAGE)
    fit = int(sys.argv[3]) if len(sys.argv) > 3 else FIT_WIDTH

    if not input_image.is_file():
        fail(f"入力画像が見つかりません: {input_image}")
    for path, what in ((PORT_DIR, "OpenDLSS-NR ポート"), (WEIGHTS_DIR, "モデル（models\\nr）")):
        if not path.is_dir():
            fail(f"{what}が見つかりません: {path}")
    if not (PORT_DIR / "tools" / "photo.mjs").is_file():
        fail(f"runner が見つかりません: {PORT_DIR / 'tools' / 'photo.mjs'}")
    node = shutil.which("node")
    if not node:
        fail("Node.js が見つかりません（PATH を確認してください）")

    free = free_vram_mib()
    if free is None:
        print("[dlss5] 空き VRAM を取得できませんでした（nvidia-smi なし）")
    else:
        print(f"[dlss5] 空き VRAM: {free} MiB")
        # 4K（8.3 MP）でのアクティベーションは約 15.4 GiB。解像度に合わせて見積もりする。
        pixels = 3840 * 2160 if fit == 0 else fit * (2160 * fit // 3840)
        need_mib = int(15_800 * pixels / (3840 * 2160)) + 600
        if free < need_mib:
            fail(f"空き VRAM がたりません（必要 約{need_mib:,} MiB / 空き {free:,} MiB）。"
                 "他プロセス（ローカル LLM など）が VRAM を占有しています。"
                 "VRAM を空けるか、FIT_WIDTH で縮小して再実行してください。")

    # サーブする画像としてポートの photo/input.png にコピーする
    SERVED_INPUT.parent.mkdir(parents=True, exist_ok=True)
    if SERVED_INPUT.resolve() != input_image.resolve():
        shutil.copyfile(input_image, SERVED_INPUT)

    output_image.parent.mkdir(parents=True, exist_ok=True)
    clamp = lambda v, lo, hi: max(lo, min(hi, v))
    tone = clamp(float(TONE), 0.0, 2.0)
    structure = clamp(float(STRUCTURE), 0.0, 2.0)
    skin = clamp(float(SKIN), -1.0, 2.0)
    style = int(clamp(float(STYLE), 0.0, 2.0))
    query = (f"warm=0&seed={SEED}&tone={tone}&structure={structure}"
             f"&skin={skin}&style={style}&mask={1 if AUTO_MASK else 0}"
             + (f"&fit={fit}" if fit > 0 else ""))
    cmd = [node, "tools/photo.mjs", str(output_image), query]
    env = dict(os.environ, NR_WEIGHTS=str(WEIGHTS_DIR))

    print(f"[dlss5] 実行: {input_image.name} -> {output_image}  "
          f"(fit={fit or '元解像度'}, seed={SEED}, tone={tone}, structure={structure}, "
          f"skin={skin}, style={style})")
    print("[dlss5] 初回はシェーダコンパイルで数分かかります……")
    started = time.time()
    result = subprocess.run(cmd, cwd=str(PORT_DIR), env=env)
    elapsed = time.time() - started

    if result.returncode != 0:
        fail(f"実行が失敗しました（終了コード {result.returncode}、{elapsed:.0f} 秒）。"
             "上のログを確認してください（「device lost / hung」なら VRAM 不足、"
             "「TDR」ならドライバリセットの可能性）。")
    if not output_image.is_file():
        fail("出力画像が作られませんでした")
    print(f"[dlss5] 完了: {output_image}（{output_image.stat().st_size:,} バイト、{elapsed:.0f} 秒）")


if __name__ == "__main__":
    main()
