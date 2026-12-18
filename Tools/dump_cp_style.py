open(r'D:\PROJECT\VoyagerCoverTest\Tools\cp_marker.txt','w').write('start')
import unreal
imc = unreal.load_asset('/Game/Voyager/Inputs/IMC_Default')
for m in imc.get_editor_property('mappings'):
    action = m.get_editor_property('action')
    name = action.get_name() if action else 'None'
    kp = m.get_editor_property('keys')
    keys = [str(x) for x in kp] if kp else []
    unreal.log('MAP %s -> %s' % (name, keys))