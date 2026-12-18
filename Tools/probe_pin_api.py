# -*- coding: utf-8 -*-
import unreal, json, traceback
OUT=r"D:\PROJECT\VoyagerCoverWork\Tools\pin_api.json"
R={}
BEL=unreal.BlueprintEditorLibrary
R["bel_pin"]=[x for x in dir(BEL) if "pin" in x.lower() or "link" in x.lower() or "connect" in x.lower()]
# Inspect BlueprintGraphPin
ai=unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuerAI")
g=BEL.find_event_graph(ai)
# find tick event node somehow
# create_entry_point returns existing
tick=BEL.add_event_override(ai, "ReceiveTick", unreal.IntPoint(0,0))
then=BEL.find_then_pin(tick)
R["then_type"]=type(then).__name__
R["then_dir"]=[x for x in dir(then) if not x.startswith("_")]
# try properties via get_editor_property common names
for n in ["name","Name","pin_name","PinName","direction","Direction","pin_type","PinType","default_value"]:
    try:
        R["then_"+n]=str(then.get_editor_property(n))[:100]
    except Exception as e:
        R["then_"+n]="ERR:"+str(e)[:80]
# list_all_pins returns BlueprintGraphPin - check get_name
pins=list(BEL.list_all_pins(tick))
R["tick_pin_count"]=len(pins)
infos=[]
for p in pins:
    info={"type":type(p).__name__}
    for n in ["name","Name","pin_id","PinId"]:
        try: info[n]=str(p.get_editor_property(n))
        except Exception: pass
    try: info["str"]=str(p)[:150]
    except Exception: pass
    try: info["get_name"]=p.get_name()
    except Exception as e: info["get_name_err"]=str(e)[:80]
    infos.append(info)
R["tick_pins"]=infos
# Connection API on BEL
for fn in R["bel_pin"]:
    R["doc_"+fn]=getattr(getattr(BEL,fn),"__doc__", "")[:300]
json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
unreal.log("WROTE "+OUT)