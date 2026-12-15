"""Posting text grounded in the finished frames and narration."""
import json
from guideforge.core.context import JobContext
from guideforge.core.registry import StageRegistry
from guideforge.core.stage import Stage,StageResult
from guideforge.db.repo import get_job
from guideforge.packaging_checks import check_packages,postprocess,paste_text
from guideforge.part4_artifacts import stage_json,draft_with_repair,owner_inputs
from guideforge.platform_utils import atomic_text
from guideforge.prompts import render_prompt,wrap_untrusted
from guideforge.schemas import load_schema


def register(registry: StageRegistry) -> None:
    @registry.register
    class PackagingStage(Stage):
        name='packaging';order=11;version='1'
        reads=['script','qc','understand'];uses_style=True;uses_llm=True
        config_keys=('llm','platforms.enabled','packaging','app.language')
        def run(self,ctx: JobContext) -> StageResult:
            script=stage_json(ctx,'script','json');hook=script['beats'][0]['text'];folder=ctx.stage_dir(self.name)
            enabled=[p for p in ctx.config.platforms.enabled if ctx.platform_specs[p]['enabled']];specs={p:ctx.platform_specs[p] for p in enabled}
            notes,feedback=owner_inputs(ctx.job_dir,self.name)
            claims=stage_json(ctx,'research_factcheck','claims');unverified=any(item.get('unverified') for item in claims)
            prompt=render_prompt('packaging',ctx,hook=hook,script_text=(ctx.stage_dir('script')/'script.txt').read_text(encoding='utf-8'),unverified_note='yes' if unverified else 'no',platform_specs_json=json.dumps(specs),owner_notes=notes)
            if feedback:prompt+='\nOwner packaging feedback:\n'+wrap_untrusted('packaging feedback',feedback)
            def validate(raw: dict) -> list[str]:return check_packages(raw,hook,enabled,specs)[1]
            if ctx.config.llm.provider=='fake':
                from guideforge.fixtures import packaging
                raw=packaging(hook,enabled)
                if feedback:
                    for package in raw['packages']:
                        if package['platform']=='youtube':package['title']='GTA route planning: choose your approach'
                        package['caption']=hook+'\nPlan the approach before your next move.'
            else:
                qc=ctx.previous('qc');images=[ctx.stage_dir('qc')/qc.files[key] for key in ('sheet','cover_1')]
                original=ctx.complete
                # Preserve the finished-video evidence on the one repair attempt too.
                def complete(task: str,text: str,**options: object) -> object:return original(task,text,images=images,**options)
                ctx.complete=complete
                try:raw=draft_with_repair(ctx,'packaging',prompt,load_schema('packaging'),validate)
                finally:ctx.complete=original
            raw,errors,warnings=check_packages(raw,hook,enabled,specs)
            if errors:
                from guideforge.errors import ValidationFailure
                raise ValidationFailure(errors)
            job=get_job(ctx.db,ctx.job_id);seen=ctx.db.execute('SELECT url FROM seen_sources WHERE source_key=?',(job['source_key'],)).fetchone()
            source=seen['url'] if seen else job['source_url'] if job['source_url'].startswith(('https://','http://')) else ''
            result=postprocess(raw,ctx.config,specs,source_url=source,owner_script=script.get('mode')=='owner_script' or job['source_key'].startswith('script:'))
            from guideforge.editing import apply_package_edits
            apply_package_edits(ctx.job_dir,result)
            files={'json':'packages.json','summary':'packaging.md'}
            disclosure=ctx.stage_dir('visuals')/'media_sources.md'
            if disclosure.is_file():
                atomic_text(folder/'media_sources.md',disclosure.read_text(encoding='utf-8'));files['media_disclosure']='media_sources.md'
            atomic_text(folder/'packages.json',json.dumps(result,indent=2,ensure_ascii=False))
            for package in result['packages']:
                name='post_'+package['platform']+'.txt';atomic_text(folder/name,paste_text(package));files[package['platform']]=name
            atomic_text(folder/'packaging.md','# Packaging\n\n'+ '\n\n'.join('## '+p['platform']+'\n\n'+paste_text(p) for p in result['packages'])+'\nPinned comment: '+result['pinned_comment']+'\n'+'\n'.join('Warning: '+w for w in warnings))
            return StageResult(data=result,files=files,warnings=warnings)
