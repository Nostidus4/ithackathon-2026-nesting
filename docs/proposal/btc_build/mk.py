b=open('content_b.js',encoding='utf8').read()
b=b.replace('const refsAt = c.length;','const refsAt = c.length;\nconst c2 = [];')
b=b.replace('const c2 = [];\nc2.push(H2("B5.','c2.push(H2("B5.')
open('all.js','w',encoding='utf8').write(open('head.js',encoding='utf8').read()+b+open('tail.js',encoding='utf8').read())
