# Results / 実験結果

**Whole-document result.** Under the sensitivity criterion allowing one additional RGB level of mean error, the end-of-window stable matches were Full 24/24, Wait for a fresh chunk 24/24, Freeze patch art 24/24, No canonical update 0/24, Canonical surface 24/24. The interventions establish which output paths mattered under these workloads; they do not demonstrate that every edit required all three stages.

**今回の24編集では、正本更新が文書全体の一致を左右した。** 平均画素誤差の許容幅を1階調分広げると、正本を使う4構成はいずれも24/24件で約12秒以内に全体が一致し、正本更新を止めた構成は0/24件だった。一方、仮表示やパッチがすべての編集で必要だという結果は得られなかった。下表では当初の厳密な基準と感度分析を併記する。

## Five live configurations / 実機での5構成比較

The six documents and four edits yielded 24 matched cases per configuration. Counts are cases meeting the criterion through the last sampled screenshot. A time is reported only for an observed endpoint. See the [method and exact intervention definitions](screen-method.md).

各構成の分母は6文書×4編集の24ケース。局所は変更領域、全体は変更領域・ページ数・全ページのタイルが観測終了まで一致したケースを数えた。時刻は実際に一致を観測できたケースだけで集計した。

| Configuration / 構成 | Valid / 有効 | Local / 局所 | Global / 全体 | Median stable local among successes, ms / 局所到達時刻の中央値 | Paired local difference vs full, ms (pairs) / 完全構成との対応差 |
|---|---:|---:|---:|---:|---:|
| Full / 完全構成 | 24/24 | 16/24 | 15/24 | 5,268 | 0.0 (16) |
| Wait for a fresh chunk / 局所画像待ち | 24/24 | 16/24 | 15/24 | 4,551 | 78.4 (15) |
| Freeze patch art / パッチ抑制 | 24/24 | 17/24 | 15/24 | 4,313 | -491.5 (16) |
| No canonical update / 正本なし | 24/24 | 0/24 | 0/24 | — | — (0) |
| Canonical surface / 正本のみ | 24/24 | 17/24 | 15/24 | 4,232 | -105.5 (16) |

Within the observation window, the full configuration reached stable local agreement in 16/24 cases and stable whole-document agreement in 15/24. The corresponding whole-document count with post-edit canonical compilation disabled was 0/24.

完全構成で終了時まで局所一致を維持したのは24ケース中16、文書全体では15だった。編集後の正本を止めた構成での全体一致は0/24だった。

The final screenshot sample carried the new canonical revision on every page in 24/24 full trials. The largest final tile-mean RGB error across full trials was 0.000866 on a 0–1 scale (0.22 channel levels out of 255). A strict miss here must not be equated to an incorrect mathematical symbol.

完全構成では24/24試行で最後の観測時に全ページが新しい正本の版番号を持っていた。終了時の最大タイル平均誤差は255階調換算で0.22。厳密判定の未達だけから、数式記号や配置が読者に分かるほど誤っていたとは言えない。

The strict full-configuration endpoint was missed in at least one case. These measurements therefore cannot establish that the full configuration meets all three requirements throughout the tested corpus.

完全構成自体が全ケースで厳密な全体一致に達していないため、この結果から「3段階がそろえば全条件で十分で、どれかを欠くと失敗する」とは結論できない。

A positive paired difference means the variant reached stable agreement later than full. Medians from different sets of successful cases do not estimate a treatment effect. Latencies include capture and sampling uncertainty.

対応差が正なら、その構成が完全構成より遅く一致に達した。同じ文書・編集で両方が一致した組だけが対応差の対象となる。条件ごとの中央値には、到達できたケースの違いも反映される。

## Positive controls and tolerance / 正の対照と許容差

| Configuration | Calibrated local / 局所 | Calibrated global / 全体 | Local with +1 RGB level / 許容差拡大時の局所 | Global with +1 RGB level / 同・全体 |
|---|---:|---:|---:|---:|
| Full / 完全構成 | 16/16 | 16/16 | 24/24 | 24/24 |
| Wait for a fresh chunk / 局所画像待ち | 16/16 | 16/16 | 24/24 | 24/24 |
| Freeze patch art / パッチ抑制 | 16/16 | 15/16 | 24/24 | 24/24 |
| No canonical update / 正本なし | 0/16 | 0/16 | 1/24 | 0/24 |
| Canonical surface / 正本のみ | 16/16 | 15/16 | 24/24 | 24/24 |

| Configuration | Paired stable-local difference with +1 level, ms | Pairs |
|---|---:|---:|
| Full / 完全構成 | 0 | 24 |
| Wait for a fresh chunk / 局所画像待ち | -27 | 24 |
| Freeze patch art / パッチ抑制 | -198 | 24 |
| No canonical update / 正本なし | 10 | 1 |
| Canonical surface / 正本のみ | -30 | 24 |

