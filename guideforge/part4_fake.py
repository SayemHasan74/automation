"""Fixed offline fixtures; stages 04-06 never call an LLM in fake mode."""
from typing import Any


def fake_claims() -> list[dict[str,Any]]:
    return [{'id':identity,'claim':claim,'type':'tip','time_s':float(index),'evidence':'visual','confidence':'high'} for index,(identity,claim) in enumerate([('route','Choose a direct route to the next objective.'),('cover','Use nearby cover during the approach.'),('map','Check the map before changing direction.')])]


def fake_script() -> dict[str,Any]:
    rows=[('hook','hook','Cut wasted driving with a smarter route.',[],['route']),('route','tip','Choose your next objective before leaving, then trace a direct path.',['route'],['objective']),('cover','tip','Stay near cover when moving between exposed areas during your approach.',['cover'],['cover']),('map','tip','Check the map before turning so each move follows your plan.',['map'],['map']),('closer','closer','Keep moving with purpose.',[],['purpose'])]
    return {'title_idea':'Plan a smarter GTA route','hook_alternatives':['Make every turn count on your next route.','A planned approach keeps your route focused.','Spend less time choosing where to drive.'],'beats':[dict(id=identity,kind=kind,text=text,claim_ids=claims,emphasis_words=emphasis) for identity,kind,text,claims,emphasis in rows]}


def fake_scene_plan(script: dict[str,Any]) -> dict[str,Any]:
    moves=['push_in','pull_out','orbit','parallax_drift','static']
    keywords=['Smarter Route','Objective','Cover','Map','Purpose']
    scenes=[]
    for index,beat in enumerate(script['beats']):
        scenes.append({'id':f'scene_{index+1}','beat_ids':[beat['id']],'layout':'image_with_text_stack','visual':{'source':'generated_background' if index%2==0 else 'abstract_background','key_frame_id':'','image_prompt':'A clean stylized three dimensional city avenue with bold colors and soft cinematic lighting from a low viewpoint','depth_hint':'landscape','reference_strength':'low'},'camera':{'move':moves[index],'intensity':0.6,'focus':'center'},'text_stack':[{'text':keywords[index],'role':'headline' if index==0 else 'keyword','emphasis':True,'depth_layer':0,'enter':'fly_in','exit':'fade'}],'transition_out':'depth_wipe' if index%2==0 else 'cut','sfx':'whoosh' if index==0 else 'none'})
    return {'music_mood':'energetic','scenes':scenes}
