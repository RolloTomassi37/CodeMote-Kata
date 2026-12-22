"""Prepare a personal, provenance-preserving training library, not a public dataset.

python tools/build_bank.py --local-root <ruankao-question-bank> [--inputs offline_mirror]
No API tokens, DB access, source edits or uploads. Python 3.10+ stdlib.
"""
from __future__ import annotations
import argparse
import base64
import collections
import hashlib
import json
import re
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ANDY = 'https://andynull.github.io/ruankao-architect-practice/data/'
REV = '668d58243223b9f7f7f50bd6f3bbda92f6373aab'
PETER = f'https://raw.githubusercontent.com/PeterGuy326/senior-software-architect-review/{REV}/past-papers/'
URLS = {
    'bank': ANDY+'bank.json',
    'figures': ANDY+'figures.json',
    'choice': PETER+'comprehensive-by-year/2026上.md',
    'case': PETER+'case-by-year/2026上.md',
    'essay': PETER+'incoming-raw/2026年上半年/论文.md'
}
MODULE = dict(architecture='系统架构', software_engineering='软件工程', other='综合知识',
              computer_foundation='计算机基础', database='数据库', security='信息安全',
              network='计算机网络', project_management='项目管理', english='专业英语',
              legal_ip='法律与知识产权', new_technology='新技术', embedded='嵌入式系统')
NAMES = {'choice':'综合知识', 'case':'案例分析', 'essay':'论文'}
CATEGORIES = [
    ('专业英语',r'英语|英文'),('信息安全',r'安全|入侵|攻击|防火墙|权限|访问控制|身份认证|ACM|零信任'),
    ('嵌入式系统',r'嵌入式|RTOS'),('法律与知识产权',r'知识产权|著作权|专利|商标|侵权|法律|法规|标准化'),
    ('数据库',r'数据[仓库]|数据库|数据模型|关系模式|SQL|实体集|E-R|ER图|事务|数据挖掘|索引|Redis'),
    ('计算机网络',r'网络|通信|路由|TCP|IP地址|DNS|交换机|局域网|网关|协议'),
    ('计算机基础',r'操作系统|CPU|存储器|中断|计算机|磁盘|进程|二进制|前趋|编译|内存|补码|位图|寻址| Cache |堆栈|算法|复杂度'),
    ('新技术',r'大模型|人工智能|物联网|区块链|AIGC|Transformer|知识图谱|深度学习|大数据|机器学习|数字孪生|数字化转型'),
    ('项目管理',r'项目管理|开发管理|成本|进度|项目风险|关键路径|工期|挣值|PERT|招标'),
    ('系统架构',r'架构|体系结构|中间件|分布式|微服务|SOA|ATAM|可靠性|可用性|性能评价|容灾|云计算|云原生|网格计算|系统集成|系统设计|高并发'),
    ('软件工程',r'工程|测试|设计模式|需求|面向对象|UML|建模|系统分析|开发方法|软件开发|用例|迭代|瀑布|敏捷|软件过程|软件维护|接口|信息系统')
]
def categorize(*texts):
    for text in texts:
        for name,pattern in CATEGORIES:
            if re.search(pattern,text,re.I):
                return name
    return '综合知识'






UPSTREAM_REF = '16093de843f618c7c35af3e83b47644b5fae2c6f'
UPSTREAM = f'https://raw.githubusercontent.com/wujiaming88/awesome-ruankao/{UPSTREAM_REF}/'
URLS.update({'h24':UPSTREAM+'真题/系统架构设计师/2024年上半年/综合知识.md'})
for number in range(1,8):
    base=UPSTREAM+f'模拟题/系统架构设计师/2026年5月/模拟卷{number}/'
    URLS[f'c{number}']=base+'综合知识_题目.md'
    if number in (4,5):
        URLS[f'k{number}']=base+'案例分析_题目.md'


