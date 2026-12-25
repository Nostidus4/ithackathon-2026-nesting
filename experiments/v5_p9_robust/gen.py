import json, math, random, os, sys
OUT='results/bench/v5_p9_robust/inst'
R=random.Random(1)
def rect(w,h,x0=0,y0=0): return [[x0,y0],[x0+w,y0],[x0+w,y0+h],[x0,y0+h]]
def poly_blob(n,r,cx=0,cy=0):
    return [[round(cx+r*(0.7+0.3*math.sin(3*k))*math.cos(2*math.pi*k/n),6),round(cy+r*(0.7+0.3*math.sin(3*k))*math.sin(2*math.pi*k/n),6)] for k in range(n)]
def circ(i,r,q=1): return dict(id=i,quantity=q,radius=r)
def pl(i,v,q=1): return dict(id=i,quantity=q,vertices=v)
def save(name,L,W,pieces): json.dump(dict(L=L,W=W,pieces=pieces),open(f'{OUT}/{name}.json','w'))
def scale(v,s,ox=0,oy=0): return [[round(x*s+ox,6),round(y*s+oy,6)] for x,y in v]
base=lambda: [pl('A',rect(300,200),2),pl('B',[[0,0],[200,0],[200,100],[100,100],[100,300],[0,300]],2),pl('C',[[0,0],[250,0],[125,220]],3)]
save('c01_circles_only',6000,1500,[circ('c1',100,4),circ('c2',50,6),circ('c3',200,2)])
save('c02_circ_poly',6000,1500,base()+[circ('c1',80,3)])
save('c03_radius1',6000,1500,[circ('c1',1,40)])
save('c04_circ_gt_halfW',6000,1500,[circ('c1',700,2),circ('c2',60,5)])
save('c04b_circ_exact_fit',6000,1500,[circ('c1',750,1)])  # diameter 1500 exact
save('c04c_circ_too_big',6000,1500,[circ('c1',751,1),circ('c2',50,2)])
save('c05_unfit_only',6000,1500,base()+[pl('X',rect(7000,100),1)])
save('c05b_unfit_all',6000,1500,[pl('X',rect(7000,7000),1)])
save('c06_L3000W1000',3000,1000,base())
save('c06b_L10000W2000',10000,2000,base())
save('c06c_L1500W6000',1500,6000,base())  # W > L
save('c06d_square',2000,2000,base())
save('c06e_tiny',300,300,[pl('A',rect(100,100),2)])
save('c07_scale0.1',6000,1500,[pl(p['id'],scale(p['vertices'],0.1),p['quantity']) for p in base()])
save('c07b_scale3',6000,1500,[pl(p['id'],scale(p['vertices'],3),p['quantity']) for p in base()])
save('c07c_offset1e5',6000,1500,[pl(p['id'],scale(p['vertices'],1,100000.123456,-99999.654321),p['quantity']) for p in base()])
save('c07d_6dec',6000,1500,[pl(p['id'],scale(p['vertices'],1.123457,0.123457,0.654321),p['quantity']) for p in base()])
save('c07e_negcoords',6000,1500,[pl(p['id'],scale(p['vertices'],1,-5000,-3000),p['quantity']) for p in base()])
save('c08_poly256',6000,1500,[pl('P',poly_blob(256,300),3)])
save('c08b_poly256_x5',6000,1500,[pl('P%d'%i,poly_blob(256,150+20*i),2) for i in range(5)])
save('c08c_triangle',6000,1500,[pl('T',[[0,0],[100,0],[0,100]],10)])
tri=[[0,0],[100,0],[100,0],[100,50],[100,100],[50,100],[0,100],[0,100],[0,50]]
save('c08d_collinear_dup',6000,1500,[pl('Q',tri,6),pl('A',rect(300,200),2)])
sm=[[0,0],[100,0],[100.001,0.002],[100.002,0.004],[100,100],[0,100],[0,50.005],[0,50.001]]
save('c08e_tiny_edges',6000,1500,[pl('Q',sm,6)])
save('c08f_sliver',6000,1500,[pl('S',rect(1000,1.5),3),pl('A',rect(300,200),2)])
save('c08g_sliver_thin',6000,1500,[pl('S',rect(1000,0.01),2),pl('A',rect(300,200),2)])
save('c08h_aspect50',6000,1500,[pl('S',rect(1000,20),4),pl('A',rect(300,200),2)])
save('c08i_sliver_diag',6000,1500,[pl('S',[[0,0],[1000,500],[1000,501.5]],4),pl('A',rect(300,200),2)])
many=[pl('P%02d'%i,poly_blob(R.choice([3,5,8,20]),R.uniform(30,100)),1) for i in range(30)]
save('c09_30types_1each',6000,1500,many)
many2=[pl('P%02d'%i,poly_blob(R.choice([4,6,12]),R.uniform(30,70)),1 if i>=10 else 2) for i in range(20)]  # 30 pieces
save('c09b_20types_30pcs',6000,1500,many2)
save('c09c_qty40',6000,1500,[pl('A',rect(100,60),40)])
save('c09d_qty40_circle',6000,1500,[circ('c',60,40)])
save('c09e_30types_40pcs',6000,1500,[pl('P%02d'%i,poly_blob(R.choice([4,7,15]),R.uniform(25,90)),2 if i<10 else 1) for i in range(30)])
# CW
d=json.load(open('data/official_repo/train/set_000003.json'))
for p in d['pieces']:
    if 'vertices' in p: p['vertices']=p['vertices'][::-1]
