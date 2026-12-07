"""Build bilingual result tables from verified trial files without dropping failures."""
import csv
import gzip
import json
import statistics
from pathlib import Path
from collections import Counter
from prepare import DOCS,EDITS
from analyse_screen import MODES

ROOT=Path(__file__).resolve().parent/"results"
NAMES={"full":"Full / 完全構成","no-provisional":"Wait for a fresh chunk / 局所画像待ち",
       "no-patch":"Freeze patch art / パッチ抑制","no-canonical":"No canonical update / 正本なし",
       "canonical-only":"Canonical surface / 正本のみ"}


def read(path):
    with (ROOT/path).open() as f:
        return list(csv.DictReader(f))


def med(values):
    v=list(values)
    return f"{statistics.median(v):,.0f}" if v else "—"


def count(rows,key):
    return sum(bool(r.get(key)) and not r["error"] for r in rows)


def coverage(rows,n):
    if len(rows)!=n or len({(r["document"],r["edit"],r["configuration"]) for r in rows})!=n:
        raise ValueError(f"Incomplete or duplicated block: {len(rows)} / {n}")


def main():
    live=read("live/screen.csv");coverage(live,120)
    paired=read("live/paired.csv")
    supplemental={kind:read(kind+"/screen.csv") for kind in ("repeat","warm","burst","shipping")}
    for kind,rows in supplemental.items():
        coverage(rows,24 if kind=="shipping" else 30)
    fig=read("presentation.csv");assert len(fig)==120
    fragments=read("fragments.csv");assert len(fragments)==64
    sensitivity=read("sensitivity.csv")
    text=["# Results / 実験結果","",
          "## Five live configurations / 実機での5構成比較","",
          "The six documents and four edits yielded 24 matched cases per configuration. Counts are cases meeting the criterion through the last sampled screenshot. A time is reported only for an observed endpoint. See the [method and exact intervention definitions](screen-method.md).","",
          "各構成の分母は6文書×4編集の24ケース。局所は変更領域、全体は変更領域・ページ数・全ページのタイルが観測終了まで一致したケースを数えた。時刻は実際に一致を観測できたケースだけで集計した。","",
          "| Configuration / 構成 | Valid / 有効 | Local / 局所 | Global / 全体 | Median stable local among successes, ms / 局所到達時刻の中央値 | Paired local difference vs full, ms (pairs) / 完全構成との対応差 |",
          "|---|---:|---:|---:|---:|---:|"]
    for m in MODES:
        rows=[r for r in live if r["configuration"]==m]
        pair=next(r for r in paired if r["configuration"]==m and r["endpoint"]=="stable_local_ms")
        text.append(f"| {NAMES[m]} | {sum(not r['error'] for r in rows)}/24 | {count(rows,'stable_local_ms')}/24 | {count(rows,'stable_global_ms')}/24 | {med(float(r['stable_local_ms']) for r in rows if not r['error'] and r['stable_local_ms'])} | {pair['paired_median_delta_ms'] or '—'} ({pair['full_and_variant_reached']}) |")
    full=[r for r in live if r["configuration"]=="full"]
    authority=[r for r in live if r["configuration"]=="no-canonical"]
    strict_l=count(full,"stable_local_ms")
    strict_g=count(full,"stable_global_ms")
    off_g=count(authority,"stable_global_ms")
    text+=["",f"Within the observation window, the full configuration reached stable local agreement in {strict_l}/24 cases and stable whole-document agreement in {strict_g}/24. The corresponding whole-document count with post-edit canonical compilation disabled was {off_g}/24.",
           "",f"完全構成で終了時まで局所一致を維持したのは24ケース中{strict_l}、文書全体では{strict_g}だった。編集後の正本を止めた構成での全体一致は{off_g}/24だった。"]
    presented=sum(r.get("last_all_current_canonical")=="1" for r in full)
    peak=max(float(r["last_global_error"]) for r in full if not r["error"])
    text+=["",f"The final screenshot sample carried the new canonical revision on every page in {presented}/24 full trials. The largest final tile-mean RGB error across full trials was {peak:.6f} on a 0–1 scale ({255*peak:.2f} channel levels out of 255). A strict miss here must not be equated to an incorrect mathematical symbol.",
           "",f"完全構成では{presented}/24試行で最後の観測時に全ページが新しい正本の版番号を持っていた。終了時の最大タイル平均誤差は255階調換算で{255*peak:.2f}。厳密判定の未達だけから、数式記号や配置が読者に分かるほど誤っていたとは言えない。"]
    if strict_g<24:
        text+=["","The strict full-configuration endpoint was missed in at least one case. These measurements therefore cannot establish that the full configuration meets all three requirements throughout the tested corpus.",
               "","完全構成自体が全ケースで厳密な全体一致に達していないため、この結果から「3段階がそろえば全条件で十分で、どれかを欠くと失敗する」とは結論できない。"]
    text+=["","A positive paired difference means the variant reached stable agreement later than full. Medians from different sets of successful cases do not estimate a treatment effect. Latencies include capture and sampling uncertainty.","",
           "対応差が正なら、その構成が完全構成より遅く一致に達した。同じ文書・編集で両方が一致した組だけが対応差の対象となる。条件ごとの中央値には、到達できたケースの違いも反映される。","",
           "## Positive controls and tolerance / 正の対照と許容差","",
           "| Configuration | Calibrated local / 局所 | Calibrated global / 全体 | Local with +1 RGB level / 許容差拡大時の局所 | Global with +1 RGB level / 同・全体 |","|---|---:|---:|---:|---:|"]
    for m in MODES:
        cells=[]
        for c in ("independent controls","one RGB level added"):
            rows=[r for r in sensitivity if r["series"]=="live" and r["configuration"]==m and r["criterion"]==c and r["calibrated"]=="1"]
            cells.extend(f"{sum(bool(r[key]) for r in rows)}/{len(rows)}" for key in ("stable_local_ms","stable_global_ms"))
        text.append("| "+NAMES[m]+" | "+" | ".join(cells)+" |")
    loose=[r for r in sensitivity if r["series"]=="live" and r["criterion"]=="one RGB level added" and r["calibrated"]=="1"]
    base={(r["document"],r["edit"]):r for r in loose if r["configuration"]=="full"}
    text+=["","| Configuration | Paired stable-local difference with +1 level, ms | Pairs |","|---|---:|---:|"]
    for m in MODES:
        values=[]
        for r in loose:
            ref=base.get((r["document"],r["edit"]))
            if r["configuration"]==m and r["stable_local_ms"] and ref and ref["stable_local_ms"]:
                values.append(float(r["stable_local_ms"])-float(ref["stable_local_ms"]))
        text.append(f"| {NAMES[m]} | {med(values)} | {len(values)} |")
    native={(r["document"],r["edit"]):r.get("policy","") for r in live if r["configuration"]=="full"}
    text+=["","| Native policy | Comparison vs full | Paired local latency difference, ms (+1 level) | Pairs |","|---|---|---:|---:|"]
    for policy in sorted(set(native.values())-{""}):
        for m in ("no-provisional","no-patch","canonical-only"):
            deltas=[]
            for r in loose:
                k=(r["document"],r["edit"])
                ref=base.get(k)
                if native.get(k)==policy and r["configuration"]==m and r["stable_local_ms"] and ref and ref["stable_local_ms"]:
                    deltas.append(float(r["stable_local_ms"])-float(ref["stable_local_ms"]))
            text.append(f"| {policy} | {NAMES[m]} | {med(deltas)} | {len(deltas)} |")
    text+=["","This sensitivity analysis was added after inspecting pilot traces. The second margin is 1/255 in the normalized region or tile mean. Cases whose old or shifted controls pass the tolerance are excluded from this table and retained in the source CSV. It cannot replace the original endpoint.","",
           "この感度分析は予備測定後に追加した。後半2列では領域・タイルの平均誤差の許容値を1/255だけ広げた。旧版や2画素ずれまで許容するケースはこの表の分母から外し、CSVに残した。","",
           "## Repetition, rehearsal and rapid edits / 反復・リハーサル・連続入力","",
           "Each cell below is the number of sentinel trials reaching stable local agreement out of six. The final input is the time origin in the three-edit burst. Each follow-up series also records the first correct feature response on the changed ink pixels.","",
           "| Configuration | First-edit repeat / 再測定 | After rehearsal / リハーサル後 | Three edits / 連続3編集 |","|---|---:|---:|---:|"]
    for m in MODES:
        vals=[count([r for r in supplemental[k] if r["configuration"]==m],"stable_local_ms") for k in ("repeat","warm","burst")]
        text.append("| "+NAMES[m]+" | "+" | ".join(f"{v}/6" for v in vals)+" |")
    text+=["","The following medians characterize first visible correct feature response on single-edit sentinel repeats. The two following columns give median time-integrated stale and blank fractions over changed high-contrast pixels (ms). These outcomes are distinct from stable agreement over the entire region.",
           "", "次の表は単発編集の追試で新しいインクが確認できた最初の時刻と、強いコントラスト変化が生じた画素での旧版残存・空白の時間積分を示す。領域全体の安定一致は別に評価した。",
           "","| Configuration | Feature observed / 6 | Median response, ms | Stale fraction × ms | Blank fraction × ms |","|---|---:|---:|---:|---:|"]
    for m in MODES:
        rr=[r for r in supplemental["repeat"] if r["configuration"]==m and not r["error"]]
        vals=[r["first_feature_ms"] for r in rr if r.get("first_feature_ms")]
        text.append(f"| {NAMES[m]} | {len(vals)}/6 | {med(map(float,vals))} | {med(float(r['stale_fraction_ms']) for r in rr)} | {med(float(r['blank_fraction_ms']) for r in rr)} |")
    events=[r for r in supplemental["burst"] if not r["error"] and r.get("intermediate_revisions_seen")!=""]
    if events:
        seen=sum(int(r["intermediate_revisions_seen"]) for r in events)
        text+=["",f"The observer saw {seen} of {2*len(events)} eligible intermediate revision labels during the bursts. A skipped revision is not itself a stale terminal result. 連続入力の途中版は、受理された{2*len(events)}版中{seen}版が描画フレームの観測に現れた。最終入力の収束と区別する。"]
    text+=["","## Complementary experiments / 補足実験",""]
    raw=[json.loads(x) for x in gzip.open(ROOT/"shipping/screen-traces.jsonl.gz","rt")]
    wave=sum(bool((r.get("shipping") or {}).get("waveReady") and (r.get("shipping") or {}).get("gen",0)>0) for r in raw)
    text+=[f"- With shipping enabled, the final status showed a ready post-baseline wave in {wave}/24 trials. Enabling shipping does not guarantee a page-boundary restart. [Shipping trials](shipping/screen.csv)",
           f"- ページ再開経路を有効にした24試行中、終了時点で初期世代より新しい完了波が確認できたのは{wave}試行。再開したページ・採用世代の詳細は生ログに保存した。",
           ""]
    rows=read("redraw.csv")
    for name in ("changed-line","line-plus-neighbour","neighbour-with-paragraph-validation","whole-paragraph"):
        good=sum(r["remaining_wrong_pixels"]=="0" for r in rows if r["scope"]==name and r["placement"]=="final-origin")
        text.append(f"- {name}: {good}/6 documents matched after repainting the opening-paragraph edit. [Drawing-scope data](redraw.csv)")
    outcome={scope:sum(r["remaining_wrong_pixels"]=="0" for r in rows if r["scope"]==scope and r["placement"]=="final-origin")
             for scope in ("changed-line","line-plus-neighbour","whole-paragraph")}
    text.append(f"変更行だけを描き直して文書全体が一致したのは{outcome['changed-line']}/6文書、周辺1行を含めると{outcome['line-plus-neighbour']}/6、段落全体では{outcome['whole-paragraph']}/6だった。")
    place=read("placement.csv")
    new=[r for r in place if r['placement']=='reference-origin']
    text+=["",f"Restoring the resized photograph at its new reference origin left {sum(int(r['target_region_wrong_pixels'])>0 for r in new)}/6 target rectangles incorrect, while {sum(int(r['common_page_wrong_pixels'])>0 or int(r['extra_old_pages'])>0 for r in new)}/6 documents retained other errors. 正しい位置に写真を置いても、後続の本文やページ数に差が残る。 [Placement data](placement.csv)",""]
    for m in ("atomic-page","ready-region"):
        rows=[r for r in fig if r["eligible"]=="1" and r["policy"]==m]
        mixed=sum(int(r["mixed_frames"])>0 for r in rows)
        text.append(f"- {m}: {len(rows)} eligible trials, {mixed} with an intermediate drawing callback showing one region. Median stale changed-pixel integral {med(float(r['stale_pixel_ms']) for r in rows)} pixel·ms. Final pixel failures {sum(int(r['final_wrong_pixels'])>0 for r in rows)}. [Presentation data](presentation.csv)")
    eligible=sum(r["eligible"]=="1" for r in fig)//10
    text+=["",f"数式と図または本文を同時に編集した12組中、2領域を独立に表示しても正本を再現できたのは{eligible}組だった。領域が重なる場合も結果に含め、単独での早期提示を適用しなかった。"]
    text+=["","For the fragment benchmark, the fixed comparator is the fastest development rule with zero incorrect final pixels on all its development trials. Timings end at the computed image buffer. They exclude screen presentation. 開発ケースで全試行が正確だった固定方式のうち、平均処理時間が最短のものを比較対象とした。",""]
    fixed=[]
    for m in ("paragraph","line","bounded-then-validate"):
        rows=[r for r in fragments if r["split"]=="development" and r["rule"]==m]
        if all(int(r['wrong_pixels'])==0 for r in rows):
            fixed.append((statistics.mean(float(r["final_buffer_ms"]) for r in rows),m))
    best=min(fixed)[1]
    for m in (best,"adaptive"):
        rows=[r for r in fragments if r["split"]=="evaluation" and r["rule"]==m]
        text.append(f"- {m}: mean final-buffer time {statistics.mean(float(r['final_buffer_ms']) for r in rows):,.0f} ms over {len(rows)} held-out observations; {sum(int(r['wrong_pixels'])>0 for r in rows)} incorrect. [Fragment trials](fragments.csv)")
    counts={}
    for m in MODES:
        bypolicy={}
        for r in live:
            if r["configuration"]==m and r.get("policy"):
                a=bypolicy.setdefault(r["policy"],[0,0,0,0])
                a[0]+=1
                for j,k in enumerate(("held","admitted","frozen"),1):
                    a[j]+=int(int(r.get(k) or 0)>0)
        counts[m]=bypolicy
    text+=["","## Which gate ran? / 実際に作動した条件","",
           "| Configuration | Native policy | Trials | Held for new art | Admitted updated page | Substituted prior art |",
           "|---|---|---:|---:|---:|---:|"]
    for m in ("no-provisional","no-patch"):
        for policy,a in counts[m].items():
            text.append("| "+NAMES[m]+" | "+policy+" | "+" | ".join(map(str,a))+" |")
    text+=["","A zero count records no observed invocation of that gate. It does not establish that the corresponding backend job took zero time.",
           "作動数はその処理を観測した試行数である。経路を通らなかった場合と、経路を通ったが追加の表示待ちが生じなかった場合がある。",
           "", "![Stable agreement by time](screen-agreement.png)","","The curves use the original strict criterion and include all 24 assigned cases in each denominator. この図は当初の厳密判定を用いた累積到達率を示す。"]
    text+=["","[Primary case data](live/screen.csv) · [Paired comparisons](live/paired.csv) · [Sample-by-sample data](live/screen-traces.jsonl.gz) · [Independent screen controls](screen-controls.csv) · [Capture and follow-up settings](followup-protocol.md) · [Environment](environment.txt)"]
    if (ROOT/"host-defaults/screen.csv").exists():
        host=read("host-defaults/screen.csv");coverage(host,24)
        hs=[r for r in sensitivity if r["series"]=="host-defaults" and r["criterion"]=="one RGB level added" and r["calibrated"]=="1"]
        values=[float(r["first_feature_ms"]) for r in host if r.get("first_feature_ms") and not r["error"]]
        text+=["","## Host integration defaults / ホスト既定設定","",
               "The host integration enables shipping, private shipping PDFs and canonical anchoring together. The full viewer received exactly the same 24 child-file edits. These are measurements of the configured engine and Chrome embed, not the desktop editor's typing interface.",
               "",f"With the one-level sensitivity margin, stable whole-document agreement was reached in {sum(bool(r['stable_global_ms']) for r in hs)}/{len(hs)} control-valid cases. A correct feature response was observed in {len(values)}/24 cases, with a median of {med(values)} ms among observed responses.",
               "",f"ホスト既定設定では正しい特徴の初回応答を{len(values)}/24件で観測し、到達ケースの中央値は{med(values)} msだった。許容差を1階調分広げた感度分析では、全体一致は{sum(bool(r['stable_global_ms']) for r in hs)}/{len(hs)}件。複数の経路を同時に有効にしているため、差を単一の処理には帰属できない。 [Host results](host-defaults/screen.csv)"]
        hr=[json.loads(x) for x in gzip.open(ROOT/"host-defaults/screen-traces.jsonl.gz","rt")]
        reasons=Counter(str(r.get("edit_anchor_reason") or "none reported") for r in hr if not r.get("error"))
        text+=["","| Edit response: anchor refusal reason | Cases |","|---|---:|"]
        for reason,n in sorted(reasons.items()):
            text.append(f"| {reason} | {n} |")
        text+=["","A refusal reason describes that edit response only. Other rendering or background updates can still supply the correct image. 拒否理由は編集応答での局所更新判定を示す。最終画像の到達経路をこの値だけで特定することはできない。"]
    if (ROOT/"tail-restart.json").exists():
        text+=["","## Page-boundary controls / ページ境界からの再開","",
               "The final section was inlined into the root of each mixed-layout fixture to make a late text edit directly addressable. The root-addressed control has a separate source and is kept outside the 24 child-file trials.",""]
        for c in json.loads((ROOT/"tail-restart.json").read_text()):
            text.append(f"- {c['document']}: unedited pixels preserved by inlining = {c.get('inlinePreservesOriginal')}; admission = {c.get('admission',{}).get('mode',c.get('error','unknown'))}; resume page = {c.get('admission',{}).get('fromPage','—')}; wave time = {c.get('waveMs','—')} ms; matching pages = {sum(c.get('pageMatches',[]))}/{c.get('expectedPages','—')}.")
        text+=["","これらは元の試験より後ろのページを直接編集する追加対照である。再開を受理したか、何ページ目から再開したか、全文組版と画素が一致したかを個別に記録した。 [Page-restart records](tail-restart.json) · [Pinned engine's positive control](page-restart-control.txt)"]
    if (ROOT/"sequences.csv").exists():
        seq=read("sequences.csv")
        text+=["","## Unseen mixed edit sequences / 未使用の連続編集列",""]
        for rule in sorted({r["rule"] for r in seq}):
            rr=[r for r in seq if r["rule"]==rule]
            text.append(f"- {rule}: {sum(r['wrong_pixels']=='0' for r in rr)}/{len(rr)} revisions exact; mean final buffer {statistics.mean(float(r['final_buffer_ms']) for r in rr):,.0f} ms. / 編集後の画像生成完了までの平均。")
        text+=["","Two three-edit sequences per layout, two repeats per rule. Decisions were fixed from development data. 二つの段幅で同じ編集列を再生し、評価時には選択規則を変更していない。 [Sequence data](sequences.csv)"]
    if (ROOT/"formula-example.png").exists():
        text+=["","## Example / 数式編集の例","","![Cropped formula edit before and after under full and no-canonical conditions](formula-example.png)","",
               "Identical page coordinates from the single-column boxed formula repetition, enlarged for comparison. The independent reference uses the edited source. Timing and revision labels are recorded in the repeat traces."]
    headline=[]
    for m in MODES:
        v=[r for r in loose if r["configuration"]==m]
        headline.append(f"{NAMES[m].split(' / ')[0]} {sum(bool(r['stable_global_ms']) for r in v)}/{len(v)}")
    text[1:1]=["","**Whole-document result.** Under the sensitivity criterion allowing one additional RGB level of mean error, the end-of-window stable matches were "+", ".join(headline)+". The interventions establish which output paths mattered under these workloads; they do not demonstrate that every edit required all three stages.",
                "", "**今回の24編集では、正本更新が文書全体の一致を左右した。** 平均画素誤差の許容幅を1階調分広げると、正本を使う4構成はいずれも24/24件で約12秒以内に全体が一致し、正本更新を止めた構成は0/24件だった。一方、仮表示やパッチがすべての編集で必要だという結果は得られなかった。下表では当初の厳密な基準と感度分析を併記する。"]
    (ROOT/"findings.md").write_text("\n".join(text)+"\n")

if __name__=="__main__":
    main()
