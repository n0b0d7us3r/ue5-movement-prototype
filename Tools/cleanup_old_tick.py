# -*- coding: utf-8 -*-
"""Disconnect old SimpleMoveToActor tick chain; keep circle-walk tick."""
import unreal, json

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\cleanup_old_tick_result.json"
R = {"steps": [], "errors": [], "ticks": [], "disconnected": []}
def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")

def pname(p):
    try:
        return str(p.get_pin_name())
    except Exception:
        return "?"

def break_pins(node, label):
    n = 0
    for p in BEL.list_all_pins(node):
        try:
            connected = list(p.list_connected_pins())
            if connected:
                p.break_pin_links()
                n += 1
                R["disconnected"].append("%s.%s had %d links" % (label, pname(p), len(connected)))
        except Exception as e:
            R["errors"].append("%s %s: %s" % (label, pname(p), e))
    log("Broke %d pins on %s" % (n, label))
    return n

# Identify call nodes
for node in unreal.ObjectIterator(unreal.K2Node_CallFunction):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    title = ""
    try:
        title = str(BEL.get_node_title(node))
    except Exception:
        title = path
    low = title.lower()
    if "simple move to actor" in low or "get player pawn" in low or "get controller" in low:
        break_pins(node, title)

# For tick events: keep the one that connects to AddActorWorldRotation / AddMovementInput;
# disconnect any tick that still goes to SimpleMoveToActor.
ticks = []
for node in unreal.ObjectIterator(unreal.K2Node_Event):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    title = ""
    try:
        title = str(BEL.get_node_title(node))
    except Exception:
        title = path
    if "Tick" not in title:
        continue
    then = BEL.find_then_pin(node)
    targets = []
    if then:
        for cp in then.list_connected_pins():
            owner = cp.get_owning_node()
            ot = ""
            try:
                ot = str(BEL.get_node_title(owner))
            except Exception:
                ot = owner.get_class().get_name() if owner else "?"
            targets.append(ot)
    info = {"title": title, "path": path, "targets": targets}
    ticks.append(info)
    R["ticks"].append(info)
    log("Tick %s -> %s" % (title, targets))

# If a tick targets SimpleMoveToActor, break its then pin
for t in ticks:
    bad = any("simple move" in x.lower() or "player pawn" in x.lower() for x in t["targets"])
    good = any("world rotation" in x.lower() or "movement input" in x.lower() or "add actor" in x.lower() for x in t["targets"])
    if bad and not good:
        # find node again and break then
        for node in unreal.ObjectIterator(unreal.K2Node_Event):
            if node.get_path_name() == t["path"]:
                then = BEL.find_then_pin(node)
                if then:
                    then.break_pin_links()
                    log("Disconnected bad tick then: %s" % t["title"])
                break

BEL.compile_blueprint(char_bp)
ok = unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("Saved=%s" % ok)

# Re-dump ticks
R["ticks_after"] = []
for node in unreal.ObjectIterator(unreal.K2Node_Event):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    title = str(BEL.get_node_title(node)) if True else path
    if "Tick" not in title:
        continue
    then = BEL.find_then_pin(node)
    targets = []
    if then:
        for cp in then.list_connected_pins():
            owner = cp.get_owning_node()
            try:
                targets.append(str(BEL.get_node_title(owner)))
            except Exception:
                targets.append("?")
    R["ticks_after"].append({"title": title, "targets": targets})
    log("After: %s -> %s" % (title, targets))

R["pass"] = any(
    any("rotation" in x.lower() or "movement" in x.lower() for x in t.get("targets", []))
    for t in R["ticks_after"]
)
log("PASS=%s" % R["pass"])
json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE "+OUT)