json.dump(d,open(f'{OUT}/c10_cw_train3.json','w'))
save('c11_fit1499_9',6000,1500,[pl('A',rect(300,1499.9),2),pl('B',rect(100,100),2)])
save('c11b_fit1500',6000,1500,[pl('A',rect(300,1500),1),pl('B',rect(100,100),2)])
save('c11c_over1500_diag',6000,1500,[pl('A',rect(1600,10),2),pl('B',rect(100,100),2)])
save('c11d_over_barely',6000,1500,[pl('A',rect(1500.5,100),1)])
save('c11e_fitL',6000,1500,[pl('A',rect(6000,100),1)])
save('c11f_fitL_2',6000,1500,[pl('A',rect(6000,700),2),pl('B',rect(100,100),2)])
save('c12_huge_ub',6000,1500,[pl('A',rect(3,3),1)])
save('c12b_huge_ub_circle',6000,1500,[circ('c',1,1)])
save('c12c_huge_ub2',6000,1500,[pl('A',rect(10,10),1),pl('B',[[0,0],[10,0],[0,10]],1)])
# extras
save('x01_float_LW',6000.5,1500.5,base())
save('x02_int_coords_ints',6000,1500,[pl('A',[[0,0],[50,0],[50,50],[0,50]],40)])
save('x03_ccw_start_offset',6000,1500,[pl('A',[[50,50],[0,50],[0,0],[50,0]],5)])  # CW square
save('x04_radius_float',6000,1500,[dict(id='c',quantity=3,radius=50.5)])
save('x05_numeric_id',6000,1500,[dict(id=7,quantity=2,vertices=rect(100,100)),dict(id='é"q',quantity=2,vertices=rect(50,50))])
save('x06_collinear_all',6000,1500,[pl('A',[[0,0],[10,0],[20,0]],1),pl('B',rect(100,100),2)])
save('x07_nonconvex_spiral',6000,1500,[pl('S',[[0,0],[300,0],[300,300],[60,300],[60,120],[240,120],[240,240],[120,240],[120,180],[180,180],[180,200],[100,200],[100,260],[280,260],[280,20],[20,20],[20,300],[0,300]],2)])
save('x08_circle_with_big_poly',6000,1500,[circ('c',400,3),pl('A',rect(1000,400),2)])
save('x09_circ_r1500',6000,1500,[circ('c',1500,1)])
save('x10_thin_circles_many',6000,1500,[circ('c%d'%i,1+i,1) for i in range(30)])
save('x11_pcs_gt40',6000,1500,[pl('A',rect(50,50),60)])
save('x12_hexagon_tight',6000,1500,[pl('H',[[round(100*math.cos(math.pi/3*k),6),round(100*math.sin(math.pi/3*k),6)] for k in range(6)],8)])
save('x13_L_eq_W_small_piece_larger_than_half',1000,1000,[pl('A',rect(600,600),1)])
