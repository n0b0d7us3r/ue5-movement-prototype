# -*- coding: utf-8 -*-
import unreal, json
OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\probe_cover_sound_chase.json"
R = {"steps": [], "errors": [], "sound_nodes": [], "pursuer": {}, "assets": []}
def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary

def title_of(node):
    try: return str(BEL.get_node_title(node))
    except Exception: return node.get_class().get_name()

def scan_bp(path):
    bp = unreal.load_asset(path)
    if not bp:
        return {"path": path, "missing": True}
    info = {"path": path, "nodes": [], "vars": []}
    try:
        info["vars"] = [str(v) for v in BEL.list_member_variable_names(bp)][:80]
    except Exception as e:
        info["vars_err"] = str(e)
    # All graphs
    try:
        names = [str(n) for n in BEL.list_graph_names(bp)]
    except Exception:
        names = ["EventGraph"]
    info["graphs"] = names
    for node in unreal.ObjectIterator(unreal.EdGraphNode):
        p = node.get_path_name()
        # match asset name in path
        short = path.split(".")[-1] if "." in path else path.split("/")[-1]
        if short not in p and path.split("/")[-1] not in p:
            continue
        t = title_of(node)
        low = t.lower()
        entry = {"title": t, "class": node.get_class().get_name(), "path": p}
        if any(k in low for k in ("sound", "audio", "play sound", "spawn sound", "ak", "cue", "sfx", "noise")):
            entry["soundish"] = True
            R["sound_nodes"].append({"bp": path, **entry})
        if any(k in low for k in ("cover", "play")):
            info["nodes"].append(entry)
    # Also search object iterator for SoundBase refs on CDO
    try:
        cdo = unreal.get_default_object(bp.generated_class())
        for prop in dir(cdo):
            if any(k in prop.lower() for k in ("sound", "audio", "sfx", "cue")):
                try:
                    val = cdo.get_editor_property(prop) if False else getattr(cdo, prop, None)
                except Exception:
                    val = None
                try:
                    val = cdo.get_editor_property(prop)
                except Exception:
                    continue
                info.setdefault("cdo_audio", {})[prop] = str(val)[:200]
    except Exception as e:
        info["cdo_err"] = str(e)
    return info

bps = [
    "/Game/Voyager/Blueprints/Actions/ChildClasses/BP_ActionCover",
    "/Game/Voyager/Blueprints/Components/CoverSystemPcComp",
    "/Game/Voyager/Blueprints/Characters/BP_MainCharCoverParent",
    "/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M",
    "/Game/Voyager/Blueprints/BP_CoverSystem",
    "/Game/Voyager/Blueprints/PlayerControllers/BP_MyPlayerControllerCover",
]
for p in bps:
    R["assets"].append(scan_bp(p))
    log("scanned "+p)

# List sound assets with Cover in name
for a in unreal.EditorAssetLibrary.list_assets("/Game/Voyager", True, False):
    if any(k in a for k in ("Cover", "cover")) and any(k in a for k in ("Sound", "Audio", "Cue", "SFX", "Wave")):
        R.setdefault("cover_sounds", []).append(a)
    if "Sound" in a and "Cover" in a:
        R.setdefault("cover_sounds", []).append(a)

# Broader: any sound under Demo/Audio
try:
    for a in unreal.EditorAssetLibrary.list_assets("/Game/Voyager/Demo/Audio", True, False):
        if any(k in a.lower() for k in ("cover", "whoosh", "swipe", "enter", "exit", "take")):
            R.setdefault("audio_hits", []).append(a)
except Exception as e:
    R["errors"].append(str(e))

# Pursuer current state
pbp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
cdo = unreal.get_default_object(pbp.generated_class())
mc = cdo.get_editor_property("mesh")
mv = cdo.get_editor_property("character_movement")
data = mc.get_editor_property("animation_data")
R["pursuer"] = {
    "speed": mv.get_editor_property("max_walk_speed"),
    "mode": str(mc.get_editor_property("animation_mode")),
    "anim": data.get_editor_property("anim_to_play").get_path_name() if data.get_editor_property("anim_to_play") else None,
    "rate": data.get_editor_property("saved_play_rate"),
    "ai": str(cdo.get_editor_property("ai_controller_class")),
    "auto_possess": str(cdo.get_editor_property("auto_possess_ai")),
    "orient": mv.get_editor_property("orient_rotation_to_movement"),
    "ctrl_yaw": cdo.get_editor_property("use_controller_rotation_yaw"),
}

json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
log("WROTE "+OUT+" sounds="+str(len(R.get("sound_nodes",[]))))