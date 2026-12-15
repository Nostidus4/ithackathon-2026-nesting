import re, json, shutil, os, sys
SC=os.path.join(os.path.dirname(os.path.abspath(__file__)),'_work')
PROP=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL=SC+'/tpl'; OUT=SC+'/out'
shutil.rmtree(OUT,ignore_errors=True); shutil.copytree(TPL,OUT)
s=open(TPL+'/word/document.xml',encoding='utf8').read()
parts=json.load(open(SC+'/btc_parts.json',encoding='utf8'))
VN="KAS: Tối ưu sơ đồ cắt vải theo bộ sản phẩm lặp lại bằng phân rã khối và tối thiểu hóa chồng lấn"
EN="Kit-Aware Sparrow: Exploiting Repeated Garment Kits for 2D Irregular Marker Making"

# ---- split body into top-level elements
bi=s.index('<w:body>')+len('<w:body>'); be=s.rindex('</w:body>')
head=s[:bi]; tail=s[be:]; body=s[bi:be]
els=[]; depth=0; start=0
for m in re.finditer(r'<(/?)([\w:]+)([^>]*?)(/?)>',body):
    close,name,attrs,selfc=m.groups()
    if close: depth-=1
    elif not selfc: depth+=1
    if depth==0:
        els.append(body[start:m.end()]); start=m.end()
assert start==len(body), (start,len(body))
assert len(els)==114, len(els)   # 0..113 (113 = sectPr)

def ph(text,sz=None,color='000000',extra=''):
    szx=f'<w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/>' if sz else ''
    return f'<w:r><w:rPr><w:color w:val="{color}"/>{szx}<w:highlight w:val="yellow"/></w:rPr><w:t xml:space="preserve">{text}</w:t></w:r>'
def run(text,sz=26,b=False,i=False):
    return f'<w:r><w:rPr>{"<w:b/>" if b else ""}{"<w:i/>" if i else ""}<w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/></w:rPr><w:t xml:space="preserve">{text}</w:t></w:r>'

removed=[]
# ---- cover title box (Choice + Fallback copies)
e=els[28]
pat=re.compile(r'(<w:p><w:pPr><w:pStyle w:val="Normal"/><w:tabs><w:tab w:val="clear" w:pos="720"/><w:tab w:val="center" w:pos="5245" w:leader="none"/></w:tabs><w:spacing w:before="0" w:after="96"/><w:rPr><w:b/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr></w:pPr>)<w:r><w:rPr><w:b/><w:color w:val="4F6228"/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr></w:r></w:p>')
assert len(pat.findall(e))==2
e=pat.sub(lambda m: m.group(1).replace('<w:tab w:val="center" w:pos="5245" w:leader="none"/>','')+f'<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:b/><w:color w:val="000000"/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr><w:t>{VN}</w:t></w:r></w:p>',e)
els[28]=e

# ---- cover template artefacts: stray 'Minh' text run (hidden behind shapes) and empty 'Hồ sơ gồm' field
STRAY='<w:r><w:rPr></w:rPr><w:t xml:space="preserve"> </w:t></w:r><w:r><w:rPr></w:rPr><w:t>Minh</w:t></w:r>'
assert els[0].count(STRAY)==2
els[0]=els[0].replace(STRAY,'')
assert 'Hồ sơ gồm' in els[48]
els[48]='<w:p><w:pPr><w:pStyle w:val="Normal"/><w:rPr></w:rPr></w:pPr></w:p>'
# ---- cover participants table
e=els[37]
def hlrun(text): return f'<w:r><w:rPr><w:color w:val="000000"/><w:szCs w:val="24"/><w:highlight w:val="yellow"/></w:rPr><w:t>{text}</w:t></w:r>'
for old,new in [('Nguyễn Văn A','«ĐIỀN: Họ tên»'),('0909123456','«ĐIỀN»'),('abc@gmail.com','«ĐIỀN: Email»')]:
    r=f'<w:r><w:rPr><w:color w:val="000000"/><w:szCs w:val="24"/></w:rPr><w:t>{old}</w:t></w:r>'
    assert e.count(r)==2,(old,e.count(r)); e=e.replace(r,hlrun(new))
EMPTY='<w:r><w:rPr><w:color w:val="000000"/><w:szCs w:val="24"/></w:rPr></w:r></w:p></w:tc>'
rows=e.split('<w:tr>')
for ri,row in enumerate(rows):
    if 'Tham gia' in row:
        cells=row.split('<w:tc>')
        for ci,txt in [(2,'«ĐIỀN: Họ tên»'),(4,'«ĐIỀN»'),(5,'«ĐIỀN: Email»')]:
            assert EMPTY in cells[ci],(ri,ci)
            cells[ci]=cells[ci].replace(EMPTY,hlrun(txt)+'</w:p></w:tc>',1)
        rows[ri]='<w:tc>'.join(cells)
