# -*- coding: utf-8 -*-
"""Reload saved assets and verify feet, cover collision, rails, invisible walls."""
import unreal, json

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\verify_cover_edges.json"
R = {"errors": [], "checks": {}, "actors": [], "traces": []}

def smc_of(actor):
    try:
        smc = actor.static_mesh_component
    except Exception:
        smc = None
    if smc is None:
        smc = actor.get_component_by_class(unreal.StaticMeshComponent)
    return smc

# CDO feet offset
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
hero_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M")
cdo = unreal.get_default_object(char_bp.generated_class())
hero = unreal.get_default_object(hero_bp.generated_class())
mc = cdo.get_editor_property("mesh")
hm = hero.get_editor_property("mesh")
cap = cdo.get_editor_property("capsule_component")
R["checks"]["cdo_mesh_z"] = float(mc.get_editor_property("relative_location").z)
R["checks"]["hero_mesh_z"] = float(hm.get_editor_property("relative_location").z)
R["checks"]["cdo_mesh_scale"] = float(mc.get_editor_property("relative_scale3d").z)
R["checks"]["cdo_cap_hh"] = float(cap.get_editor_property("capsule_half_height"))

mat = unreal.load_asset("/Game/Voyager/Materials/M_CoverOrange")
R["checks"]["orange_mat"] = mat.get_path_name() if mat else None

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

labels = {}
for a in eas.get_all_level_actors():
    lbl = a.get_actor_label()
    labels[lbl] = a
    cn = a.get_class().get_name()
    if not (lbl.startswith(("Bldg","Roof","Bridge","Cover","Invis")) or cn in ("PlayerStart","BP_GiantPursuer_C")):
        continue
    loc = a.get_actor_location()
    entry = {"label": lbl, "class": cn, "loc": [round(loc.x,2), round(loc.y,2), round(loc.z,2)]}
    smc = smc_of(a) if cn == "StaticMeshActor" else None
    if smc:
        entry["profile"] = str(smc.get_collision_profile_name())
        entry["obj"] = str(smc.get_collision_object_type())
        try:
            entry["visible"] = bool(smc.is_visible())
        except Exception:
            entry["visible"] = None
        try:
            entry["hidden_in_game"] = bool(smc.get_editor_property("hidden_in_game"))
        except Exception:
            entry["hidden_in_game"] = None
        m = smc.get_material(0)
        entry["mat"] = m.get_path_name() if m else None
    if "GiantPursuer" in cn:
        mesh = a.get_editor_property("mesh")
        entry["mesh_z"] = float(mesh.get_editor_property("relative_location").z)
        entry["mesh_scale"] = float(mesh.get_editor_property("relative_scale3d").z)
        bones = {}
        for bn in ("root", "ball_l", "ball_r", "foot_l", "pelvis"):
            v = mesh.get_socket_location(bn)
            bones[bn] = [round(v.x,2), round(v.y,2), round(v.z,2)]
        entry["bones"] = bones
        try:
            origin, extent = a.get_actor_bounds(False)
            entry["bounds_min_z"] = round(origin.z - extent.z, 2)
        except Exception as e:
            entry["bounds_err"] = str(e)
    R["actors"].append(entry)

R["checks"]["has_rails"] = ("Bridge_RailN" in labels) or ("Bridge_RailS" in labels)
R["checks"]["has_invis"] = ("Invis_BridgeN" in labels) and ("Invis_BridgeS" in labels)
R["checks"]["cover_count"] = sum(1 for k in labels if k.startswith("Cover"))

def trace_objects(name, start, end, queries):
    hit = unreal.SystemLibrary.line_trace_single_for_objects(
        world, start, end, queries, True, [], unreal.DrawDebugTrace.NONE, True)
    info = {"name": name, "hit": None, "actor": None}
    try:
        # HitResult tuple/struct
        blocking = None
        actor = None
        impact = None
        if isinstance(hit, tuple):
            # (bool, HitResult) sometimes
            info["tuple"] = str(hit)[:300]
        else:
            try:
                blocking = bool(hit.get_editor_property("blocking_hit"))
            except Exception:
                blocking = getattr(hit, "blocking_hit", None)
            try:
                actor = hit.get_editor_property("hit_actor")
            except Exception:
                try:
                    actor = hit.get_actor()
                except Exception:
                    actor = None
            try:
                ip = hit.get_editor_property("impact_point")
                impact = [ip.x, ip.y, ip.z]
            except Exception:
                pass
        info["blocking"] = blocking
        info["actor"] = actor.get_actor_label() if actor else None
        info["impact"] = impact
        info["raw"] = str(hit)[:240]
    except Exception as e:
        info["err"] = str(e)
        info["raw"] = str(hit)[:240]
    R["traces"].append(info)
    return info

