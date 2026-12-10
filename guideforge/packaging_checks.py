"""Validate posting text and apply deterministic disclosure/source-credit rules."""
import re
from copy import deepcopy
from typing import Any
import jsonschema
from guideforge.config import Config
from guideforge.schemas import load_schema


def normalize(text: str) -> str:
    return ' '.join(text.split())


def check_packages(data: dict, hook: str, enabled: list[str], specs: dict) -> tuple[dict,list[str],list[str]]:
    result=deepcopy(data);errors=[e.message for e in jsonschema.Draft202012Validator(load_schema('packaging')).iter_errors(result)];warnings=[]
    if errors:return result,errors,warnings
    packages=result['packages']
    if [p['platform'] for p in packages]!=enabled:errors.append('Packages must contain each enabled platform once, in configured order')
    for package in packages:
        platform=package['platform'];limits=specs[platform];lines=package['caption'].splitlines()
        if normalize(package['hook'])!=normalize(hook) or not lines or normalize(lines[0])!=normalize(hook):
            warnings.append(f'{platform}: corrected hook and first caption line')
        package['hook']=hook;package['caption']='\n'.join([hook,*lines[1:]])
        hashtags=[tag for tag in package['hashtags'] if re.fullmatch(r'#[A-Za-z0-9_]{2,40}',tag)]
        if len(hashtags)!=len(package['hashtags']):warnings.append(f'{platform}: removed invalid hashtags')
        package['hashtags']=hashtags
        if len(hashtags)>limits['hashtags_max']:errors.append(f'{platform}: too many hashtags')
        if not any(tag.casefold().startswith('#gta') or tag.casefold()=='#grandtheftauto' for tag in hashtags):errors.append(f'{platform}: include a broad GTA hashtag')
        if re.search(r'https?://|www\.|\b(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}(?:/|\b)',package['caption'],re.I):errors.append(f'{platform}: links are not allowed in captions')
        for field in ('title','caption','description'):
            if limits.get(field+'_max') is not None and len(package[field])>limits[field+'_max']:errors.append(f'{platform}: {field} exceeds its limit')
        if limits.get('tags_total_chars_max') is not None and len(','.join(package['keywords']))>limits['tags_total_chars_max']:errors.append(f'{platform}: keywords exceed their total limit')
        if platform!='youtube' and (package['title'] or package['keywords']):errors.append(f'{platform}: title and keywords must be empty')
        if platform not in {'youtube','facebook'} and package['description']:errors.append(f'{platform}: description must be empty')
    return result,errors,warnings


def append_required(text: str, suffixes: list[str], limit: int | None, *, hook: str = '') -> str:
    suffix='\n'.join(suffixes)
    if not suffix:return text
    budget=(limit-len(suffix)-1) if limit is not None else len(text)
    if budget<len(hook):raise ValueError('Platform limit cannot fit the hook and required disclosure/credit')
    body=text[:max(0,budget)].rstrip()
    return '\n'.join(filter(None,[body,suffix]))


def postprocess(data: dict, config: Config, specs: dict, *, source_url: str = '', owner_script: bool = False) -> dict:
    result=deepcopy(data)
    for package in result['packages']:
        platform=package['platform'];disclosure=config.packaging.disclosure_line if config.packaging.add_disclosure else '';suffixes=[]
        if platform in {'youtube','facebook'}:
            if config.packaging.credit_source and source_url and not owner_script:suffixes.append('Idea inspired by: '+source_url)
            if disclosure:suffixes.append(disclosure)
            package['description']=append_required(package['description'],suffixes,specs[platform].get('description_max'))
        elif disclosure:
            package['caption']=append_required(package['caption'],[disclosure],specs[platform].get('caption_max'),hook=package['hook'])
    return result


def paste_text(package: dict) -> str:
    return '\n\n'.join(label+'\n'+value for label,value in [('TITLE',package['title']),('CAPTION',package['caption']),('DESCRIPTION',package['description']),('KEYWORDS',', '.join(package['keywords'])),('HASHTAGS',' '.join(package['hashtags']))])+'\n'