| Native policy | Comparison vs full | Paired local latency difference, ms (+1 level) | Pairs |
|---|---|---:|---:|
| canonical-anchor | Wait for a fresh chunk / 局所画像待ち | 61 | 16 |
| canonical-anchor | Freeze patch art / パッチ抑制 | -198 | 16 |
| canonical-anchor | Canonical surface / 正本のみ | 922 | 16 |
| structured | Wait for a fresh chunk / 局所画像待ち | -429 | 8 |
| structured | Freeze patch art / パッチ抑制 | -434 | 8 |
| structured | Canonical surface / 正本のみ | -1,439 | 8 |

This sensitivity analysis was added after inspecting pilot traces. The second margin is 1/255 in the normalized region or tile mean. Cases whose old or shifted controls pass the tolerance are excluded from this table and retained in the source CSV. It cannot replace the original endpoint.

この感度分析は予備測定後に追加した。後半2列では領域・タイルの平均誤差の許容値を1/255だけ広げた。旧版や2画素ずれまで許容するケースはこの表の分母から外し、CSVに残した。

## Repetition, rehearsal and rapid edits / 反復・リハーサル・連続入力

Each cell below is the number of sentinel trials reaching stable local agreement out of six. The final input is the time origin in the three-edit burst. Each follow-up series also records the first correct feature response on the changed ink pixels.

| Configuration | First-edit repeat / 再測定 | After rehearsal / リハーサル後 | Three edits / 連続3編集 |
|---|---:|---:|---:|
| Full / 完全構成 | 3/6 | 3/6 | 3/6 |
| Wait for a fresh chunk / 局所画像待ち | 3/6 | 3/6 | 3/6 |
| Freeze patch art / パッチ抑制 | 3/6 | 3/6 | 3/6 |
| No canonical update / 正本なし | 0/6 | 0/6 | 0/6 |
| Canonical surface / 正本のみ | 3/6 | 3/6 | 3/6 |

The following medians characterize first visible correct feature response on single-edit sentinel repeats. The two following columns give median time-integrated stale and blank fractions over changed high-contrast pixels (ms). These outcomes are distinct from stable agreement over the entire region.

次の表は単発編集の追試で新しいインクが確認できた最初の時刻と、強いコントラスト変化が生じた画素での旧版残存・空白の時間積分を示す。領域全体の安定一致は別に評価した。

| Configuration | Feature observed / 6 | Median response, ms | Stale fraction × ms | Blank fraction × ms |
|---|---:|---:|---:|---:|
| Full / 完全構成 | 6/6 | 4,757 | 2,649 | 0 |
| Wait for a fresh chunk / 局所画像待ち | 6/6 | 3,723 | 2,296 | 0 |
| Freeze patch art / パッチ抑制 | 6/6 | 3,062 | 2,956 | 0 |
| No canonical update / 正本なし | 0/6 | — | 12,080 | 0 |
| Canonical surface / 正本のみ | 6/6 | 4,600 | 4,512 | 0 |

The observer saw 3 of 60 eligible intermediate revision labels during the bursts. A skipped revision is not itself a stale terminal result. 連続入力の途中版は、受理された60版中3版が描画フレームの観測に現れた。最終入力の収束と区別する。

## Complementary experiments / 補足実験

- With shipping enabled, the final status showed a ready post-baseline wave in 0/24 trials. Enabling shipping does not guarantee a page-boundary restart. [Shipping trials](shipping/screen.csv)
- ページ再開経路を有効にした24試行中、終了時点で初期世代より新しい完了波が確認できたのは0試行。再開したページ・採用世代の詳細は生ログに保存した。

- changed-line: 2/6 documents matched after repainting the opening-paragraph edit. [Drawing-scope data](redraw.csv)
- line-plus-neighbour: 2/6 documents matched after repainting the opening-paragraph edit. [Drawing-scope data](redraw.csv)
- neighbour-with-paragraph-validation: 6/6 documents matched after repainting the opening-paragraph edit. [Drawing-scope data](redraw.csv)
- whole-paragraph: 6/6 documents matched after repainting the opening-paragraph edit. [Drawing-scope data](redraw.csv)
変更行だけを描き直して文書全体が一致したのは2/6文書、周辺1行を含めると2/6、段落全体では6/6だった。

Restoring the resized photograph at its new reference origin left 0/6 target rectangles incorrect, while 6/6 documents retained other errors. 正しい位置に写真を置いても、後続の本文やページ数に差が残る。 [Placement data](placement.csv)

- atomic-page: 25 eligible trials, 0 with an intermediate drawing callback showing one region. Median stale changed-pixel integral 308,291 pixel·ms. Final pixel failures 0. [Presentation data](presentation.csv)
- ready-region: 25 eligible trials, 0 with an intermediate drawing callback showing one region. Median stale changed-pixel integral 306,696 pixel·ms. Final pixel failures 0. [Presentation data](presentation.csv)

