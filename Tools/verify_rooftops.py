# -*- coding: utf-8 -*-
"""Reload LevelCover and verify rooftops, bridge, spawns, collision traces."""
import unreal, json

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\verify_rooftops.json"
R = {"actors": [], "traces": [], "errors": []}

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.EditorLevelLibrary.get_editor_world()

labels = {}
for a in eas.get_all_level_actors():
    lbl = a.get_actor_label()
    loc = a.get_actor_location()
    labels[lbl] = [loc.x, loc.y, loc.z]
    if lbl.startswith(("Bldg", "Roof", "Bridge")) or a.get_class().get_name() in ("PlayerStart", "BP_GiantPursuer_C", "NavMeshBoundsVolume", "RecastNavMesh"):
        R["actors"].append({"label": lbl, "class": a.get_class().get_name(), "loc": [round(loc.x,1), round(loc.y,1), round(loc.z,1)]})

need = ["BldgA_Body","BldgB_Body","RoofA_Deck","RoofB_Deck","Bridge_Deck","Bridge_RailN","Bridge_RailS"]
R["missing"] = [n for n in need if n not in labels]
R["player"] = labels.get("PlayerStart")
R["enemy"] = labels.get("BP_GiantPursuer")

def trace_down(name, x, y, z=2000.0):
    start = unreal.Vector(x, y, z)
    end = unreal.Vector(x, y, z - 4000.0)
    hit = unreal.SystemLibrary.line_trace_single(
        world, start, end,
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True, [], unreal.DrawDebugTrace.NONE, True)
    info = {"name": name, "xy": [x, y]}
    try:
        info["time"] = hit.get_editor_property("time")
    except Exception:
        info["time"] = getattr(hit, "time", None)
    for attr in ("impact_point", "location"):
        try:
            v = hit.get_editor_property(attr)
            info[attr] = [v.x, v.y, v.z]
            break
        except Exception:
            pass
    try:
        actor = hit.get_editor_property("hit_actor")
        info["actor"] = actor.get_actor_label() if actor else None
    except Exception as e:
        # try component owner
        try:
            comp = hit.get_editor_property("component")
            owner = comp.get_owner() if comp else None
            info["actor"] = owner.get_actor_label() if owner else None
        except Exception as e2:
            info["hit_err"] = str(e) + " | " + str(e2)
    R["traces"].append(info)

trace_down("roofA", 0.0, -2200.0)
trace_down("bridge", 1400.0, -2200.0)
trace_down("roofB", 2800.0, -2200.0)
trace_down("gap_off_bridge", 1400.0, -1800.0)  # beside bridge, should miss roof or hit nothing high

# leftover old floor?
old = [a.get_actor_label() for a in eas.get_all_level_actors() if a.get_actor_label() in ("Floor2", "Cube18")]
R["old_left"] = old

json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
print("WROTE", OUT)