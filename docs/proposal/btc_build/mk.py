import re
b=open('content_b.js',encoding='utf8').read()
b=b.replace('const refsAt = c.length;','const refsAt = c.length;\nconst c2 = [];')
b=b.replace('const c2 = [];\nc2.push(H2("B5.','c2.push(H2("B5.')
h=open('head.js',encoding='utf8').read()
# figure numbering follows the order in which FIG(...) calls appear in content_b.js
order=re.findall(r'FIG\("(\w+)"',b)
h=re.sub(r'const FIG_ORDER = \[.*?\];','const FIG_ORDER = %s;'%str(order).replace("'",'"'),h)
h=re.sub(r'const TAB_ORDER = \[.*?\];','const TAB_ORDER = %s;'%str(re.findall(r'TAB\("(\w+)"',b)).replace("'",'"'),h)
open('all.js','w',encoding='utf8').write(h+b+open('tail.js',encoding='utf8').read())
