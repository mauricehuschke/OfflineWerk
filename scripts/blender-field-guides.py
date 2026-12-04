"""Build the original field study models, editable sources and offline previews with Blender 5."""
from math import cos, sin, pi, tau
from pathlib import Path
import json
import struct
import zipfile
import sys

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src/offlinewerk/static/field"
SOURCES = ROOT / "artwork/field"
PRACTICE = """household-outage-plan contacts-and-meeting-points inventory-and-rotation water-stock
choose-a-shelter-site tent-and-tarp-practice overhand-knot-practice permitted-small-campfire route-card
fire-and-co-prevention equipment-triage small-device-energy-budget zipper-repair""".split()
CLINICAL = "severe-bleeding thermal-burn forearm-fracture ankle-sprain cold-exposure head-impact breathing-check".split()
NATURE = "wild-garlic lily-valley autumn-crocus bilberry nightshade elder bramble st-johns-wort foxglove chanterelle fly-agaric deathcap".split()

PALETTE = {
    "leaf": (.085,.30,.065), "vein": (.20,.41,.105), "stem": (.18,.31,.075), "bark": (.24,.14,.085),
    "ivory": (.88,.84,.69), "white": (.92,.94,.87), "gold": (.99,.57,.055), "lilac": (.67,.23,.55),
    "ink": (.035,.045,.055), "berry": (.055,.035,.095), "blue": (.11,.23,.38), "red": (.75,.063,.034),
    "steel": (.45,.52,.52), "fabric": (.08,.33,.32), "paper": (.87,.78,.58), "hide": (.56,.30,.18),
    "olive": (.34,.37,.11), "timber": (.46,.30,.14), "water": (.20,.58,.68), "gauze": (.86,.84,.77),
}
def mat(key):
    m = bpy.data.materials.get(key)
    if m is None:
        m = bpy.data.materials.new(key)
        m.diffuse_color = (*PALETTE[key],1)
        m.use_nodes = True
        shader = m.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value = m.diffuse_color
        shader.inputs['Roughness'].default_value = .38 if key in ('berry','steel','water') else .71
        if key == 'steel':
            shader.inputs['Metallic'].default_value = .48
    return m

def finish(name, key, smooth=False):
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat(key))
    if smooth:
        for poly in obj.data.polygons:
            poly.use_smooth = True
    return obj

def ball(name, center, radii, key):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, location=center)
    obj = finish(name, key, True)
    obj.scale = radii
    return obj

def block(name, center, dims, key, bevel=.035):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj = finish(name, key)
    obj.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        mod = obj.modifiers.new("Rounded edge", "BEVEL")
        mod.width = min(bevel,min(dims)*.3)
        mod.segments = 3
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj

def rod(name,a,b,r1,key,r2=None):
    a,b=Vector(a),Vector(b)
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=r1, radius2=r1 if r2 is None else r2,
                                    depth=(b-a).length, location=(a+b)/2)
    obj=finish(name,key,True)
    obj.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler()
    return obj

def mesh(name,verts,faces,key,smooth=True):
    data=bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    data.update()
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    data.materials.append(mat(key))
    for poly in data.polygons:
        poly.use_smooth=smooth
    return obj

def surface(name, rows, key):
    width=len(rows[0])
    faces=[(i*width+j,i*width+(j+1)%width,(i+1)*width+(j+1)%width,(i+1)*width+j)
           for i in range(len(rows)-1) for j in range(width)]
    return mesh(name,[v for row in rows for v in row],faces,key)

def leaf(base, angle, length, width, rise, key="leaf", teeth=False):
    rows=[]
    for i in range(19):
        t=i/18
        breadth=max(.004,sin(pi*t)**.86)*width*(.85 if teeth and i%2 else 1)
        height=rise*t+.11*sin(pi*t)
        rows.append([(base[0]+length*t*cos(angle)-side*breadth*sin(angle),
                      base[1]+length*t*sin(angle)+side*breadth*cos(angle),
                      base[2]+height-abs(side)*.07*sin(pi*t)) for side in (-1,0,1)])
    faces=[(3*i+j,3*i+j+1,3*i+4+j,3*i+3+j) for i in range(18) for j in (0,1)]
    obj=mesh("Blade • upper surface and midrib",sum(rows,[]),faces,key)
    obj.data.materials[0].use_backface_culling=False
    for i in range(0,18,3):
        rod("Midrib",rows[i][1],rows[i+3][1],.008,"vein",.004)

