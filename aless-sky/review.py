from measure import *
import base64
labels={'word':'単語の置換','math':'独立数式','math-inline':'文中数式','image':'星野画像の挿入','paste':'20段落の追加','delete':'20段落の削除','row':'表の行追加','cell':'セルの変更','burst':'9文字の連続入力'}
arms={'tdom':'TDOM','restart':'保存状態から再開','paragraph':'段落を先に表示','full-build':'全文組版','paired-old':'後続行を固定','paired-local':'直前の段落を基準に再計算','paired-hold':'確定まで保留'}
def build(rows,paths):
    inputs={p.stem:p for p in paths}
    images={};scenarios=[]
    for k,c in sorted(design.items(),key=lambda kv:(kv[1]['length']!=25,kv[0]!=('math','middle'),kv[0][0],kv[1]['page'])):
        op,pos=k;page=c['page']
        desc={'word':'blue を grey に変更。','math':'独立した式の x を分数 x/y に変更。分数の位置と、その下の The reading で始まる文を確認します。','math-inline':'文中の x を分数 x/y に変更し、次の段落まで確認します。','image':'星野画像を追加。画像と、その直後の文を確認します。','paste':'最初の1段落が現れた時刻と、全20段落と後続文の位置がそろった時刻を分けています。','delete':'追加済みの20段落を削除。文が消えても後続文が次のページに残る場合があります。','row':'測定表に1行追加。表の下の見出しにも注目してください。','cell':'表の右端の数値を 0.8123 に変更します。','burst':'aperture と空白を100 ms間隔で入力。スライダーは最初の入力から、各方式の3つの数値は最後の入力から測っています。'}[op]
        y=335 if page==1 else (165 if page==3 else 96)
        if op in ('row','cell') and page!=3:y=270
        if op in ['paste','image','delete']:y+=56
        crop=[40,y,510,260 if op in ('image','paste','delete') else 212]
        for paired in [False,True] if op=='math' else [False]:
            names=list(arms)[4:] if paired else list(arms)[:4]
            match=[r for r in rows if (r['op'],r['pos'])==k and r['arm'] in names]
            if not match:continue
            runs=[]
            for rep in sorted(set(r['rep'] for r in match)):
                group=[]
                for r in sorted((r for r in match if r['rep']==rep),key=lambda r:names.index(r['arm'])):
                    d=json.loads(inputs[r['trial']].read_text())
                    frames=[[0,d['old']]]
                    for _,t,h in d['frames']:
                        if frames[-1][1]!=h:frames.append([math.ceil(t-d['zero']),h])
                    for f in frames:
                        h=f[1]
                        if h not in images:images[h]=base64.b64encode((RUN/'screens'/(h+'.png')).read_bytes()).decode()
                    group.append(dict(name=arms[r['arm']],frames=frames,end=math.ceil(d['frames'][-1][1]-d['zero']),**{x:r[x] for x in ['first','stable','exact','fallback']}))
                assert len(group)==len(names),(k,rep,names)
                runs.append(group)
            title=('位置の比較' if paired else labels[op])+f"　{c['length']}ページ版・p.{page}"
            scenarios.append(dict(title=title,crop=crop,desc=desc+(' 同じ局所画像を使い、配置と表示の有無だけを変えます。' if paired else ''),runs=runs))
    (RESULTS/'review.html').write_text((HERE/'review.html').read_text().replace('__DATA__',json.dumps(scenarios)).replace('__IMAGES__',json.dumps(images)))
