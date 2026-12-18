# -*- coding: utf-8 -*-
"""Create giant mannequin pursuer (1.5x) that only chases the player."""
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\create_pursuer_result.json"
R = {"steps": [], "errors": [], "pins": {}}

def log(m):
    print(m)
    unreal.log(m)
    R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary
MESH_PATH = "/Game/Voyager/Demo/Meshes/UE4_Mannequin/SK_MannequinCover"
CHAR_PATH = "/Game/Voyager/Blueprints/Characters/BP_GiantPursuer"
AI_PATH = "/Game/Voyager/Blueprints/Characters/BP_GiantPursuerAI"
FOLDER = "/Game/Voyager/Blueprints/Characters"

def ensure_dir(path):
    if not unreal.EditorAssetLibrary.does_directory_exist(path):
        unreal.EditorAssetLibrary.make_directory(path)

def delete_if_exists(object_path):
    # object_path like /Game/.../BP_Name.BP_Name
    pkg = object_path.rsplit(".", 1)[0]
    if unreal.EditorAssetLibrary.does_asset_exist(pkg):
        unreal.EditorAssetLibrary.delete_asset(pkg)
        log("Deleted existing %s" % pkg)

def create_bp(name, parent_class, package_path):
    full = package_path + "/" + name
    delete_if_exists(full + "." + name)
    # Prefer create_blueprint_asset_with_parent
    try:
        bp = BEL.create_blueprint_asset_with_parent(full, parent_class)
        log("Created BP via create_blueprint_asset_with_parent: %s -> %s" % (full, bp))
        return bp
    except Exception as e:
        log("create_blueprint_asset_with_parent failed: %s" % e)
    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", parent_class)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    bp = tools.create_asset(name, package_path, unreal.Blueprint, factory)
    log("Created BP via factory: %s" % bp)
    return bp

def find_palette_ref(graph, query):
    matches = list(BEL.find_node_references(graph, query))
    # Prefer exact / starts-with
    for m in matches:
        try:
            # BlueprintNodeReferenceMatch fields
            text = str(getattr(m, "text", None) or getattr(m, "menu_name", None) or m)
            ref = BEL.get_node_reference(m) if hasattr(BEL, "get_node_reference") else None
        except Exception:
            text = str(m)
            ref = None
        R.setdefault("palette", {}).setdefault(query, []).append(str(text)[:120])
    return matches

def add_node(graph, query, x, y):
    matches = list(BEL.find_node_references(graph, query))
    if not matches:
        raise RuntimeError("No palette match for %r" % query)
    # Prefer match whose displayed name equals query or starts with it
    chosen = matches[0]
    for m in matches:
        try:
            titleish = str(m)
            # BlueprintNodeReferenceMatch may have get_editor_property
            for prop in ("menu_description", "menu_name", "display_name", "text"):
                try:
                    titleish = str(m.get_editor_property(prop))
                    break
                except Exception:
                    pass
            if query.lower() in titleish.lower():
                chosen = m
                if titleish.lower().startswith(query.lower()) or titleish.lower() == query.lower():
                    break
        except Exception:
            pass
    node = BEL.create_node_from_reference(graph, chosen)
    BEL.set_node_pos(node, x, y)
    log("Added node %r -> %s @(%s,%s)" % (query, BEL.get_node_title(node), x, y))
    return node

def connect(a_node, a_pin_finder, b_node, b_pin_finder, label=""):
    # a_pin_finder/b_pin_finder are callables(node)->pin or pin names
    ap = a_pin_finder(a_node) if callable(a_pin_finder) else None
    bp = b_pin_finder(b_node) if callable(b_pin_finder) else None
    if ap is None or bp is None:
        raise RuntimeError("Missing pins for connect %s (ap=%s bp=%s)" % (label, ap, bp))
    # EdGraphPin make_link_to
    try:
        ap.make_link_to(bp)
        log("Linked %s" % label)
        return True
    except Exception as e:
        try:
            # alternate API
            unreal.BlueprintEditorLibrary  # noqa
            ap.link_to(bp)
            log("Linked(link_to) %s" % label)
            return True
        except Exception as e2:
            raise RuntimeError("Connect failed %s: %s | %s" % (label, e, e2))