e='<w:tr>'.join(rows)
els[37]=e

# ---- remove [QUAN TRỌNG] box (red BTC notice)
for i in range(56,61): removed.append(''.join(re.findall(r'<w:t[^>]*>([^<]*)</w:t>',els[i]))); els[i]=''
# ---- A1
e=els[63]; assert 'Vui lòng điền tên nhóm' in e
els[63]=re.sub(r'<w:r>.*</w:r>','<w:r><w:rPr><w:b/><w:bCs/><w:sz w:val="26"/><w:szCs w:val="26"/><w:highlight w:val="yellow"/></w:rPr><w:t>«ĐIỀN: tên nhóm»</w:t></w:r>',e)
# ---- A2
els[65]=els[65].replace('</w:p>',run(VN,26)+'</w:p>')
els[73]=els[73].replace('</w:p>',run(' '+EN,26)+'</w:p>')
for i in range(66,72): removed.append(''.join(re.findall(r'<w:t[^>]*>([^<]*)</w:t>',els[i]))); els[i]=''
# ---- A3 rows
def rebuild(i,segs):
    ppr=re.search(r'<w:pPr>.*?</w:pPr>',els[i]).group(0)
    x=''
    for kind,t in segs:
        if kind=='L': x+=run(t,26)
        elif kind=='P': x+=ph(t,26)
        else: x+='<w:r><w:rPr><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr><w:tab/></w:r>'
    els[i]=f'<w:p>{ppr}{x}</w:p>'
rebuild(76,[('L','Họ và tên: '),('P','«ĐIỀN: Họ và tên»'),('T','')])
rebuild(77,[('L','Khoa: '),('P','«ĐIỀN: Khoa»'),('T','')])
rebuild(78,[('L','Trường: '),('P','«ĐIỀN: Trường»'),('T','')])
rebuild(79,[('L','Mã số sinh viên: '),('P','«ĐIỀN: MSSV»'),('T','')])
rebuild(80,[('L','Ngày, tháng, năm sinh: '),('P','«ĐIỀN»'),('T',''),('L','Nam/ Nữ: '),('P','«ĐIỀN»'),('T','')])
rebuild(81,[('L','Địa chỉ: '),('P','«ĐIỀN: Địa chỉ»'),('T','')])
rebuild(82,[('L','Điện thoại: '),('P','«ĐIỀN: SĐT»'),('T',''),('L','Email: '),('P','«ĐIỀN: Email»'),('T','')])
# ---- A5 table
e=els[86]
trs=e.split('<w:tr>')   # [prefix, header, "Thành viên", r1..r4]
assert len(trs)==7,len(trs)
# "Thành viên (KHÔNG bao gồm Nhóm trưởng)": drop red/yellow instruction formatting
old='<w:rPr><w:b/><w:bCs/><w:color w:val="FF0000"/><w:sz w:val="24"/><w:szCs w:val="24"/><w:highlight w:val="yellow"/><w:lang w:val="vi-VN"/></w:rPr><w:t>(KHÔNG bao gồm Nhóm trưởng)</w:t>'
assert old in trs[2]
trs[2]=trs[2].replace(old,'<w:rPr><w:i/><w:sz w:val="24"/><w:szCs w:val="24"/><w:lang w:val="vi-VN"/></w:rPr><w:t>(không bao gồm Nhóm trưởng)</w:t>')
W=[513,1698,1328,1774,1288,1443,1419]
DB=''.join(f'<w:{k} w:val="dotted" w:sz="4" w:space="0" w:color="000000"/>' for k in ['top','start','bottom','end'])
def cell(w,inner,jc='left'):
    return f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/><w:tcBorders>{DB}</w:tcBorders><w:vAlign w:val="center"/></w:tcPr><w:p><w:pPr><w:pStyle w:val="Normal"/><w:widowControl w:val="false"/><w:spacing w:before="40" w:after="40"/><w:jc w:val="{jc}"/></w:pPr>{inner}</w:p></w:tc>'
for n in range(1,5):
    cs=cell(W[0],run(str(n),24),'center')+cell(W[1],ph('«ĐIỀN: Họ tên»',22))
    for w in W[2:]: cs+=cell(w,ph('«ĐIỀN»',22))
    trs[2+n]='<w:trPr></w:trPr>'+cs+'</w:tr>'+('</w:tbl>' if n==4 else '')