def restore_content(rows,src):
    """Only restore shared passages by matching all A-D options or the full case title."""
    def matching_options(section,x):
        opts=dict(re.findall(r'(?m)^- ([ABCD])\. (.+)$',section))
        return all(normalized(opts.get(k,''))==normalized(v) for k,v in x['options'].items())
    def restored(x,body,key):
        x['evidence'][0].update(originalStem=x['stem'],context=URLS[key])
        x['stem']=body
        x['sources'].append('共用材料 · wujiaming88/awesome-ruankao · CC BY-SA 4.0 · '+UPSTREAM_REF[:8])
    for x in rows:
        n=int(x['number'])
        if x['kind']=='choice' and x['term']=='2024年上半年' and n in (69,70,71,72,74,75):
            doc=src['h24']
            passage_no=68 if n<73 else 73
            chunk=doc.split(f'### 第{passage_no}题')[1].split('---')[0]
            body='\n\n'.join(line for line in chunk.splitlines() if len(line)>100)
            section=doc.split(f'### 第{n}题')[1].split('---')[0]
            if matching_options(section,x) and f'（{n}）' in body and f"**答案**: {x['answer']}" in section:
                restored(x,body+f'\n\n请选择第 {n} 空的答案。','h24')
                x['module']=x['topic']=x['title']='专业英语'
        if x['source']!='mock':
            continue
        if x['kind']=='choice' and 71<=n<=75:
            key='c'+x['term'][-1]
            doc=src[key]
            excerpt=doc.split('### 第71题')[0].split('### 第70题')[-1]
            paragraphs=[l.removeprefix('> ').replace('**','') for l in excerpt.splitlines() if len(l)>130 and re.match(r'^(?:> )?[A-Za-z]',l)]
            section=doc.split(f'### 第{n}题')[1].split('### 第')[0]
            if matching_options(section,x) and len(paragraphs)>=3:
                prompt=f'请选择第 {n} 空的答案。' if key=='c1' else x['stem']
                restored(x,'\n\n'.join(paragraphs+[prompt]),key)
                x['module']='专业英语'
            else:
                block(x,'英语阅读材料未匹配')
        if x['kind']=='case' and not x['stem'] and x['term'][-1] in '45':
            key='k'+x['term'][-1]
            section=src[key].split('## 试题')[n]
            if x['title'] in section.split('\n')[0]:
                restored(x,section.split('### 【说明】')[1].split('### 【问题')[0].strip().replace('**',''),key)


def mark_gaps(rows):
    group=collections.defaultdict(list)
    for x in rows:
        if x['kind']!='choice':
            continue
        if x['module']=='专业英语' and len(re.findall('[一-龥]',x['stem']))>=16 and len(re.findall('[A-Za-z]',x['stem']))<120:
            x['module']=categorize(x['stem'].replace('英语','').replace('英文',''))
            if x['title']=='专业英语':
                x['topic']=x['title']=x['module']
        s=normalized(x['stem'])
        if s.count('()')>=2 and not re.search(r'第[一二三四五\d]空',s):
            group[(x['term'],x['id'][0],s)].append(x)
    for (_,_,s),qs in group.items():
        nums=sorted(int(x['number']) for x in qs)
        if len(qs)==s.count('()') and nums==list(range(nums[0],nums[0]+len(nums))):
            for x in qs:
                x['stem']+=f"\n\n本题作答第 {int(x['number'])-nums[0]+1} 空。"


PETER_MODULES={
    '信息安全':'1 3 13 16 28 40 47', '系统架构':'2 5 9 11 29 33 34 38 43 49 50 55 56 57 61 62 63 65 66',
    '新技术':'4 6 12 14 20 21 23 25', '软件工程':'7 17 18 26 32 35 36 37 42 46 51 58 67 68',
    '法律与知识产权':'8 45 54','数据库':'10 41 44 52 53','计算机网络':'27',
    '计算机基础':'19 30 31 48 69 70','嵌入式系统':'39','项目管理':'22 64'
}

def read_sources(mirror):
    def read(key):
        if mirror:
            return (mirror/key).read_bytes()
        with urllib.request.urlopen(urllib.parse.quote(URLS[key],safe=':/'),timeout=40) as resp:
            body = resp.read(32*1024*1024)
        if len(body) >= 32*1024*1024:
            raise ValueError('Oversized source')
        return body
    with ThreadPoolExecutor(max_workers=5) as pool:
        return dict(zip(URLS,pool.map(read,URLS)))


def text(s):
    return re.sub(r'\n[ \t]{10,}','\n',str(s or '').strip())


