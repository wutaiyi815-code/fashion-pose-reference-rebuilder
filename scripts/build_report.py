"""Reference-first pose reports with display-only overlays; never generates or judges images."""
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import quote
import argparse,hashlib,html,json
from PIL import Image,ImageOps,ImageDraw,ImageFont

FIELDS=['头颈','肩躯干','双臂手','髋腿脚','身份','服装','自然度']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(path):
    file=Path(path).resolve(strict=True);root=file.parent
    m=json.loads(file.read_text(encoding='utf-8-sig'));e=html.escape
    def artifact(rel):
        if not rel:return None
        p=(root/rel).resolve()
        if p==root or root not in p.parents:raise ValueError('Artifact must remain inside run folder: '+str(rel))
        return p
    def url(rel):return quote(rel.replace('\\','/'),safe='/')
    def figure(rel,label):
        p=artifact(rel)
        if not p or not p.is_file():return '<figure><p>'+e(label)+'：未保存</p></figure>'
        return f'<figure><a href="{url(rel)}"><img loading="lazy" src="{url(rel)}" alt="{e(label)}"></a><figcaption>{e(label)}</figcaption></figure>'
    source=artifact(m['source']);source_ok=source.is_file() and sha(source)==m['source_sha256']
    original=Path(m.get('source_original_path',''))
    original_unchanged=sha(original)==m['source_sha256'] if original.is_file() else None
    records=[];cards=[];md=[];tiles=[]
    for j in m['jobs']:
        output=artifact(j['output']);reference=artifact(j['reference']);prompt=artifact(j['prompt']);baseline=artifact(j.get('baseline'))
        issues=[];size=None;digest=None
        if output.is_file():
            try:
                with Image.open(output) as im:im.load();size=list(im.size)
                digest=sha(output)
            except OSError:issues.append('成图无法解码')
        else:issues.append('成图未保存')
        if not prompt.is_file() or not prompt.read_text(encoding='utf-8-sig').strip():issues.append('实际提示词缺失')
        if not reference.is_file() or sha(reference)!=j['reference_sha256']:issues.append('参考缺失或哈希变化')
        if j.get('baseline') and (not baseline.is_file() or sha(baseline)!=j.get('baseline_sha256')):issues.append('旧法副本缺失或哈希变化')
        review=j.get('review') or {};observations=review.get('observations') or {}
        reviewed=all(isinstance(observations.get(k),str) and observations[k].strip() for k in FIELDS)
        visual=review.get('status','unreviewed') if reviewed else 'unreviewed'
        if size and m.get('requested',{}).get('aspect_ratio'):
            w,h=map(float,m['requested']['aspect_ratio'].split(':'))
            if abs(size[0]/size[1]-w/h)>.005:issues.append('实际比例不同于请求')
        record=dict(id=j['id'],dimensions=size,output_sha256=digest,file_issues=issues,reviewed=reviewed,visual_status=visual)
        records.append(record)
        size_text='×'.join(map(str,size)) if size else '未返回'
        table=''.join('<tr><th>'+e(k)+'</th><td>'+e(str(observations.get(k) or '未检查'))+'</td></tr>' for k in FIELDS)
        dev='；'.join(map(str,review.get('deviations') or [])) or '未记录偏差'
        comparisons=review.get('comparison','尚未比较')
        # Overlay uses contain scaling and user display transforms only; originals are unchanged.
        overlay=''
        if output.is_file() and reference.is_file():
            options=f'<option value="{url(j["output"])}">参考底图法</option>'
            if baseline and baseline.is_file():options+=f'<option value="{url(j["baseline"])}">原模特底图法</option>'
            overlay=(f'<div class="controls"><label>叠加对象 <select class="which" onchange="upd(this)">{options}</select></label>'
                     '<div class="overlay"><img src="'+url(j['reference'])+'"><img class="moving" src="'+url(j['output'])+'" style="opacity:.5"></div>'
                     '<label>透明度 <input class="opacity" type="range" min="0" max="100" value="50" oninput="upd(this)"></label>'
                     '<label>显示缩放 <input class="scale" type="range" min="70" max="130" value="100" oninput="upd(this)"></label>'
                     '<label>横向平移 <input class="tx" type="range" min="-100" max="100" value="0" oninput="upd(this)"></label>'
                     '<label>纵向平移 <input class="ty" type="range" min="-100" max="100" value="0" oninput="upd(this)"></label>'
                     '<button onclick="resetOverlay(this)">重置叠加</button><p>仅改变页面显示；叠加受体型、衣物和画布影响，不证明关节数值完全一致。</p></div>')
        candidate_links=[]
        for attempt in j.get('attempts',[]):
            for key in ['candidate','prompt']:
                rel=attempt.get(key)
                if rel and artifact(rel).is_file():candidate_links.append(f'<a href="{url(rel)}">{e(attempt.get("stage","attempt"))} {e(key)}</a>')
        baseline_prompt_link=(f'<a href="{url(j["baseline_prompt"])}">原模特底图法实际提示词</a> · ' if j.get('baseline_prompt') and artifact(j['baseline_prompt']).is_file() else '')
        cards.append(f'<article><h2>动作 {e(j["id"])} · {e(visual)}</h2><p>参考底图法实际尺寸：{size_text}</p><div class="grid">'+figure(j['reference'],'固定动作参考')+(figure(j['baseline'],'原模特底图法') if j.get('baseline') else '')+figure(j['output'],'参考底图法')+'</div>'
                     f'<p><b>两法对比：</b>{e(str(comparisons))}</p><table>{table}</table><p><b>偏差与适配：</b>{e(dev)}</p><p>文件检查：{e("；".join(issues) or "通过")}</p>'
                     f'<p>{baseline_prompt_link}<a href="{url(j["prompt"])}">参考底图法初次提示词</a> · '+ ' · '.join(candidate_links)+'</p>'+overlay+
                     '<details><summary>调用与修正记录</summary><pre>'+e(json.dumps(j.get('attempts',[]),ensure_ascii=False,indent=2))+'</pre></details></article>')
        md.extend([f'## 动作 {j["id"]} · {visual}','',f'实际尺寸：{size_text}','',f'![参考]({url(j["reference"])})','',f'![本法]({url(j["output"])})','',f'两法比较：{comparisons}',''])
        md.extend(f'- {k}：{observations.get(k) or "未检查"}' for k in FIELDS)
        md.extend(['',f'偏差与适配：{dev}','',f'[实际提示词]({url(j["prompt"])})',''])
        tiles.append((j['id'],reference,baseline,output))
    hashes=[r['output_sha256'] for r in records if r['output_sha256']]
    verification=dict(created_at=datetime.now(timezone.utc).isoformat(),expected_outputs=len(records),available_outputs=len(hashes),unique_output_hashes=len(hashes)==len(set(hashes)),source_snapshot_unchanged=source_ok,source_original_unchanged=original_unchanged,jobs=records)
    verification['delivery_complete']=bool(records) and source_ok and original_unchanged is not False and len(hashes)==len(records) and verification['unique_output_hashes'] and all(not r['file_issues'] and r['reviewed'] for r in records)
    verification['all_visual_pass']=verification['delivery_complete'] and all(r['visual_status']=='pass' for r in records)
    comparison_link=''
    if m.get('comparison_report') and artifact(m['comparison_report']).is_file():comparison_link='<p><a href="'+url(m['comparison_report'])+'">冻结量表与逐项评分报告</a></p>'
    css='body{font:16px system-ui;max-width:1450px;margin:24px auto;padding:16px;background:#f5f4f0;color:#222}article{background:white;padding:20px;margin:24px 0;border-radius:12px}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}figure{margin:0;text-align:center}.grid img{width:100%;height:520px;object-fit:contain}table{width:100%;border-collapse:collapse;margin:14px 0}td,th{border:1px solid #ddd;padding:8px;text-align:left}th{width:100px}pre{white-space:pre-wrap;overflow-wrap:anywhere}.overlay{position:relative;aspect-ratio:3/4;width:min(420px,100%);margin:12px auto;overflow:hidden;background:#ddd}.overlay img{position:absolute;width:100%;height:100%;object-fit:contain}.controls{text-align:center;background:#f7f7f5;padding:12px}.controls label{display:block;margin:6px}input{width:240px}p{line-height:1.65}@media(max-width:700px){.grid{grid-template-columns:1fr}}'
    js='function upd(el){const c=el.closest(".controls"),im=c.querySelector(".moving");im.src=c.querySelector(".which").value;im.style.opacity=c.querySelector(".opacity").value/100;im.style.transform="translate("+c.querySelector(".tx").value+"px,"+c.querySelector(".ty").value+"px) scale("+c.querySelector(".scale").value/100+")"}function resetOverlay(el){const c=el.closest(".controls");for(const [cl,val] of [["opacity",50],["scale",100],["tx",0],["ty",0]])c.querySelector("."+cl).value=val;upd(el)}'
    headline=m.get('comparison_summary','逐张比较待完成，不预设哪种方法更好。')
    score_table=''
    if m.get('score_rows'):
        from decimal import Decimal,ROUND_HALF_UP
        def fmt(value):return str(Decimal(str(value)).quantize(Decimal('0.1'),rounding=ROUND_HALF_UP))
        score_table='<table><tr><th>固定动作</th><th>原模特底图法</th><th>参考底图初稿</th><th>参考底图最终</th><th>最终分差</th></tr>'+''.join('<tr><td>'+e(str(row['id']))+'</td>'+''.join('<td>'+fmt(row[k])+'</td>' for k in ['before','initial','final','delta'])+'</tr>' for row in m['score_rows'])+'</table><p>百分制是按预先指定权重计算的视觉判断，不是物理画质提升率。仅5对样本，不推断长期稳定性。头部小角度与隐藏关节未认证数值完全一致。</p>'
    if m.get('initial_comparison_report') and artifact(m['initial_comparison_report']).is_file():comparison_link+='<p><a href="'+url(m['initial_comparison_report'])+'">初稿5对5评分报告</a></p>'
    page='<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>固定5参考 · 两种方法对照</title><style>'+css+'</style><h1>固定5参考：原模特底图法 / 参考底图法</h1><p>'+e(headline)+'</p><p>本法以参考照片为第一输入，原模特作为第二输入的身份与穿搭依据。原模特底图法沿用上次结果。全部另存，原输入和旧成图不变。</p><p>'+e(m.get('budget_note','调用预算记录见任务清单；本报告不推断稳定成功率。'))+'</p>'+comparison_link+figure(m['source'],'共同原模特')+'<p><a href="动作参考对照.jpg">三列总览</a> · <a href="交付核验.json">文件核验</a></p>'+''.join(cards)+'<script>'+js+'</script></html>'
    page=page.replace(comparison_link+figure(m['source'],'共同原模特'),comparison_link+score_table+figure(m['source'],'共同原模特'))
    page=page.replace('</style>','figure img{max-height:520px;max-width:100%;object-fit:contain}</style>',1)
    (root/'index.html').write_text(page,encoding='utf-8')
    (root/'逐张对照报告.md').write_text('# 两法逐张对照\n\n'+headline+'\n\n'+'\n'.join(md),encoding='utf-8')
    (root/'交付核验.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2),encoding='utf-8')
    if tiles:
        try:font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',18)
        except OSError:font=ImageFont.load_default()
        for start in range(0,len(tiles),8):
            chunk=tiles[start:start+8];sheet=Image.new('RGB',(1080,500*len(chunk)),'#eee');draw=ImageDraw.Draw(sheet)
            for row,(jid,ref,base,out) in enumerate(chunk):
                for col,(p,label) in enumerate([(ref,'参考'),(base,'原模特底图法'),(out,'参考底图法')]):
                    x=col*360;y=row*500;draw.text((x+8,y+8),jid+' '+label,font=font,fill='black')
                    if p and p.is_file():
                        try:
                            with Image.open(p) as im:thumb=ImageOps.contain(im.convert('RGB'),(350,460))
                            sheet.paste(thumb,(x+(360-thumb.width)//2,y+35))
                        except OSError:pass
            suffix='' if start==0 else f'_{start//8+1:02}'
            sheet.save(root/f'动作参考对照{suffix}.jpg',quality=94)
    return verification


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',required=True);a=p.parse_args();r=build(a.manifest)
    print(json.dumps({k:r[k] for k in ['expected_outputs','available_outputs','delivery_complete','all_visual_pass']},ensure_ascii=False))
