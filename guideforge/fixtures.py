"""Small handwritten semantic fixtures for Part 9's offline services."""
from copy import deepcopy
from typing import Any

def feedback() -> dict[str,Any]:
    return {'actions':[{'target':'script','scene_id':'','instruction':'Make the hook clearer and punchier while keeping all facts.','voice_name':'','voice_rate':''}],'suggested_rules':['Keep hooks concise and useful.']}

def scene_patch(scene: dict, vocab: dict) -> dict:
    result=deepcopy(scene)
    result['camera']['move']=next((v for v in vocab['camera_moves'] if v!=scene['camera']['move']),scene['camera']['move'])
    return result

def style_extract(visual: dict, vocab: dict) -> dict:
    return {'profile_name':'measured-style','summary':'Fast, clear pacing with bold text and deliberate camera movement.','style_guide_md':'\n\n'.join('## '+heading+'\n\n- Keep the delivery clear.\n- Use brisk, readable pacing.' for heading in ['Voice and tone','Pacing','Hook rules','Script structure','Length','Words to avoid',"Do and don't"]),'visual':{'colors':deepcopy(visual['colors']),'captions':{'style':vocab['caption_styles'][0],'position':'lower_third','max_words_on_screen':4,'highlight_current_word':True},'camera':deepcopy(visual['camera']),'transitions':deepcopy(visual['transitions'])},'music_mood':vocab['music_moods'][0],'voice_rate':'+0%','unsupported_effects':[{'effect':'particles','description':'Emit a short burst of particles behind the headline.'},{'effect':'split_screen','description':'Reveal two panels with opposing lateral movement.'}]}


def packaging(hook: str, enabled: list[str]) -> dict:
    return {'pinned_comment':'Which route would you try next?','packages':[{'platform':platform,'title':'Plan a clearer GTA route' if platform=='youtube' else '', 'hook':hook,'caption':hook+'\nCheck your approach before moving.','description':'Plan your approach. Follow the steps in this guide.' if platform in {'youtube','facebook'} else '', 'keywords':['GTA','GTA guide','GTA tips','GTA route','game guide','GTA walkthrough','GTA strategy','route planning'] if platform=='youtube' else [],'hashtags':['#GTA','#GTAGuide'],'cover_text':'Plan Your Route','language':'en'} for platform in enabled]}