def stem(s):
    return re.sub(r'^题目\s*[：:]\s*','',text(s))


def normalized(s):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))


def uid(prefix,key):
    return prefix+hashlib.sha256(key.encode('utf-8')).hexdigest()[:15]


def block(item,reason):
    item['blocked']=True
    item['issues'].append(reason)


def row(prefix,key,kind,term,num,src,mod,topic,title,body,where,path,**fields):
    topic = text(topic) or mod
    n = str(int(num))
    out = dict(id=uid(prefix,key),kind=kind,term=term,source=src,module=mod,
               topic=topic,number=n,title=text(title) or topic,stem=stem(body),
               options={},answer='',analysis='',parts=[],blocked=False,issues=[],
               sources=[f'{where} · {term} · {NAMES[kind]}第{n}题'],
               evidence=[dict(origin=prefix,key=key,source=path,number=n)])
    out.update(fields)
    if out['answer']:
        out['evidence'][0]['answer']=out['answer']
    return out


def andy(bank):
    for k,group in [('choice','choices'),('case','cases'),('essay','essays')]:
        for x in bank[group]:
            term=x['term']
            src='mock' if x['sourceType']=='mock' else ('recall' if int(term[:4])>=2023 else 'real')
            path=x['sourceFile']
            if k=='choice':
                n=x['questionNo']
            elif 'lightsoft-' in x['id']:
                n=int(urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)['index'][0])+1
            else:
                n=int(x['id'].rsplit('-',1)[1])
            mod=MODULE[x['module']]
            title=text(x.get('title'))
            body=x.get('stem') or x.get('description') or x.get('prompt') or ''
            if k=='essay' and '论题，依次' in title:
                match=re.search(r'围绕[“"《]?(.{4,40}?)[”"》]?论题',body)
                title=match[1].strip('“”《》"') if match else title.split('论题')[0]
            if not title or re.fullmatch('试题[一二三四五六七八九0-9]+',title):
                title=''
            knowledge=text(x.get('knowledge'))
            if knowledge in ('PDF自动抽取','综合知识'):
                knowledge=''
            if mod=='综合知识':
                mod=categorize(knowledge,title,body[:200])
            title=title or knowledge or mod
            out=row('a',x['id'],k,term,n,src,mod,knowledge or title,title,body,'AndyNull',path)
            if k=='choice':
                out.update(answer=x['answer'],options=x['options'],analysis=text(x['analysis']))
                out['evidence'][0]['answer']=x['answer']
            elif k=='case':
                out['parts']=[{
                    'label':text(p['question_label']),
                    'prompt':re.sub(r'^问题[：:][\d.]+\s*\n\s*','',text(p['prompt'])),
                    'answer':text(p['reference_answer'])
                } for p in x['subQuestions']]
            else:
                out['analysis']=text(x['writingPoints'])
            if x.get('answerSource'):
                out['sources'][0]+=' · AI 辅助参考答案'
                out['evidence'][0]['answerSource']=x['answerSource']
            yield out


def local(choices,subjective):
    for x in choices+subjective:
        k=x.get('itemType','choice')
        term=str(x['year'])+'年'+x['season']
        n=int(re.search(r'\d+',x['number'])[0]) if k=='choice' else int(x['id'][-2:])
        topic=text(x['topic'])
        if k=='case':
            topic=''
        body=x.get('stem') or x.get('prompt')
        mod=categorize(topic,body[:220])
        if k=='choice' and topic=='综合知识':
            topic=mod
        path=x['source'].split('；')[0]
        if k!='choice':
            path+=f" 第{x['sourcePageStart']}–{x['sourcePageEnd']}页"
        out=row('l',x['id'],k,term,n,'recall' if x['isRecall'] else 'real',
                mod,topic,x['title'] if k=='essay' else topic,body,'本地题库',path)
        out['sources'][0]+=' · '+x['status']
        out['evidence'][0]['status']=x['status']
        if k=='choice':
            out.update(answer=x['answer'],options=x['options'],analysis=text(x['analysis']))
            out['evidence'][0].update(answer=x['answer'],sourceId=x['sourceId'])
            for name in ('knowledgeZh','knowledgeEn'):
                if x.get(name):
                    out[name]=text(x[name])
        else:
            out['parts']=[dict(label=p['label'],prompt=text(p['prompt']),
                answer=text(x['referenceAnswer'].get('responses',{}).get(p['id'])))
                for p in x['requirements']]
        yield out