def flower(center,r,n,key):
    for i in range(n):
        a=tau*i/n
        obj=ball("Tepal or petal",(center[0]+r*.52*cos(a),center[1]+r*.52*sin(a),center[2]),
                 (r*.58,r*.24,r*.095),key)
        obj.rotation_euler.z=a
    ball("Flower centre",center,(r*.19,r*.19,r*.14),"gold")

def bell(center,r,key,opening_down=True):
    profile=[(.08,.95),(.58,.8),(.88,.52),(1,.10),(.82,0)]
    rows=[]
    for radius,z in profile:
        rows.append([(center[0]+r*radius*cos(a),center[1]+r*radius*sin(a),
                      center[2]+r*(z*1.65 +(.11*cos(6*a) if z==0 else 0))) for a in [tau*i/30 for i in range(30)]])
    return surface("Corolla • open rim",rows,key)

def fungi(s):
    chan=s=="chanterelle"
    cap="gold" if chan else ("red" if s=="fly-agaric" else "olive")
    rod("Stipe",(0,0,.1),(0,0,1.08),.15 if chan else .13,cap if chan else "ivory",.24 if chan else .12)
    profile=([(0,.99),(.26,1.02),(.58,1.20),(.88,1.35),(.89,1.29),(.57,1.13),(.23,.94)]
             if chan else [(0,1.65),(.25,1.62),(.53,1.52),(.79,1.35),(.89,1.19),(.85,1.15),(.47,1.10),(.11,1.08)])
    def p(r,z,a):
        rr=r*(1+(.09 if chan else .019)*sin(5*a))
        return rr*cos(a),rr*sin(a),z+(.085 if chan else .014)*r*sin(7*a+.5)
    surface("Pileus • profile",[ [p(r,z,tau*j/72) for j in range(72)] for r,z in profile],cap)
    for i in range(32 if chan else 60):
        a=tau*i/(32 if chan else 60)
        if chan:
            mid=p(.52,1.075,a)
            rod("Blunt decurrent fold",p(.16,.68,a),mid,.028,"gold")
            for delta in (-.039,.039):
                rod("Fork of fold",mid,p(.84,1.27,a+delta),.024,"gold",.013)
        else:
            mesh("Gill blade",[p(.155,1.084,a),p(.85,1.15,a),p(.75,1.096,a+.009),p(.18,1.02,a+.009)],[(0,1,2,3)],"ivory")
    if not chan:
        surface("Skirt ring",[[p(r,z,tau*j/40) for j in range(40)] for r,z in [( .13,.89),(.21,.85),(.255,.78)]],"ivory")
        ball("Bulbous base",(0,0,.17),(.245,.24,.21),"ivory")
        for z,r in ([(.03,.14),(.11,.20),(.29,.24),(.37,.23)] if s=="deathcap" else [(.16,.23),(.25,.213),(.32,.18)]):
            surface("Volval sheath" if s=="deathcap" else "Basal veil remnants",
                    [[p(rr,zz,tau*j/40) for j in range(40)] for rr,zz in [(r*.83,z-.09),(r,z)]],"ivory")
    if s=="fly-agaric":
        for i in range(38):
            a=i*2.39996; r=.78*((i+.5)/38)**.5
            z=1.65-.48*(r/.89)**2
            ball("Veil patch",p(r,z+.012,a),(.039+i%3*.01,.033,.024),"white")