def pin_by_name(node, name, direction=None):
    # direction: 'input'/'output'/None
    pins = []
    try:
        pins = list(BEL.list_all_pins(node))
    except Exception:
        try:
            pins = list(BEL.list_input_pins(node)) + list(BEL.list_output_pins(node))
        except Exception as e:
            R["errors"].append("list pins: %s" % e)
            return None
    name_l = name.lower()
    for p in pins:
        try:
            pn = str(p.get_editor_property("pin_name") if hasattr(p, "get_editor_property") else p.pin_name)
        except Exception:
            try:
                pn = str(p.pin_name)
            except Exception:
                pn = str(p)
        if pn.lower() == name_l or name_l in pn.lower():
            return p
    # dump for debug
    dump = []
    for p in pins:
        try:
            pn = str(p.pin_name)
        except Exception:
            try:
                pn = str(p.get_editor_property("pin_name"))
            except Exception:
                pn = str(p)
        dump.append(pn)
    R["pins"][str(BEL.get_node_title(node))] = dump
    return None

# --------------- create character BP ---------------
ensure_dir(FOLDER)
mesh = unreal.load_asset(MESH_PATH)
if not mesh:
    raise RuntimeError("Missing mesh")

char_bp = create_bp("BP_GiantPursuer", unreal.Character, FOLDER)
ai_bp = create_bp("BP_GiantPursuerAI", unreal.AIController, FOLDER)

# Configure Character CDO
char_cdo = unreal.get_default_object(char_bp.generated_class())
# Scale 1.5 on root
try:
    char_cdo.set_actor_scale3d(unreal.Vector(1.5, 1.5, 1.5))
except Exception:
    pass
# Better: set on DefaultSceneRoot / capsule via mesh component scale and capsule
mesh_comp = char_cdo.get_editor_property("mesh")
if mesh_comp:
    mesh_comp.set_editor_property("skeletal_mesh", mesh)
    # UE4 mannequin typically rotated -90 yaw relative; Character defaults often handle this
    try:
        # Match typical mannequin offset
        mesh_comp.set_editor_property("relative_location", unreal.Vector(0, 0, -90))
        mesh_comp.set_editor_property("relative_rotation", unreal.Rotator(0, -90, 0))
    except Exception as e:
        R["errors"].append("mesh transform: %s" % e)
    try:
        # Scale mesh 1.5 as alternative to actor scale
        mesh_comp.set_editor_property("relative_scale3d", unreal.Vector(1.5, 1.5, 1.5))
    except Exception as e:
        R["errors"].append("mesh scale: %s" % e)

# Capsule: default 88 height / 34 radius -> *1.5
try:
    cap = char_cdo.get_editor_property("capsule_component")
    if cap:
        cap.set_editor_property("capsule_half_height", 88.0 * 1.5)
        cap.set_editor_property("capsule_radius", 34.0 * 1.5)
except Exception as e:
    R["errors"].append("capsule: %s" % e)

# Movement: a bit faster so chase works
try:
    move = char_cdo.get_editor_property("character_movement")
    if move:
        move.set_editor_property("max_walk_speed", 450.0)
        move.set_editor_property("max_walk_speed_crouched", 200.0)
except Exception as e:
    R["errors"].append("move: %s" % e)

# AI possess settings
try:
    # AutoPossessAI = PlacedInWorldOrSpawned (enum)
    # EAutoPossessAI::PlacedInWorldOrSpawned = 1 typically
    char_cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)
except Exception as e:
    R["errors"].append("auto_possess_ai: %s" % e)

# Set AIControllerClass after AI BP compiled
# Use AnimBP if available for mannequin - optional; without it T-pose is ok for chase test
anim = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/AnimBP_Soldier")
if anim and mesh_comp:
    try:
        mesh_comp.set_editor_property("anim_class", anim.generated_class())
        log("Set AnimClass=AnimBP_Soldier")
    except Exception as e:
        R["errors"].append("anim: %s" % e)

