"""Population-density layer: 2020 Census blocks clipped to the city's land, density classes,
and the population-weighted and geometric centers of every arrondissement, ring, Rings 1-2 and the city.
Reads arr.json, blocks2020.geojson (TIGERweb 2020 blocks with POP100) and mapdata.json; writes mapdata.json['den']."""
import json, math
from shapely.geometry import shape, Point, mapping
from shapely.ops import unary_union, transform
from pyproj import Transformer
fwd=Transformer.from_crs(4326,26910,always_xy=True).transform
inv=Transformer.from_crs(26910,4326,always_xy=True).transform
d=json.load(open('mapdata.json'))
A={k:shape(v).buffer(0) for k,v in json.load(open('arr.json')).items()}
AM={k:transform(fwd,g) for k,g in A.items()}
LAND=unary_union(list(A.values()))
LON0,LAT0=-122.5155,37.8335; K=math.cos(math.radians(37.765)); SC=1000/((-122.355-LON0)*K)
P=lambda lon,lat:((lon-LON0)*K*SC,(LAT0-lat)*SC)
tp=lambda g:transform(lambda x,y,z=None:P(x,y),g)
def ring_d(cs):
    o=[]
    for x,y in cs:
        s=f'{x:.1f},{y:.1f}'
        if not o or o[-1]!=s: o.append(s)
    return 'M'+'L'.join(o)+'Z' if len(o)>2 else ''
def poly_d(g,tol=0.25):
    g=g.simplify(tol); out=''
    for p in getattr(g,'geoms',[g]):
        if p.geom_type!='Polygon' or p.is_empty: continue
        out+=ring_d(p.exterior.coords)+''.join(ring_d(r.coords) for r in p.interiors)
    return out
BR=[0,5000,10000,20000,40000,80000,160000]   # residents per sq mi (class lower bounds; class 0 = no residents)
blocks=[]
for f in json.load(open('blocks2020.geojson'))['features']:
    pr=f['properties']
    if not pr['AREALAND']: continue
    g=shape(f['geometry']).buffer(0).intersection(LAND)
    if g.is_empty or g.area<1e-10: continue
    gm=transform(fwd,g); pop=int(pr['POP100'])
    dens=pop/(pr['AREALAND']/2589988.11)              # density on the Census land area of the block
    c=gm.centroid if gm.contains(gm.centroid) else gm.representative_point()
    arr=next((k for k,a in AM.items() if a.contains(c)),None)
    if arr is None: arr=min(AM,key=lambda k:AM[k].distance(c))
    cls=0 if pop==0 else sum(1 for b in BR[1:] if dens>=b)+1
    blocks.append(dict(g=g,pop=pop,c=(gm.centroid.x,gm.centroid.y),arr=arr,cls=cls))
print('blocks on land',len(blocks),'pop',sum(b['pop'] for b in blocks))
classes=[]
for c in range(0,len(BR)+1):
    gs=[b['g'] for b in blocks if b['cls']==c]
    if not gs: continue
    u=tp(unary_union([x.buffer(1e-6) for x in gs]))
    classes.append(dict(c=c,d=poly_d(u)))
# centers
arrn={a['id']:a for a in d['arr']}
rings={r['id']:r['members'] for r in d['rings']}
units=[('city','city','San Francisco',list(A))]
units+=[('ring',r,{'r1':'Ring 1','r2':'Ring 2','r3':'Ring 3'}[r],m) for r,m in rings.items()]
units+=[('ring','r12','Rings 1–2',rings['r1']+rings['r2'])]
units+=[('arr',a['id'],f"{a['n']}{'er' if a['n']==1 else 'e'} · {a['name']}",[a['id']]) for a in sorted(d['arr'],key=lambda a:a['n'])]
def compass(dx,dy):
    ang=(math.degrees(math.atan2(dx,dy))+360)%360
    return ['north','northeast','east','southeast','south','southwest','west','northwest'][int((ang+22.5)//45)%8]
cen=[]; stats={}
for lvl,uid,label,mem in units:
    geo=unary_union([AM[m] for m in mem]); gc=geo.centroid
    bs=[b for b in blocks if b['arr'] in mem]; pop=sum(b['pop'] for b in bs)
    px=sum(b['pop']*b['c'][0] for b in bs)/pop; py=sum(b['pop']*b['c'][1] for b in bs)/pop
    for kind,(x,y) in (('pop',(px,py)),('geo',(gc.x,gc.y))):
        sx,sy=P(*inv(x,y)); cen.append(dict(l=lvl,id=uid,t=label,k=kind,x=round(sx,1),y=round(sy,1)))
    dist=math.hypot(px-gc.x,py-gc.y)
    mi2=geo.area/2589988.11
    stats[uid]=dict(pop=pop,mi2=round(mi2,2),dens=round(pop/mi2),off=round(dist),dir=compass(px-gc.x,py-gc.y),label=label)
    print(f'{label:24s} pop {pop:7d}  {pop/mi2:8.0f}/mi2  pop-center {dist:5.0f} m {compass(px-gc.x,py-gc.y)} of geometric center')
d['den']=dict(br=BR,classes=classes,centers=cen,stats=stats)
json.dump(d,open('mapdata.json','w'),separators=(',',':'))
print('den bytes',len(json.dumps(d['den'],separators=(',',':'))))
