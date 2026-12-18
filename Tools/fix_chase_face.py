# -*- coding: utf-8 -*-
"""Face pursuer toward player each tick so walk anim faces movement."""
import unreal, json
OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_chase_face_result.json"
R = {"steps": [], "errors": [], "verify": {}}
def log(m):
    print(m); unreal.log(m); R["steps"].append(m)
BEL = unreal.BlueprintEditorLibrary

def title_of(n):
    try: return str(BEL.get_node_title(n))
    except Exception: return n.get_class().get_name()
def pname(p):
    try: return str(p.get_pin_name())
    except Exception: return "?"
def connect(a,b,label):
    if not a or not b: R["errors"].append(label); return False
    ok=a.try_create_connection(b); log("connect %s -> %s"%(label,ok)); return ok
def find_in(node,*names):
    if not node: return None
    for n in names:
        p=BEL.find_input_pin(node,n)
        if p: return p
    for p in BEL.list_input_pins(node):
        pn=pname(p).lower()
        for n in names:
            if n.lower()==pn or n.lower() in pn: return p
    return None

char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
graph = BEL.find_event_graph(char_bp)

# Find existing AddActorWorldOffset and its then -> insert SetActorRotation before SimpleMove
add_off=None; move=None; norm=None
for node in unreal.ObjectIterator(unreal.EdGraphNode):
    if "BP_GiantPursuer" not in node.get_path_name() or "EventGraph" not in node.get_path_name():
        continue
    t=title_of(node)
    if "World Offset" in t or "AddActorWorldOffset" in t.replace(" ",""):
        add_off=node
    if "SimpleMove" in t.replace(" ","") or "Simple Move" in t:
        move=node
    if t in ("Normalize","Normal") or "Normal"==t:
        norm=node

log("add_off=%s move=%s norm=%s"%(add_off,move,norm))

# MakeRotFromX(dir) -> SetActorRotation
make_rot = BEL.create_node_from_reference(graph, "KismetMathLibrary.MakeRotFromX", unreal.Vector2D(920, 320))
set_rot = BEL.create_node_from_reference(graph, "self.K2_SetActorRotation", unreal.Vector2D(1100, 300))
if not set_rot:
    set_rot = BEL.create_node_from_reference(graph, "SetActorRotation", unreal.Vector2D(1100, 300))
log("make_rot=%s set_rot=%s"%(make_rot,set_rot))

if add_off and set_rot and move and norm and make_rot:
    # Break add_off.then -> move
    then_off = BEL.find_then_pin(add_off)
    if then_off:
        try: then_off.break_pin_links()
        except Exception: pass
    connect(then_off, BEL.find_execute_pin(set_rot), "off->setrot")
    connect(BEL.find_then_pin(set_rot), BEL.find_execute_pin(move), "setrot->move")
    connect(BEL.find_result_pin(norm), find_in(make_rot, "X", "Forward"), "norm->MakeRot.X")
    connect(BEL.find_result_pin(make_rot), find_in(set_rot, "NewRotation", "Rotation"), "rot->set")
    try:
        find_in(set_rot, "bTeleportPhysics", "Teleport").set_pin_value("false")
    except Exception:
        pass

ok=BEL.compile_blueprint(char_bp)
saved=unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
# chain
chain=[]
for node in unreal.ObjectIterator(unreal.K2Node_Event):
    if "BP_GiantPursuer" not in node.get_path_name(): continue
    if "Tick" not in title_of(node): continue
    then=BEL.find_then_pin(node)
    if not then: continue
    # walk then chain
    frontier=[cp.get_owning_node() for cp in then.list_connected_pins()]
    seen=set()
    while frontier:
        n=frontier.pop(0)
        if id(n) in seen: continue
        seen.add(id(n))
        chain.append(title_of(n))
        t2=BEL.find_then_pin(n)
        if t2:
            for cp in t2.list_connected_pins():
                frontier.append(cp.get_owning_node())
R["verify"]["chain"]=chain
R["pass"]=saved and any("Offset" in x for x in chain) and any("Rotation" in x or "Rot" in x for x in chain)
log("PASS=%s chain=%s"%(R["pass"], chain))
json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)