els[86]='<w:tr>'.join(trs)

# ---- B sections
def hd_spacing(x): 
    return x.replace('w:before="120" w:after="240"','w:before="280" w:after="120"').replace('w:before="0" w:after="240"','w:before="280" w:after="120"')
for i in (89,91,93,95,97,107): els[i]=hd_spacing(els[i])
els[88]=els[88]+parts['sections']['B0']
def setsec(hidx,rng,key):
    for i in rng:
        removed.append(''.join(re.findall(r'<w:t[^>]*>([^<]*)</w:t>',els[i]))); els[i]=''
    els[hidx]+=parts['sections'][key]
setsec(89,[90],'B1'); setsec(91,[92],'B2'); setsec(93,[94],'B3'); setsec(95,[96],'B4')
setsec(97,range(98,107),'B5'); setsec(107,[108,109],'B6')
# spacer paragraph between B6 content and signature table
els[107]+=gap if False else '<w:p><w:pPr><w:pStyle w:val="Normal"/><w:spacing w:before="0" w:after="200"/></w:pPr></w:p>'
# ---- signature table
e=els[110]
d='<w:r><w:rPr><w:i/><w:sz w:val="24"/><w:szCs w:val="24"/><w:lang w:val="pt-BR"/></w:rPr><w:t>Ngày ......  tháng ...... năm ....</w:t></w:r>'
assert d in e
e=e.replace(d,'<w:r><w:rPr><w:i/><w:sz w:val="24"/><w:szCs w:val="24"/><w:highlight w:val="yellow"/><w:lang w:val="pt-BR"/></w:rPr><w:t>«ĐIỀN: Ngày … tháng … năm 2026»</w:t></w:r>')
k='<w:t>(Họ tên, chữ ký)</w:t></w:r></w:p>'
assert k in e
e=e.replace(k,k+'<w:p><w:pPr><w:pStyle w:val="Normal"/><w:spacing w:before="120" w:after="0"/><w:ind w:end="-28"/><w:jc w:val="center"/></w:pPr>'+ph('«ĐIỀN: chữ ký và họ tên nhóm trưởng»',24)+'</w:p>')
e=e.replace('w:val="3447"','w:val="500"')
rr=e.split('<w:tr>')
rr[1]=rr[1].replace('<w:pStyle w:val="Normal"/>','<w:pStyle w:val="Normal"/><w:keepNext/>')
e='<w:tr>'.join(rr)
els[110]=e+parts['sections'].get('AP','')
# ---- section break + trailing blank page
sect=re.search(r'<w:sectPr>.*?</w:sectPr>',els[111]).group(0)
els[111]=''; els[112]=''; els[113]=sect

nb=''.join(els)
open(OUT+'/word/document.xml','w',encoding='utf8').write(head+nb+tail)

# ---- rels, media, numbering
rels=open(OUT+'/word/_rels/document.xml.rels',encoding='utf8').read()
add=''
os.makedirs(OUT+'/word/media',exist_ok=True)
for im in parts['imgs']:
    shutil.copy(im['src'],OUT+'/word/'+im['target'])
    add+=f'<Relationship Id="{im["rid"]}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="{im["target"]}"/>'
open(OUT+'/word/_rels/document.xml.rels','w',encoding='utf8').write(rels.replace('</Relationships>',add+'</Relationships>'))
nm=open(OUT+'/word/numbering.xml',encoding='utf8').read()
absn='<w:abstractNum w:abstractNumId="90"><w:multiLevelType w:val="hybridMultilevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/><w:pPr><w:tabs><w:tab w:val="num" w:pos="540"/></w:tabs><w:ind w:left="540" w:hanging="270"/></w:pPr><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman" w:hint="default"/></w:rPr></w:lvl></w:abstractNum>'
i=nm.index('<w:num w:numId="1">')
nm=nm[:i]+absn+nm[i:]
nm=nm.replace('</w:numbering>','<w:num w:numId="90"><w:abstractNumId w:val="90"/></w:num></w:numbering>')
open(OUT+'/word/numbering.xml','w',encoding='utf8').write(nm)
json.dump(removed,open(SC+'/removed.json','w',encoding='utf8'),ensure_ascii=False,indent=1)
print('ok')

cp=OUT+'/docProps/core.xml'
x=open(cp,encoding='utf8').read().replace('<dc:title>Chapters</dc:title>','<dc:title>Thuyết minh đề tài IT Hackathon 2026 — KAS</dc:title>')
open(cp,'w',encoding='utf8').write(x)