def recalled(src):
    term='2026年上半年'
    def entry(k,n,body,title='',mod=''):
        mod=mod or categorize(title,body)
        return row('p',f'{term}-{k}-{n}',k,term,n,'recall',mod,title,title,body,
                   'PeterGuy326 · 回忆重建',URLS[k])
    chunks=re.split(r'(?m)^### (\d+)\. 【题干】\s*',src['choice'])
    for n,body in zip(chunks[1::2],chunks[2::2]):
        body=re.sub(r'(?s)## 未收录题目.*?(?=\*\*答案：)','',body)
        question,rest=body.split('**答案：',1)
        prompt=question.split('\n- A.')[0]
        opts=dict(re.findall(r'(?m)^- ([ABCD])\. (.+)$',question))
        answer=rest[0]
        analysis=rest.split('**解析**：',1)[-1].strip().removesuffix('---').strip()
        assert len(opts)==4 and answer in opts
        out=entry('choice',n,prompt,mod=next((k for k,v in PETER_MODULES.items() if n in v.split()),''))
        out.update(answer=answer,options=opts,analysis=analysis)
        out['evidence'][0]['answer']=answer
        yield out
    cases=re.split(r'(?m)^# 试题(\d+)\s*',src['case'].split('## 答案验证')[0])
    names=['智慧养老与物联网','推荐系统与知识图谱','并发控制与数据库锁','智能门禁分层架构','网络入侵检测架构']
    mods=['新技术','新技术','数据库','系统架构','信息安全']
    for n,body in zip(cases[1::2],cases[2::2]):
        question,answer=body.strip().removesuffix('---').split('## 参考答案')
        question=question.replace('\n3.（10分）','\n【问题3】（10分）').replace('选项内容.空','')
        def split_parts(s):
            chunks=re.split(r'(?m)^【问题(\d+)】',s)
            return chunks[0].strip(),dict(zip(chunks[1::2],chunks[2::2]))
        stem_text,prompts=split_parts(question)
        _,answers=split_parts(answer)
        assert prompts.keys()==answers.keys() and len(prompts)>=2
        out=entry('case',n,stem_text.removeprefix('【说明】').strip(),names[int(n)-1],mods[int(n)-1])
        out['parts']=[{'label':'问题'+num,'prompt':p.strip(),'answer':answers[num].strip()}
                      for num,p in prompts.items()]
        yield out
    essays=re.split(r'(?m)^## 试题[一二三四]：([^\n]+)\n',src['essay'])
    for n,(title,body) in enumerate(zip(essays[1::2],essays[2::2]),1):
        prompt,answer=body.split('### 经验证的核心答题要点')
        out=entry('essay',n,prompt,title)
        out['analysis']=answer.strip().removesuffix('---').strip()
        yield out


def merge(public,local):
    def key(q):
        return q['term'],normalized(q['stem']),tuple(normalized(q['options'][k]) for k in 'ABCD')
    def by_key(items):
        table=collections.defaultdict(list)
        for x in items:
            if x['kind']=='choice' and x['source']!='mock':
                table[key(x)].append(x)
        return table
    ext,ours=by_key(public),by_key(local)
    out=list(public)
    for x in local:
        if x['kind']!='choice':
            out.append(x)
            continue
        candidates=ext.get(key(x),[])
        # Keep independent blanks with shared text separate.
        if len(candidates)!=1 or len(ours[key(x)])!=1:
            candidates=[q for q in candidates if q['number']==x['number']]
            if len([q for q in ours[key(x)] if q['number']==x['number']])!=1:
                candidates=[]
        if len(candidates)!=1:
            out.append(x)
            continue
        a=candidates[0]
        a['sources']+=x['sources']
        a['evidence']+=x['evidence']
        a['evidence'][1].update(topic=x['topic'])
        if x['stem']!=a['stem'] or x['options']!=a['options']:
            a['evidence'][1].update(stem=x['stem'],options=x['options'])
        if a['module']=='综合知识' and x['module']!='综合知识':
            a['module']=x['module']
        if x['topic']!='综合知识':
            a['topic']=a['title']=x['topic']
        if a['number']!=x['number']:
            a['issues'].append(f"版本重排，练题台第{a['number']}题对应本地第{x['number']}题")
        if a['answer']!=x['answer']:
            a['evidence'][0]['analysis']=a['analysis']
            a['evidence'][1]['analysis']=x['analysis']
            a['analysis']=f"答案待核对。练题台标注 {a['answer']}，本地标注 {x['answer']}。"
            block(a,'两份参考答案不同，暂不判分')
        elif x['analysis'] and x['analysis']!=a['analysis']:
            a['evidence'][0]['analysis']=a['analysis']
            a['analysis']=x['analysis']
        for field in ('knowledgeZh','knowledgeEn'):
            if field in x:
                a[field]=x[field]
    return out