def plant(s):
    if s in ("chanterelle","fly-agaric","deathcap"):
        fungi(s); return
    if s=="autumn-crocus":
        for i in range(6):
            a=tau*i/6
            leaf((0,0,.85),a,.48,.12,.57,"lilac")
            rod("Stamen",(0,0,.8),(.15*cos(a),.15*sin(a),1.2),.016,"gold")
        rod("Perianth tube",(0,0,0),(0,0,.95),.06,"lilac",.12)
        return
    if s in ("lily-valley","wild-garlic"):
        for i,a in enumerate((.1,2.4)):
            base=(.10*cos(a),.10*sin(a),0)
            end=(.23*cos(a),.23*sin(a),.36 if s=="wild-garlic" else .13)
            rod("Leaf stalk",base,end,.03,"stem")
            leaf(end,a,.68,.22,.61)
        rod("Flower stalk",(0,0,0),(0,0,1.43 if s=="lily-valley" else 1.35),.026,"stem")
        for i in range(9 if s=="wild-garlic" else 7):
            a=i*2.399
            if s=="wild-garlic":
                tip=(.39*cos(a),.39*sin(a),1.41+.11*(i%3))
                rod("Umbel ray",(0,0,1.35),tip,.013,"stem");flower(tip,.13,6,"white")
            else:
                x=.12+i*.073; z=1.38-i*.063
                rod("Arching raceme",((0 if i==0 else x-.073),0,z+(.05 if i==0 else .063)),(x,0,z),.015,"stem")
                rod("Nodding pedicel",(x,0,z),(x,-.06,z-.10),.011,"stem")
                bell((x,-.06,z-.24),.081,"white")
        return
    rod("Main stem",(0,0,.02),(0,0,1.42),.041,"bark" if s in ("bramble","elder") else "stem",.017)
    for i in range(5):
        a=i*2.399; z=.18+i*.19
        if s=="st-johns-wort":
            for shift in (0,pi): leaf((0,0,z),a+shift,.32,.074,.08)
        elif s=="bramble":
            tip=(.24*cos(a),.24*sin(a),z+.12)
            rod("Petiole",(0,0,z),tip,.016,"stem")
            for offset in (-1.35,-.67,0,.67,1.35):
                leaf(tip,a+offset,.39-.09*abs(offset),.085,.11,teeth=True)
            rod("Recurved prickle",(0,0,z-.04),(.065*cos(a),.065*sin(a),z-.078),.019,"bark",.002)
        elif s=="elder":
            tip=(.48*cos(a),.48*sin(a),z+.14)
            rod("Compound leaf axis",(0,0,z),tip,.014,"stem")
            for j in (1,2):
                base=(tip[0]*j/3,tip[1]*j/3,z+.14*j/3)
                for side in (-1,1):
                    leaf(base,a+side*.86,.31,.085,.085,teeth=True)
            leaf(tip,a,.29,.094,.1,teeth=True)
        else:
            leaf((0,0,z),a,.48 if s!="bilberry" else .29,.15 if s!="bilberry" else .10,.08,teeth=s in ("bilberry","foxglove"))
    if s=="elder":
        for j in range(7):
            a=j*2.399; stem=(.32*cos(a),.32*sin(a),1.54)
            rod("Infructescence ray",(0,0,1.35),stem,.014,"red")
            for k in range(5):
                b=k*tau/5; tip=(stem[0]+.10*cos(b),stem[1]+.10*sin(b),1.48-.04*(k%2))
                rod("Pedicel",stem,tip,.008,"red");ball("Drupe",tip,(.055,)*3,"berry")
    elif s in ("nightshade","bilberry","bramble"):
        for j in range(3):
            a=2.399*j; z=.56+.30*j
            tip=(.34*cos(a),.34*sin(a),z)
            rod("Fruit stalk",(0,0,z+.16),tip,.012,"stem")
            if s=="bramble":
                for ring,count in enumerate((3,6,7,5)):
                    for k in range(count):
                        b=tau*(k+.3*(ring%2))/count
                        ball("Drupelet",(tip[0]+.07*cos(b),tip[1]+.07*sin(b),z-.045*ring),(.052,)*3,"berry")
            else:
                ball("Berry",tip,(.12,)*3,"blue" if s=="bilberry" else "berry")
                if s=="nightshade":
                    for k in range(5):leaf((tip[0],tip[1],z+.09),k*tau/5,.16,.037,-.026)
                else:
                    rod("Persistent calyx",(*tip[:2],z+.11),(*tip[:2],z+.12),.043,"ink")
    elif s=="foxglove":
        for i in range(9):
            x=.13*cos(i*1.1);y=-.15;z=.85+i*.10
            rod("Raceme",(0,0,z),(x,y,z+.04),.014,"stem")
            bell((x,y,z-.19),.115-i*.004,"lilac")
    else:
        for i in range(7):
            a=i*2.399;tip=(.31*cos(a),.31*sin(a),1.46+i%3*.04)
            rod("Flower branch",(0,0,1.24),tip,.012,"stem");flower(tip,.13,5,"gold")

def paper(x,y,z,lines=5):
    block("Paper card",(x,y,z),(1.05,.72,.035),"paper")
    for i in range(lines):
        block("Writing rule",(x-.04,y-.23+i*.11,z+.020),(.79-i%2*.18,.014,.006),"blue")

def bottle(x,y):
    rod("Water bottle",(x,y,.06),(x,y,.75),.18,"water")
    rod("Shoulder",(x,y,.74),(x,y,.87),.18,"water",.095)
    rod("Screw cap",(x,y,.87),(x,y,.99),.106,"blue")
    rod("Label",(x,y,.28),(x,y,.49),.182,"ivory")

