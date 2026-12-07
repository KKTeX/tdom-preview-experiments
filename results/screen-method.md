# Live-view measurements on the M4 MacBook Air / M4実機のプレビュー測定

## Measurement

The experimental unit is a document–edit pair. Six English article fixtures cross layout with the presence of a box. Each receives the four child-file edits in `prepare.py`. The main series assigns all five configurations to each pair and shuffles the resulting 120 trials with seed 20261207. A fresh viewer opens the restored project for each trial. The server persists across trials. This is a first edit after project reopen, with ordinary OS caches. It is not a cold OS boot.

Measurements use the pinned TDOM engine and the Chrome embed viewer on the Mac specified in the [reference pilot](reference-pilot.md). The viewer's source is instrumented through an HTTP response override. All configurations use the same instrumented sources. Node loads the narrow backend hooks in `trial_hooks.mjs`. The source checkout remains pinned. The shipping chain is disabled in the main series so its independently generated pages do not silently supply a fourth path.

| Configuration | Intervention after the original paper is available |
|---|---|
| Full | Native viewer and normal generation paths, with the common resource limits. |
| No provisional | Hold a provisional page transaction until it contains newly versioned, non-stale, non-held chunk art. Then allow the ordinary page commit. Shared layout and the other content on the admitted page are retained. |
| No patch | Stop new jobs at the resident render queue. For a new chunk version requested by the viewer, serve its original artwork or an empty SVG if there was no original. Shared lower-level typesetting and alternate art production can still run. |
| No canonical | Stop scheduling post-edit canonical compilation. Keep the last canonical result for an explicit ensure request. Verify the last canonical revision against the accepted edit. |
| Canonical only | Switch the viewer to its canonical surface and disable the resident render queue. Layout shared with the engine can still run. |

The “no provisional” condition tests *waiting for a new exact chunk before committing the page*. The chunk can share the page with provisional material. It does not establish the runtime of an engine from which provisional typesetting has been deleted. A canonical-anchor document can bypass the provisional commit gate altogether. Accordingly, gate counts and the native presentation policy accompany every measurement. The “no patch” condition isolates delivery of new chunk artwork while changing one production queue. It is not a benchmark of eliminating every backend job capable of producing art.

The viewport covers seven 420 × 594 CSS-pixel sheets at device scale factor 1. Paper positions are fixed and checked before each edit. All fixture pages fit the viewport. The label, shadow and direct-edit overlay are hidden for pixel comparison. This is a reduced-scale observer viewport. Separate 144 dpi PDF comparisons use the original page dimensions.

Each independent reference PDF is converted page by page with the engine's pdftocairo flags and displayed as SVG by the same Chrome renderer. The bounding rectangle of all reference pixels changed on each surviving page defines the local region. For a layout edit that rectangle can span multiple objects. The whole-document check covers the union of these regions, the page count and the worst 32 × 32 tile over every page. A removed page is checked through page count and surviving page identity. The maximum absolute RGB-channel difference is averaged within a region and normalized by 255. Calibration tolerances come from the original live paper against its independent reference. A local measurement is flagged if that tolerance accepts the stale image or either two-pixel displacement control. The independent direct-pass positive control at full resolution is in calibration.csv. This does not calibrate every possible intermediate renderer.

Input time is the browser monotonic-clock reading immediately before it sends the edit. Each screenshot is bracketed by clock readings. Samples are separated by screenshot and scoring time plus an 80 ms requested wait; the recorded interval is the actual resolution. The last sample brackets the 12-second deadline. Latencies use the end of the first passing acquisition observed. Stable latency requires every subsequent observed screenshot through the last sample to pass. These are sampled upper estimates, not compositor frame timestamps. An unobserved change or regression between samples is possible. A frame is never counted as a new document-level match just because its DOM revision advanced. Failure to meet an endpoint is recorded separately from observed times.

## 日本語

各文書・編集の組を5構成で比較し、編集前の正本が全ページに表示されたことを確認してから編集した。本文の組版プロセスとChromeを同じMacで動かし、スクリーンショットを独立に作成した参照画像と比較した。局所では変化した範囲、全体ではページ数と全ページの32×32画素タイルを調べた。編集後約12秒まで観測し、一度合ってから再びずれた表示を区別した。時刻の分解能は各試行の実測サンプル間隔による。

仮表示を抑える条件は、新しい局所組版画像を含むページが準備できるまでページ更新を保留する。パッチを抑える条件では、局所画像を更新せず旧画像を保持する。残りの段階が利用する段落処理は共有される。正本を抑える条件は、編集後の全文組版を止め、正本の版番号を検証する。各条件で実際に使われた表示経路も記録する。機能の停止による差を、機能の内部処理をすべて削除した場合のCPU時間や、利用者が誤りを判断する時間に読み替えることはできない。

## Reproduction

From the repository root, with the reference pilot outputs available and Google Chrome installed:

    uv run --script calibrate.py runs/reference-pilot-dec07 runs/single-pass-dec07 results/calibration-new.csv
    uv run --script screen_trials.py runs/live-reproduction
    python3 analyse_screen.py runs/live-reproduction runs/live-reproduction/summary

The screen experiment requires local authorization under the pinned engine's Mac resource instructions. Start one server at a time. The experiment caps resident checkpoints at eight and concurrent render jobs at one.

## Machine load / 測定時の負荷

A process-tree monitor recorded 851 samples during the latter portion of the primary series. The maximum live TeX count in the experiment tree was 11. The minimum system memory-free percentage reported by macOS was 33%. Other TeX processes were present in 851 samples. This shared-machine workload adds variability to timing differences. Execution order was randomized; the machine was not reserved exclusively for this study. [Resource observations](live/pressure.csv)

主系列では外部のTeXプロセスも同じMacで動作していた。順序は無作為化したが、専有環境の性能値とは解釈できない。