数式と図または本文を同時に編集した12組中、2領域を独立に表示しても正本を再現できたのは5組だった。領域が重なる場合も結果に含め、単独での早期提示を適用しなかった。

For the fragment benchmark, the fixed comparator is the fastest development rule with zero incorrect final pixels on all its development trials. Timings end at the computed image buffer. They exclude screen presentation. 開発ケースで全試行が正確だった固定方式のうち、平均処理時間が最短のものを比較対象とした。

- paragraph: mean final-buffer time 1,218 ms over 8 held-out observations; 0 incorrect. [Fragment trials](fragments.csv)
- adaptive: mean final-buffer time 1,690 ms over 8 held-out observations; 0 incorrect. [Fragment trials](fragments.csv)

## Which gate ran? / 実際に作動した条件

| Configuration | Native policy | Trials | Held for new art | Admitted updated page | Substituted prior art |
|---|---|---:|---:|---:|---:|
| Wait for a fresh chunk / 局所画像待ち | structured | 8 | 5 | 7 | 0 |
| Wait for a fresh chunk / 局所画像待ち | canonical-anchor | 16 | 0 | 0 | 0 |
| Freeze patch art / パッチ抑制 | structured | 8 | 0 | 0 | 5 |
| Freeze patch art / パッチ抑制 | canonical-anchor | 16 | 0 | 0 | 0 |

A zero count records no observed invocation of that gate. It does not establish that the corresponding backend job took zero time.
作動数はその処理を観測した試行数である。経路を通らなかった場合と、経路を通ったが追加の表示待ちが生じなかった場合がある。

![Stable agreement by time](screen-agreement.png)

The curves use the original strict criterion and include all 24 assigned cases in each denominator. この図は当初の厳密判定を用いた累積到達率を示す。

[Primary case data](live/screen.csv) · [Paired comparisons](live/paired.csv) · [Sample-by-sample data](live/screen-traces.jsonl.gz) · [Independent screen controls](screen-controls.csv) · [Capture and follow-up settings](followup-protocol.md) · [Environment](environment.txt)

## Host integration defaults / ホスト既定設定

The host integration enables shipping, private shipping PDFs and canonical anchoring together. The full viewer received exactly the same 24 child-file edits. These are measurements of the configured engine and Chrome embed, not the desktop editor's typing interface.

With the one-level sensitivity margin, stable whole-document agreement was reached in 24/24 control-valid cases. A correct feature response was observed in 24/24 cases, with a median of 1,856 ms among observed responses.

ホスト既定設定では正しい特徴の初回応答を24/24件で観測し、到達ケースの中央値は1,856 msだった。許容差を1階調分広げた感度分析では、全体一致は24/24件。複数の経路を同時に有効にしているため、差を単一の処理には帰属できない。 [Host results](host-defaults/screen.csv)

| Edit response: anchor refusal reason | Cases |
|---|---:|
| child-input-path | 6 |
| child-read-proof | 18 |

A refusal reason describes that edit response only. Other rendering or background updates can still supply the correct image. 拒否理由は編集応答での局所更新判定を示す。最終画像の到達経路をこの値だけで特定することはできない。

## Page-boundary controls / ページ境界からの再開

The final section was inlined into the root of each mixed-layout fixture to make a late text edit directly addressable. The root-addressed control has a separate source and is kept outside the 24 child-file trials.

- mixed_plain: unedited pixels preserved by inlining = True; admission = resumed; resume page = 6; wave time = 130 ms; matching pages = 6/6.
- mixed_boxed: unedited pixels preserved by inlining = True; admission = resumed; resume page = 6; wave time = 129 ms; matching pages = 6/6.

これらは元の試験より後ろのページを直接編集する追加対照である。再開を受理したか、何ページ目から再開したか、全文組版と画素が一致したかを個別に記録した。 [Page-restart records](tail-restart.json) · [Pinned engine's positive control](page-restart-control.txt)

## Unseen mixed edit sequences / 未使用の連続編集列

- adaptive: 24/24 revisions exact; mean final buffer 1,020 ms. / 編集後の画像生成完了までの平均。
- paragraph: 24/24 revisions exact; mean final buffer 675 ms. / 編集後の画像生成完了までの平均。

Two three-edit sequences per layout, two repeats per rule. Decisions were fixed from development data. 二つの段幅で同じ編集列を再生し、評価時には選択規則を変更していない。 [Sequence data](sequences.csv)

## Example / 数式編集の例

![Cropped formula edit before and after under full and no-canonical conditions](formula-example.png)

Identical page coordinates from the single-column boxed formula repetition, enlarged for comparison. The independent reference uses the edited source. Timing and revision labels are recorded in the repeat traces.