def cloth(name,x,y,z,w,d,key):
    block(name,(x,y,z),(w,d,.075),key,.07)
    for i in range(7):
        block("Woven seam",(x-w*.44+i*w*.14,y-d*.39,z+.041),(w*.072,.012,.008),"ivory")

def lamp(x,y):
    rod("Torch barrel",(x,y,.02),(x,y,.53),.14,"fabric")
    rod("Reflector housing",(x,y,.5),(x,y,.67),.15,"ink",.22)
    rod("Lens",(x,y,.67),(x,y,.68),.195,"ivory")
    for z in (.12,.18,.24,.30):
        rod("Grip rib",(x,y,z),(x,y,z+.022),.148,"ink")

def practical(s):
    if s in ("choose-a-shelter-site","tent-and-tarp-practice"):
        for y in (-.77,.77):
            for x in (-.9,.9):rod("Frame pole",(x,y,0),(0,y,1.01),.035,"timber")
        for x in (-.95,.95):
            mesh("Fly panel",[(0,-.8,1.02),(x,-.8,.12),(x,.8,.12),(0,.8,1.02)],[(0,1,2,3)],"fabric")
            for y in (-.66,.66):rod("Guyline",(x,y,.15),(x*1.33,y*1.28,.01),.011,"gold")
        if s=="choose-a-shelter-site":
            for i in range(6):ball("Marked path",(1.52,-.89+i*.34,.02),(.17,.13,.04),"steel")
        return
    if s=="overhand-knot-practice":
        points=[Vector((.35*(sin(t)+2*sin(2*t)),.36*(cos(t)-2*cos(2*t)),.14*(-sin(3*t))+.22)) for t in [.37+i*5.48/110 for i in range(111)]]
        curve=bpy.data.curves.new("Open cord","CURVE");curve.dimensions="3D";curve.bevel_depth=.065;curve.bevel_resolution=3
        line=curve.splines.new("POLY");line.points.add(len(points)-1)
        for p,v in zip(line.points,points):p.co=(*v,1)
        ob=bpy.data.objects.new("Unloaded overhand cord",curve);bpy.context.collection.objects.link(ob)
        bpy.context.view_layer.objects.active=ob;ob.select_set(True);curve.materials.append(mat("gold"));bpy.ops.object.convert(target="MESH")
        return
    if s=="permitted-small-campfire":
        for i in range(12):
            a=tau*i/12;ball("Established fire ring",(.76*cos(a),.76*sin(a),.09),(.22,.16,.13),"steel")
        for i in range(4):rod("Unlit wood",(-.4,.15*i-.25,.12),(.39,.15*i-.25,.12),.072,"timber")
        bottle(1.14,.36);return
    if s in ("water-stock","inventory-and-rotation"):
        for x in (-.5,0,.5):bottle(x,.26)
        if s=="inventory-and-rotation":
            for x in (-.57,0,.57):
                rod("Tin",(x,-.3,0),(x,-.3,.33),.20,"steel")
                rod("Paper label",(x,-.3,.05),(x,-.3,.28),.202,"paper")
        else:paper(0,-.5,.04,3)
        return
    if s=="zipper-repair":
        for side in (-1,1):
            cloth("Zipper tape",0,.23*side,.06,1.9,.44,"fabric")
            for i in range(23):
                block("Interlocking tooth",(-.86+.078*i+.035*(side==1),.048*side,.13),(.041,.10,.045),"steel")
        block("Slider",(-.18,0,.17),(.27,.20,.095),"steel")
        rod("Cord pull",(-.18,0,.24),(-.49,-.16,.27),.026,"gold");return
    if s in ("fire-and-co-prevention","equipment-triage","household-outage-plan"):
        lamp(-.50,.22)
        if s=="fire-and-co-prevention":
            block("CO alarm",(.32,.24,.13),(.88,.50,.23),"ivory")
            for i in range(7):block("Vent",(.04+i*.088,.30,.25),(.035,.18,.012),"ink")
            ball("Test button",(.34,.10,.25),(.08,.052,.018),"red")
        elif s=="equipment-triage":
            for i in range(2):
                rod("Battery cell",(.12+i*.22,.15,0),(.12+i*.22,.15,.46),.08,"steel")
                rod("Positive terminal",(.12+i*.22,.15,.46),(.12+i*.22,.15,.483),.034,"gold")
        paper(.20,-.44,.029,4);return
    if s=="small-device-energy-budget":
        block("Power bank",(-.36,.1,.11),(.65,1.1,.20),"fabric")
        block("USB socket",(-.36,-.46,.11),(.20,.022,.066),"ink")
        block("Phone",(.45,.24,.08),(.54,.92,.11),"ink")
        block("Screen",(.45,.24,.14),(.48,.79,.011),"blue")
        paper(.52,-.67,.02,3);return
    paper(-.17,.08,.04);paper(.45,-.41,.10,3)
    if s=="route-card":
        rod("Compass",(-.72,.42,.02),(-.72,.42,.12),.28,"fabric")
        mesh("Compass needle",[(-.88,.42,.14),(-.73,.46,.14),(-.52,.42,.14),(-.73,.38,.14)],[(0,1,2,3)],"red")
    else:
        block("Telephone",(-.87,.47,.09),(.46,.79,.14),"ink")
        block("Screen",(-.87,.47,.165),(.38,.60,.016),"blue")