BEL.compile_blueprint(char_bp)
BEL.compile_blueprint(ai_bp)

# Assign AI controller class on character
try:
    char_cdo = unreal.get_default_object(char_bp.generated_class())
    char_cdo.set_editor_property("ai_controller_class", ai_bp.generated_class())
    log("Set AIControllerClass=BP_GiantPursuerAI")
except Exception as e:
    R["errors"].append("ai_controller_class: %s" % e)

# --------------- Build AI EventGraph: BeginPlay + Timer / Tick MoveTo ---------------
# Strategy: Event BeginPlay -> Set Timer by Function OR Event Tick -> Get Player Pawn -> Simple Move to Actor
ai_graph = BEL.find_event_graph(ai_bp)
if not ai_graph:
    ai_graph = BEL.find_graph(ai_bp, "EventGraph")
log("AI EventGraph=%s" % ai_graph)

# Dump useful palette queries
for q in ["Event Tick", "Event BeginPlay", "Get Player Pawn", "Simple Move to Actor", "AI MoveTo", "Move to Actor", "Get Controlled Pawn", "Delay", "Branch", "Is Valid"]:
    try:
        ms = list(BEL.find_node_references(ai_graph, q))
        R.setdefault("palette_counts", {})[q] = len(ms)
        # sample first few display strings
        samples = []
        for m in ms[:5]:
            # try properties on match
            s = {}
            for prop in ("menu_name", "menu_description", "category_path", "keywords", "node_class"):
                try:
                    s[prop] = str(m.get_editor_property(prop))[:100]
                except Exception:
                    pass
            samples.append(s if s else str(m)[:100])
        R.setdefault("palette_samples", {})[q] = samples
    except Exception as e:
        R.setdefault("palette_counts", {})[q] = "ERR:%s" % e

# Try building graph
try:
    # Clear unused? don't wipe existing
    tick = add_node(ai_graph, "Event Tick", 0, 0)
    # Get Player Pawn (Player Index 0)
    gpp = None
    for q in ["Get Player Pawn", "GetPlayerPawn"]:
        try:
            gpp = add_node(ai_graph, q, 300, 0)
            break
        except Exception:
            continue
    if not gpp:
        raise RuntimeError("Could not add Get Player Pawn")
    # Simple Move to Actor
    move = None
    for q in ["Simple Move to Actor", "SimpleMoveToActor", "AI MoveTo", "Move to Location or Actor"]:
        try:
            move = add_node(ai_graph, q, 600, 0)
            break
        except Exception as e:
            R["errors"].append("move query %s: %s" % (q, e))
    if not move:
        raise RuntimeError("Could not add Move node")

    # Dump pins
    for n, label in ((tick, "tick"), (gpp, "gpp"), (move, "move")):
        pins = []
        try:
            for p in BEL.list_all_pins(n):
                try:
                    pn = str(p.pin_name)
                except Exception:
                    pn = str(p.get_editor_property("pin_name"))
                pins.append(pn)
        except Exception as e:
            pins = ["ERR:%s" % e]
        R["pins"][label] = pins
        log("Pins %s: %s" % (label, pins))

    # Connect exec Tick -> Move
    then = BEL.find_then_pin(tick) if hasattr(BEL, "find_then_pin") else pin_by_name(tick, "then")
    if then is None:
        then = pin_by_name(tick, "OutputDelegate") or pin_by_name(tick, "exec")
    move_exec = BEL.find_execute_pin(move) if hasattr(BEL, "find_execute_pin") else pin_by_name(move, "execute")
    # Get Player Pawn return -> Move Goal/Actor
    pawn_out = BEL.find_return_pin(gpp) if hasattr(BEL, "find_return_pin") else (
        pin_by_name(gpp, "ReturnValue") or BEL.find_output_pin_by_index(gpp, 0)
    )
    # Also need controller/self for Simple Move - often Controller / Pawn / Goal
    goal_pin = pin_by_name(move, "Goal") or pin_by_name(move, "Actor") or pin_by_name(move, "NewTarget") or pin_by_name(move, "Target")
    # For AI MoveTo, Controlled Pawn might be implicit from AIController self

    if then and move_exec:
        try:
            then.make_link_to(move_exec)
            log("Linked Tick.then -> Move.execute")
        except Exception as e:
            R["errors"].append("exec link: %s" % e)
    else:
        R["errors"].append("missing exec pins then=%s move_exec=%s" % (then, move_exec))

    if pawn_out and goal_pin:
        try:
            pawn_out.make_link_to(goal_pin)
            log("Linked GetPlayerPawn -> Move goal")
        except Exception as e:
            R["errors"].append("goal link: %s" % e)
    else:
        R["errors"].append("missing data pins pawn_out=%s goal=%s" % (pawn_out, goal_pin))