# Manually reviewed prompt images. Never embed entire pages containing answers.
REVIEWED = set("""f7be21121990 d4ae75e0627c b27749dae647 198998eb533b c92febbf85a5
4baf735951ea 03e6e5f646de 885bca85cf23 f16fbbd1b428 1af8e52cba02 df949ba009fb
edf30f55648c 00cc25dbff5b 644d937740e7 b6ea7fddf0ee 442efdcfc063 c37c7734e79f
1057a7da42d6 b80c23aa514e a8b56faed729 5dfda10088cb dc63a59949cf 751dca89e43f
22398ebbd8f8 01a374d54eab 1902bede746e""".split())


def attach_media(rows,root,figures):
    source=root/'data'/'overtake-history-drafts.json'
    drafts=json.loads(source.read_text('utf-8-sig')) if source.is_file() else []
    media={(str(d['year']),str(int(d['id'][-3:]))):d for d in drafts if len(d['questionMedia'])==1}
    for x in rows:
        if x['kind']!='choice':
            continue
        fig=figures.get(x['evidence'][0]['key'])
        if fig:
            x['evidence'][0]['figureDefinition']=fig
        entry=media.get((x['term'][:4],x['number']))
        if entry:
            name=entry['questionMedia'][0]
            img=(root/name).resolve()
            if img.is_relative_to((root/'data'/'overtake-history-media').resolve()) and img.is_file():
                raw=img.read_bytes()
                digest=hashlib.sha256(raw).hexdigest()[:12]
                def plain(s): return re.sub(r'\W','',normalized(s))
                matches = plain(entry['stem'])==plain(x['stem']) or (
                    entry['year']==2010 and x['number'] in {'3','4'} and '200个整数变量' in plain(x['stem']))
                if (digest in REVIEWED and matches and
                    all(plain(entry['options'][k])==plain(x['options'][k]) for k in 'ABCD')):
                    x['figure']='data:image/png;base64,'+base64.b64encode(raw).decode('ascii')
                    x['evidence'][0]['imagePath']=name
                    x['sources'].append(f"配图 · 本地归档 {img.name}")
        if not x.get('figure') and fig:
            if fig.get('kind')=='layer-stack':
                description='由上至下：'+' / '.join(fig['layers'])
            elif fig.get('kind')=='mermaid':
                description=fig['code'].removeprefix('flowchart LR\n').replace('-->','→')
            else:
                continue
            x['stem']+='\n\n'+fig['caption']+'\n'+description
            x['evidence'][0]['figureText']=True