OT_STATIC = unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1
OT_DYN = unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY2

# Cover trace at chest height toward CoverA_1
trace_objects("static_to_coverA1",
              unreal.Vector(-380.0, -1600.0, 890.0),
              unreal.Vector(-380.0, -1900.0, 890.0),
              [OT_STATIC])
trace_objects("static_to_roofA_wallN",
              unreal.Vector(0.0, -1800.0, 890.0),
              unreal.Vector(0.0, -1400.0, 890.0),
              [OT_STATIC])
trace_objects("dyn_to_roofA_wallN",
              unreal.Vector(0.0, -1800.0, 890.0),
              unreal.Vector(0.0, -1400.0, 890.0),
              [OT_DYN])
trace_objects("static_to_invis_bridgeN",
              unreal.Vector(1400.0, -2200.0, 890.0),
              unreal.Vector(1400.0, -1900.0, 890.0),
              [OT_STATIC])
trace_objects("dyn_to_invis_bridgeN",
              unreal.Vector(1400.0, -2200.0, 890.0),
              unreal.Vector(1400.0, -1900.0, 890.0),
              [OT_DYN])
trace_objects("static_down_roofB",
              unreal.Vector(2800.0, -2200.0, 1200.0),
              unreal.Vector(2800.0, -2200.0, 600.0),
              [OT_STATIC])
trace_objects("dyn_down_roofB",
              unreal.Vector(2800.0, -2200.0, 1200.0),
              unreal.Vector(2800.0, -2200.0, 600.0),
              [OT_DYN])

# Pass criteria
pursuer = None
for e in R["actors"]:
    if e["label"] == "BP_GiantPursuer":
        pursuer = e
feet_ok = False
if pursuer:
    root_z = pursuer.get("bones", {}).get("root", [0,0,0])[2]
    ball_z = min(pursuer.get("bones", {}).get("ball_l", [0,0,0])[2],
                 pursuer.get("bones", {}).get("ball_r", [0,0,999])[2])
    # roof top 800; feet/root should sit on or just above roof, not ~40 below
    feet_ok = (abs(pursuer.get("mesh_z", 0) - R["checks"]["hero_mesh_z"]) < 0.5
               and root_z >= 798.0
               and ball_z >= 798.0)
    R["checks"]["root_z"] = root_z
    R["checks"]["ball_min_z"] = ball_z
R["checks"]["feet_ok"] = feet_ok
R["checks"]["mesh_z_ok"] = abs(R["checks"]["cdo_mesh_z"] - R["checks"]["hero_mesh_z"]) < 0.5

cover_ok = True
noncover_ok = True
invis_ok = True
for e in R["actors"]:
    lbl = e["label"]
    if lbl.startswith("Cover"):
        if "WORLD_STATIC" not in str(e.get("obj")):
            cover_ok = False
            R["errors"].append("cover not static: " + lbl)
        if not e.get("mat") or "M_CoverOrange" not in e.get("mat"):
            cover_ok = False
            R["errors"].append("cover not orange: %s mat=%s" % (lbl, e.get("mat")))
    if lbl.startswith(("Bldg", "Roof", "Bridge")):
        if "WORLD_DYNAMIC" not in str(e.get("obj")):
            noncover_ok = False
            R["errors"].append("noncover still static: " + lbl)
    if lbl.startswith("Invis_"):
        if "WORLD_DYNAMIC" not in str(e.get("obj")):
            invis_ok = False
            R["errors"].append("invis not dynamic: " + lbl)
        if e.get("hidden_in_game") is False and e.get("visible") is True:
            invis_ok = False
            R["errors"].append("invis visible: " + lbl)

R["checks"]["cover_ok"] = cover_ok
R["checks"]["noncover_ok"] = noncover_ok
R["checks"]["invis_ok"] = invis_ok
R["pass"] = (
    R["checks"]["mesh_z_ok"] and feet_ok and (not R["checks"]["has_rails"])
    and R["checks"]["has_invis"] and R["checks"]["cover_count"] >= 6
    and cover_ok and noncover_ok and invis_ok
)
json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
print("PASS", R["pass"], "feet", feet_ok, "root", R["checks"].get("root_z"))