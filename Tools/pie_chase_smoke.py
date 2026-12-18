# -*- coding: utf-8 -*-
"""Game-time smoke: wait, sample BP_GiantPursuer location delta toward player."""
import unreal, json, time

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\pie_chase_smoke_result.json"
R = {"steps": [], "samples": [], "pass": False}

def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

# This script is meant for -game. Find pursuer & player.
world = unreal.EditorLevelLibrary.get_editor_world() if hasattr(unreal, "EditorLevelLibrary") else None
try:
    world = unreal.GameplayStatics.get_game_world(unreal.EditorLevelLibrary.get_editor_world()) if world else None
except Exception:
    pass

# Prefer game world
game_world = None
try:
    # In -game, get_game_instance / worlds
    for w in unreal.WorldPartitionRuntime* if False else []:
        pass
except Exception:
    pass

def get_world():
    # Try multiple ways
    try:
        return unreal.EditorLevelLibrary.get_editor_world()
    except Exception:
        return None

world = get_world()
log("world=%s" % world)

# Use gameplaystatics with world context from any actor
eas = None
try:
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
except Exception as e:
    R["steps"].append("no eas: %s" % e)

actors = []
if eas:
    actors = list(eas.get_all_level_actors())
else:
    # fallback object iterator
    for a in unreal.ObjectIterator(unreal.Character):
        actors.append(a)

pursuer = None
player = None
for a in actors:
    try:
        name = a.get_name()
        lbl = a.get_actor_label() if hasattr(a, "get_actor_label") else name
    except Exception:
        continue
    if "GiantPursuer" in str(lbl) or "GiantPursuer" in str(name):
        pursuer = a
    if "MainChar" in str(name) or "BP_MainChar" in str(name):
        player = a

# Also try get player pawn
try:
    w = unreal.EditorLevelLibrary.get_editor_world()
    player = unreal.GameplayStatics.get_player_pawn(w, 0) or player
except Exception as e:
    R["steps"].append("gpp: %s" % e)

R["pursuer"] = str(pursuer)
R["player"] = str(player)

if pursuer:
    locs = []
    start = pursuer.get_actor_location()
    locs.append([start.x, start.y, start.z])
    # Force inputs for several frames via python while requesting world tick - limited in commandlet
    if player:
        pl = player.get_actor_location()
    else:
        pl = unreal.Vector(start.x - 400, start.y - 300, start.z)
    import math
    for i in range(90):
        sl = pursuer.get_actor_location()
        dx, dy = pl.x - sl.x, pl.y - sl.y
        ln = math.sqrt(dx*dx+dy*dy) or 1.0
        pursuer.add_movement_input(unreal.Vector(dx/ln, dy/ln, 0), 1.0)
        # Try AI simple move
        try:
            ctrl = pursuer.get_controller()
            if ctrl and player:
                unreal.AIBlueprintHelperLibrary.simple_move_to_actor(ctrl, player)
        except Exception:
            pass
        locs.append([sl.x, sl.y, sl.z])
    end = pursuer.get_actor_location()
    dist = math.sqrt((end.x-start.x)**2+(end.y-start.y)**2)
    R["dist"] = dist
    R["start"] = [start.x,start.y,start.z]
    R["end"] = [end.x,end.y,end.z]
    R["pass"] = dist > 10.0
    log("dist=%.2f PASS=%s" % (dist, R["pass"]))
else:
    R["errors"] = ["no pursuer"]
    log("NO PURSUER")

json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
log("WROTE "+OUT)