def validate(x):
    body=x['stem']
    if not body:
        x['stem']=x['title']
        block(x,'原材料缺少独立题干，请结合小问核对')
    if x['kind']=='choice':
        if (set(x['options'])!=set('ABCD') or any(not s.strip() for s in x['options'].values())
            or len(set(x['options'].values()))<4):
            block(x,'选项不完整或重复')
        if not x['blocked'] and x['answer'] not in x['options']:
            block(x,'没有可核对的答案')
        if re.search(r'^[(（]\d+[）)]处应填入|^第\d+题选项|含图片|此处省略|原题缺失|略，含图',body):
            block(x,'缺少题干、共用材料或公式')
        if x['term']=='2010年下半年' and x['number']=='16' and '性能 P 为： 其中' in body:
            block(x,'原题引用的性能公式缺失')
    if x['kind']=='case':
        if not x['parts'] or any(not p['prompt'] or not p['answer'] for p in x['parts']):
            block(x,'小问或参考答案缺失')
        body+='\n'+'\n'.join(i['prompt'] for i in x['parts'])
        if re.search('暂缺|题目缺失|图片缺失|原图缺失',body):
            block(x,'回忆材料不完整')
    cites=re.search(r'下图|下表|如图|如表|见图|见表|图\s*\d+\s*[-.]\s*\d+|表\s*\d+\s*[-.]\s*\d+',body)
    provided=bool(x.get('figure') or x['evidence'][0].get('figureText') or
                  re.search(r'\|[ \-:]+\||每条记录依次为|公式转录|mermaid|采用了表示层、业务逻辑层、数据访问层三层分离',body))
    if cites and not provided and x['kind']!='essay':
        block(x,'题干引用的图表需核对')
    if x['kind']=='choice' and x['blocked']:
        x['answer']=''
    assert x['sources'] and x['evidence'] and x['stem'].strip()
    assert x['kind']!='choice' or x['blocked'] or x['answer'] in x['options']


def publish(path,body):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.json.part')
    tmp.write_text(json.dumps(body,ensure_ascii=False,separators=(',',':'))+'\n','utf-8')
    tmp.replace(path)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--local-root',type=Path,default=BASE.parent/'ruankao-question-bank')
    p.add_argument('--inputs',type=Path,help='Optional offline mirrors named bank, figures, choice, case, essay')
    p.add_argument('--out',type=Path,default=BASE/'private')
    args=p.parse_args()
    root=args.local_root
    raw=read_sources(args.inputs)
    def decoded(key): return raw[key].decode('utf-8-sig')
    bank=json.loads(decoded('bank'))
    public=list(andy(bank))
    q,s=[json.loads((root/'backend'/'seed'/f'{key}.json').read_text('utf-8-sig'))
          for key in ('questions','subjective-items')]
    owned=list(local(q,s))
    extra=list(recalled({key:decoded(key) for key in NAMES}))
    def counts(rows):
        return {kind:sum(x['kind']==kind for x in rows) for kind in NAMES}
    assert counts(extra)=={'choice':67,'case':5,'essay':4}
    assert counts(public)=={k:len(bank[k+'s']) for k in NAMES}
    rows=merge(public,owned)+extra
    restore_content(public,{key:decoded(key) for key in URLS if key not in ('bank','figures')})
    mark_gaps(rows)
    attach_media(rows,root,json.loads(decoded('figures'))['figures'])
    for x in rows:
        validate(x)
    assert len(rows)==len({i['id'] for i in rows})
    evidence={(f['origin'],f['key']) for x in rows for f in x['evidence']}
    assert len(evidence)==len(owned)+len(public)+len(extra)
    rows.sort(key=lambda x:(x['source']=='mock',-int(x['term'][:4]),'上半年' in x['term'],
                        x['term'],list(NAMES).index(x['kind']),int(x['number']),x['id']))
    stats={'version':bank['generatedAt'],'terms':{},'raw':{'AndyNull':counts(public),
            'local':counts(owned),'PeterGuy326':counts(extra)},'merged':counts(rows),
           'matches':sum(len(i['evidence'])>1 for i in rows),
           'blocked':counts([x for x in rows if x['blocked']]),
           'figures':sum(bool(i.get('figure')) for i in rows),
           'reasons':collections.Counter(reason for x in rows if x['blocked'] for reason in x['issues']),
           'conflicts':[dict(id=x['id'],sources=x['sources']) for x in rows
                        if any('答案不同' in reason for reason in x['issues'])],
           'urls':URLS,
           'sha256':{k:hashlib.sha256(v).hexdigest() for k,v in raw.items()}}
    for term in dict.fromkeys(i['term'] for i in rows):
        subset=[x for x in rows if x['term']==term]
        stats['terms'][term]={**counts(subset),'blocked':sum(x['blocked'] for x in subset)}
    publish(args.out/'bank.json',rows)
    publish(args.out/'coverage.json',stats)
    print(json.dumps({k:v for k,v in stats.items() if k not in ('terms','urls','sha256')},ensure_ascii=False))


if __name__=='__main__':
    main()
