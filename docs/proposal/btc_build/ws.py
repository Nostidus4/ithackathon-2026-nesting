import glob,subprocess
for f in glob.glob('g-*.pgm'): __import__('os').remove(f)
subprocess.run(['pdftoppm','-r','30','-gray','ThuyetMinh_ITHackathon2026_BTC.pdf','g'])
out=[]
for f in sorted(glob.glob('g-*.pgm')):
    d=open(f,'rb').read()
    parts=d.split(b'\n',3); w,h=map(int,parts[1].split()); px=parts[3]
    last=0
    for y in range(h-25):
        row=px[y*w:(y+1)*w]
        if min(row)<200: last=y
    out.append('%s:%d%%'%(f[2:4],round(100*last/h)))
print(' '.join(out))