def limb():
    # Long axis from elbow to wrist, with a flatter wrist and relaxed fingers.
    rings=[(-.85,.19,.16),(-.63,.24,.21),(-.29,.21,.17),(.12,.15,.125),(.36,.135,.095),(.57,.177,.09),(.72,.15,.077)]
    surface("Forearm and palm", [[(x,w*cos(a),.22+h*sin(a)) for a in [tau*i/32 for i in range(32)]] for x,w,h in rings],"hide")
    for i,L in enumerate((.22,.28,.25,.19)):
        y=-.12+.077*i
        ball("Finger",(.71+L/2,y,.21),(L*.60,.036,.047),"hide")
    thumb=ball("Thumb",(.53,-.193,.219),(.135,.047,.061),"hide");thumb.rotation_euler.z=-.49

REFERENCE_PARTS = {
    "forearm-fracture": ["23464", "23467", "24435", "24437", "24439", "24441"],
    "ankle-sprain": ["24477", "24480", "24482", "24497"],
    "head-impact": ["52734", "52735", "52748", "52788", "52789", "52738", "52739", "52892", "52893", "53649", "53650"],
    "breathing-check": ["7394", "7333", "7383", "7337", "7370", "7371"],
}

def reference_anatomy(subject):
    import bmesh
    folder = ROOT / "artwork/anatomy"
    sources = json.loads((folder / "sources.json").read_bytes())
    names = {part["id"]: part["name"] for part in sources["parts"]}
    objects = []
    with zipfile.ZipFile(folder / "bodyparts3d-stl.zip") as archive:
        for i, number in enumerate(REFERENCE_PARTS[subject]):
            identity = "FMA" + number
            raw = archive.read(identity + ".stl")
            vertices, faces, indices = [], [], {}
            for values in struct.iter_unpack("<12fH", raw[84:]):
                face = []
                for off in (3, 6, 9):
                    key = values[off:off+3]
                    if key not in indices:
                        indices[key] = len(vertices)
                        vertices.append(key)
                    face.append(indices[key])
                if len(set(face)) == 3:
                    faces.append(face)
            colours = ([(.82,.74,.56),(.51,.68,.67),(.81,.57,.31),(.49,.61,.41)]
                       if subject != "breathing-check" else
                       [(.68,.56,.45),(.74,.37,.31),(.70,.47,.29),(.67,.31,.29),(.66,.38,.42),(.57,.30,.39)])
            PALETTE[identity] = colours[i % len(colours)]
            obj = mesh(names[identity], vertices, faces, identity)
            objects.append(obj)
    if subject == "ankle-sprain":
        # The scan uses cranial-positive Z. Crop both shafts at the same anatomical level.
        ankle_top = max(v.co.z for v in objects[2].data.vertices)
        cutoff = ankle_top + 85  # original BodyParts3D coordinates in mm
        for obj in objects[:2]:
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces],
                                   plane_co=(0,0,cutoff), plane_no=(0,0,1), clear_outer=True)
            bm.to_mesh(obj.data)
            bm.free()
    all_points = [v.co for obj in objects for v in obj.data.vertices]
    low = Vector(map(min, zip(*all_points)))
    high = Vector(map(max, zip(*all_points)))
    centre = (low + high) / 2
    centre.z = low.z
    scale = 2.4 / max(high - low)
    for obj in objects:
        for vertex in obj.data.vertices:
            vertex.co = (vertex.co - centre) * scale
        obj.data.update()