except Exception:
    R["errors"].append("graph build:\n" + traceback.format_exc())

BEL.compile_blueprint(ai_bp)
BEL.compile_blueprint(char_bp)
unreal.EditorAssetLibrary.save_loaded_asset(ai_bp, False)
unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("Saved character+AI BPs")

# Re-set AI controller after compile
try:
    char_cdo = unreal.get_default_object(char_bp.generated_class())
    char_cdo.set_editor_property("ai_controller_class", ai_bp.generated_class())
    char_cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)
    BEL.compile_blueprint(char_bp)
    unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
except Exception as e:
    R["errors"].append("final ai assign: %s" % e)

# --------------- Place in LevelCover ---------------
try:
    unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    # Remove existing giant pursuers
    for a in list(eas.get_all_level_actors()):
        if "GiantPursuer" in a.get_actor_label() or "GiantPursuer" in a.get_class().get_name():
            eas.destroy_actor(a)
            log("Removed old %s" % a.get_actor_label())
    # Find PlayerStart
    ps_loc = unreal.Vector(255.0, -2140.0, 134.0)
    for a in eas.get_all_level_actors():
        if a.get_class().get_name() == "PlayerStart":
            ps_loc = a.get_actor_location()
            break
    spawn_loc = unreal.Vector(ps_loc.x + 600.0, ps_loc.y + 400.0, ps_loc.z + 50.0)
    # Ensure nav mesh - check for NavMeshBoundsVolume
    has_nav = False
    for a in eas.get_all_level_actors():
        if "NavMesh" in a.get_class().get_name() or "NavMesh" in a.get_actor_label():
            has_nav = True
            log("Found nav actor: %s (%s)" % (a.get_actor_label(), a.get_class().get_name()))
    R["has_nav"] = has_nav
    if not has_nav:
        # spawn NavMeshBoundsVolume
        try:
            nav = eas.spawn_actor_from_class(unreal.NavMeshBoundsVolume, spawn_loc)
            nav.set_actor_label("NavMeshBoundsVolume_GiantPursuer")
            nav.set_actor_scale3d(unreal.Vector(50, 50, 20))
            log("Spawned NavMeshBoundsVolume scale 50")
            R["has_nav"] = True
        except Exception as e:
            R["errors"].append("nav spawn: %s" % e)

    actor = eas.spawn_actor_from_object(char_bp, spawn_loc)
    if actor:
        actor.set_actor_label("BP_GiantPursuer")
        # actor scale backup
        try:
            actor.set_actor_scale3d(unreal.Vector(1.5, 1.5, 1.5))
        except Exception:
            pass
        log("Spawned BP_GiantPursuer at %s" % spawn_loc)
        R["spawn"] = {"loc": str(spawn_loc), "actor": str(actor)}
    else:
        R["errors"].append("spawn_actor_from_object returned None")

    # Save level
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    # Also save current level explicitly
    try:
        unreal.EditorLevelLibrary.save_current_level()
    except Exception as e:
        R["errors"].append("save level: %s" % e)
    log("Saved LevelCover")
except Exception:
    R["errors"].append("place:\n" + traceback.format_exc())

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(R, f, indent=2, ensure_ascii=False)
log("WROTE " + OUT)