import json,subprocess,re,sys
pdf='BaoCao_KyThuat_KAS-AI.pdf'
n=int(re.search(r'Pages:\s+(\d+)',subprocess.run(['pdfinfo',pdf],capture_output=True,text=True).stdout).group(1))
heads=json.load(open('_headings.json'))
txt=[]
for p in range(1,n+1):
    t=subprocess.run(['pdftotext','-f',str(p),'-l',str(p),'-layout',pdf,'-'],capture_output=True,text=True).stdout
    txt.append(re.sub(r'\s+',' ',t))
norm=lambda s: re.sub(r'\s+',' ',s)
pages={}
start=3  # skip cover+toc pages (searched after first toc)
# find first body page: page containing 'Tóm tắt điều hành' heading beyond TOC
toc_pages=[i for i,t in enumerate(txt) if 'MỤC LỤC' in t]
first=max(toc_pages)+1 if toc_pages else 1
# TOC may span several pages: body starts at first page after TOC pages that lacks dotted leaders
while first<n and '.....' in txt[first]: first+=1
cur=first
for h in heads:
    key=norm(h['text'])[:45]
    found=None
    for p in range(cur,n):
        if key in txt[p]: found=p; break
    if found is None:
        print('NOT FOUND',h['text']); continue
    pages[h['text']]=found+1; cur=found
json.dump(pages,open('_toc_pages.json','w'),ensure_ascii=False)
print(n,'pages; toc pages',[p+1 for p in toc_pages],'body starts',first+1)