def clinical(s):
    if s in ("severe-bleeding","thermal-burn"):
        limb()
        if s=="severe-bleeding":
            for i in range(4):cloth("Dressing pad",-.35,0,.44+i*.017,.41,.37,"gauze")
        elif s=="thermal-burn":
            for i in range(4):
                rod("Flow of cooling water",(-.50+i*.085,.12,.86),(-.46+i*.085,0,.43),.014,"water")
        return
    # Training figure resting on a mat; this is equipment/orientation, not a positioning sequence.
    cloth("Ground insulation",0,0,.04,2.4,.90,"fabric")
    ball("Head",(.88,0,.23),(.20,.155,.17),"hide")
    ball("Nose",(.91,-.008,.38),(.045,.041,.045),"hide")
    ball("Torso",(.38,0,.22),(.40,.24,.16),"fabric")
    ball("Pelvis",(-.12,0,.21),(.25,.21,.15),"blue")
    for side in (-1,1):
        ball("Thigh",(-.47,.12*side,.20),(.27,.107,.116),"blue")
        ball("Calf",(-.85,.125*side,.17),(.22,.081,.090),"blue")
        ball("Upper arm",(.40,.281*side,.19),(.20,.078,.084),"fabric")
        ball("Forearm",(.08,.31*side,.16),(.18,.059,.074),"hide")
    if s=="cold-exposure":
        cloth("Dry cover",-.19,0,.41,1.50,.77,"gold")

def build(s):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if s in REFERENCE_PARTS:reference_anatomy(s)
    elif s in NATURE:plant(s)
    elif s in CLINICAL:clinical(s)
    else:practical(s)
    objects=list(bpy.context.scene.objects)
    bpy.context.view_layer.update()
    points=[o.matrix_world@Vector(v) for o in objects for v in o.bound_box]
    lo=Vector(map(min,zip(*points)));hi=Vector(map(max,zip(*points)))
    focus=(hi+lo)/2
    extent=max(hi-lo)
    scene=bpy.context.scene
    bpy.ops.object.camera_add()
    camera=bpy.context.object
    direction=Vector((2.3,-4.8,2.25 if s in NATURE else 3.65)).normalized()
    camera.location=focus+direction*extent*4
    camera.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
    camera.data.type='ORTHO'
    camera.data.ortho_scale=max(max(abs((camera.rotation_euler.to_matrix().inverted()@(p-focus)).x)*2,
                                  abs((camera.rotation_euler.to_matrix().inverted()@(p-focus)).y)*2*4/3) for p in points)*1.13
    scene.camera=camera
    if s in REFERENCE_PARTS:
        scene["license"]="BodyParts3D, (c) The Database Center for Life Science. CC BY-SA 2.1 Japan."
    scene.world=bpy.data.worlds.new("Studio")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.61,.68,.69,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=.65
    for off,power,size in [((-2,-3,4),330,3),((2,2,3),180,2)]:
        bpy.ops.object.light_add(type='AREA',location=focus+Vector(off)*extent*.64)
        light=bpy.context.object
        light.rotation_euler=(focus-light.location).to_track_quat('-Z','Y').to_euler()
        light.data.energy=power*extent**2;light.data.shape='DISK';light.data.size=size*extent
    bpy.ops.mesh.primitive_plane_add(size=extent*200, location=(focus.x,focus.y,lo.z-.014*extent))
    finish("Studio ground (render only)","paper")
    scene.render.engine='CYCLES';scene.cycles.samples=6;scene.cycles.use_denoising=True
    scene.render.resolution_x=1600;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='JPEG';scene.render.image_settings.quality=87
    scene.render.filepath="//../../src/offlinewerk/static/field/" + s + ".jpg"
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCES/(s+'.blend')),compress=True)
    bpy.ops.render.render(write_still=True)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    joined = bpy.context.view_layer.objects.active
    joined.data.calc_loop_triangles()
    triangles = len(joined.data.loop_triangles)
    if triangles > 27500:
        modifier = joined.modifiers.new("Interactive triangle budget", "DECIMATE")
        modifier.ratio = 26800 / triangles
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    joined.data.validate(clean_customdata=False)
    joined.data.update()
    bpy.ops.export_scene.gltf(filepath=str(OUT/(s+'.glb')),use_selection=True,export_format='GLB',export_texcoords=False,export_tangents=False,export_yup=True)

if __name__=="__main__":
    OUT.mkdir(exist_ok=True,parents=True);SOURCES.mkdir(exist_ok=True,parents=True)
    names=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else PRACTICE+CLINICAL+NATURE
    for name in names:
        if name not in PRACTICE+CLINICAL+NATURE:raise ValueError(name)
        build(name)
