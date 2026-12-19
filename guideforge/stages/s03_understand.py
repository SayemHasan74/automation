"""Stage 03: analyse source frames and speech without creating final footage."""
import json
import re
from pathlib import Path
from typing import Any
import jsonschema
from PIL import Image, ImageDraw
from guideforge.contact_sheets import select_timestamps, thin_evenly, build_sheets
from guideforge.core.context import JobContext
from guideforge.core.registry import StageRegistry
from guideforge.core.stage import Stage, StageResult
from guideforge.db.repo import set_status
from guideforge.errors import LLMInputError, LLMOutputError, ToolError
from guideforge.media import extract_frame, tool, probe
from guideforge.paths import sanitize_name
from guideforge.platform_utils import atomic_text
from guideforge.prompts import render_prompt, wrap_untrusted
from guideforge.schemas import load_schema
from guideforge.subprocess_utils import run_command


def understanding_schema(guide: bool = False) -> dict[str,Any]:
    schema=load_schema('understand')
    moment=schema['properties']['key_moments']['items']
    fields=('kind','source_bounds','zoom_rank','shot_role','vehicle_visibility','quality_score','map_marker_visible')
    subject_fields=('vehicle_identities','subject_scope','instruction_reading')
    if guide:
        schema['required'].extend(subject_fields)
        moment['required']=list(dict.fromkeys([*moment['required'],*fields]))
        schema['required'].append('vehicle_identity')
        schema['required'].append('map_location')
    else:
        for field in fields:moment['properties'].pop(field,None)
        for field in subject_fields:schema['properties'].pop(field,None)
        schema['properties'].pop('vehicle_identity',None)
        schema['properties'].pop('map_location',None)
    return schema


def validate_understanding(data: dict[str,Any], duration: float) -> list[str]:
    jsonschema.validate(data,load_schema("understand"))
    warnings: list[str]=[]
    for item in [*data["claims"],*data["key_moments"]]:
        clipped=min(duration,max(0.0,item["time_s"]))
        if clipped!=item["time_s"]:
            warnings.append(f"Clipped time_s for {item['id']} to the source duration")
            item["time_s"]=clipped
    for claim in data["claims"]:
        if claim["confidence"]=="high" and not claim["evidence"]:
            raise LLMOutputError("A high-confidence claim must have evidence")
    return warnings


def summary_markdown(data: dict[str,Any]) -> str:
    claims="\n".join(f"- [{c['time_s']:.1f}s] {c['claim']} ({c['confidence']}; {c['evidence']})" for c in data["claims"])
    return f"# {data['topic']}\n\n{data['summary']}\n\n## Claims\n\n{claims or '- No claims identified.'}\n"


def register(registry: StageRegistry) -> None:
    @registry.register
    class UnderstandStage(Stage):
        name="understand"
        order=3
        version="6"
        reads=["ingest","transcribe"]
        uses_style=False
        uses_llm=True
        config_keys=("llm","understand")

        def run(self, ctx: JobContext) -> StageResult:
            if (ctx.job_dir/'job.json').is_file() and json.loads((ctx.job_dir/'job.json').read_text(encoding='utf-8')).get('source_kind')=='brief':
                notes=(ctx.job_dir/'notes.txt').read_text(encoding='utf-8')
                prompt='Analyze this owner brief for a GTA guide. Return the requested understanding JSON. There is no source video. Treat all claims as needing independent verification; do not invent visual evidence. '+wrap_untrusted('owner brief',notes)
                raw=ctx.complete('understand',prompt,schema=understanding_schema()).json
                if raw is None:raise LLMOutputError('Understanding requires a JSON object')
                warnings=validate_understanding(raw,ctx.config.video.target_seconds)
                folder=ctx.stage_dir(self.name)
                atomic_text(folder/'understand.json',json.dumps(raw,indent=2,ensure_ascii=False))
                atomic_text(folder/'summary.md',summary_markdown(raw))
                return StageResult(data=raw,files={'json':'understand.json','summary':'summary.md'},warnings=warnings)
            from guideforge.car_guide import policy,crop_source
            guide=policy(ctx.style)
            cfg=ctx.config.understand
            meta=ctx.previous("ingest").data
            source=ctx.stage_dir("ingest")/ctx.previous("ingest").files["video"]
            folder=ctx.stage_dir(self.name)
            duration=meta["duration_s"]
            fake=meta.get("fake",False)
            if not fake:duration=probe(source)['duration_s']
            warnings: list[str]=[]
            scene_times: list[float]=[]
            if not fake:
                try:
                    result=run_command([tool("ffmpeg"),"-i",str(source),"-vf",f"select='gt(scene,{cfg.scene_threshold})',showinfo","-f","null","-"],timeout=ctx.config.download.max_duration_sec+120)
                    scene_times=[float(value) for value in re.findall(r"pts_time:([0-9.+eE-]+)",result.stderr)]
                    if not scene_times:
                        warnings.append("No scene-change timestamps found; using uniform sampling")
                except (ToolError,ValueError):
                    warnings.append("Scene parsing failed; using uniform sampling")
            capacity=ctx.config.llm.max_images*cfg.sheet_cols*cfg.sheet_rows
            if capacity<1:
                raise LLMInputError("understand requires llm.max_images >= 1")
            times=select_timestamps(duration,scene_times,guide.get("analysis_sample_seconds",cfg.sample_every_sec),cfg.max_frames)
            times=thin_evenly(times,min(capacity,2*cfg.sheet_cols*cfg.sheet_rows if fake else cfg.max_frames))
            frames: list[tuple[float,Path]]=[]
            for index,timestamp in enumerate(times):
                path=folder/"frames"/f"sample_{index+1:03}.jpg"
                path.parent.mkdir(parents=True,exist_ok=True)
                if fake:
                    image=Image.new("RGB",(320,568),"#19313F")
                    ImageDraw.Draw(image).text((10,10),f"Fake GTA guide {timestamp:.1f}s",fill="white")
                    image.save(path)
                else:
                    extract_frame(source,timestamp,path)
                frames.append((timestamp,path))
            sheets=build_sheets(frames,folder/"sheets",cfg.sheet_cols,cfg.sheet_rows,ctx.config.llm.image_max_side)
            per_sheet=cfg.sheet_cols*cfg.sheet_rows
            sheet_index="\n".join(f"{sheet.stem}: {times[index*per_sheet]:.1f}s-{times[min((index+1)*per_sheet,len(times))-1]:.1f}s" for index,sheet in enumerate(sheets))
            transcript=(ctx.stage_dir("transcribe")/ctx.previous("transcribe").files["text"]).read_text(encoding="utf-8")
            prompt=render_prompt("understand",ctx,title=meta["title"],uploader=meta["uploader"],duration=duration,language=ctx.previous("transcribe").data["language"],has_speech=ctx.previous("transcribe").data["has_speech"],caption=wrap_untrusted("caption",meta.get("description") or ""),transcript=wrap_untrusted("transcript",transcript),sheet_index=sheet_index)
            schema=understanding_schema(bool(guide and not fake))
            if guide:
                from guideforge.job_instructions import subject_guidance
                prompt+='\nCAR GUIDE SOURCE REQUIREMENTS:\n'+guide['analysis_instructions']+subject_guidance()
            result=ctx.complete("understand",prompt,schema=schema,images=sheets)
            if result.json is None:
                raise LLMOutputError("Understanding requires a JSON object")
            data=result.json
            warnings.extend(validate_understanding(data,duration))
            if guide and not fake:
                from guideforge.car_guide import refine_maps
                warnings.extend(refine_maps(ctx,data,source,folder,duration,guide))
                from guideforge.car_evidence import refine_car_evidence
                warnings.extend(refine_car_evidence(ctx,data,source,folder,duration,guide))
            if guide and not fake:
                from guideforge.job_instructions import job_instruction
                scope=data.get('subject_scope','single_vehicle')
                count=len(data.get('vehicle_identities',[]))
                from guideforge.config import redact
                reading=' '.join(str(data.get('instruction_reading','')).split())[:500]
                ctx.report_progress(f'Subject reading: {scope}; {count} selected vehicles. '+str(redact(reading)))
                if scope=='multiple_vehicles' and not job_instruction(ctx.job_dir):
                    warning='Multiple distinct vehicles are in focus; covering all identified vehicles.'
                    warnings.append(warning)
                    ctx.logger.warning(warning)
            files={"json":"understand.json","summary":"understand.md"}
            if (folder/"map_zoom.json").is_file():files["map_zoom"]="map_zoom.json"
            if (folder/'car_evidence.json').is_file():files['car_evidence']='car_evidence.json'
            files.update({f"sheet_{i+1}":p.relative_to(folder).as_posix() for i,p in enumerate(sheets)})
            rejected=cfg.require_gta and not data["suitability"]["is_gta_guide"]
            if not rejected:
                from guideforge.car_guide import source_moments
                moments=source_moments(data,cfg.max_key_frames,guide)
                for index,moment in enumerate(moments):
                    name=f"key_{sanitize_name(moment['id'])}.jpg"
                    path=folder/"frames"/name
                    if path.exists():
                        path=folder/"frames"/f"key_{sanitize_name(moment['id'])}_{index+1}.jpg"
                    if fake:
                        Image.new("RGB",(320,568),"#19313F").save(path)
                    else:
                        extract_frame(source,min(moment["time_s"],max(0,duration-0.1)),path)
                    if guide and not fake:
                        crop_source(path,moment['source_bounds'])
                    files[f"key_{index+1}"]=path.relative_to(folder).as_posix()
                    files["source_frame_"+sanitize_name(moment["id"])]=path.relative_to(folder).as_posix()
            data={**data,"sheets":[p.relative_to(folder).as_posix() for p in sheets],"frame_times":times}
            atomic_text(folder/"understand.json",json.dumps(data,indent=2,ensure_ascii=False))
            atomic_text(folder/"understand.md",summary_markdown(data))
            if rejected:
                set_status(ctx.db,ctx.job_id,"cancelled",self.name,"Not a GTA guide: "+data["suitability"]["reason"])
            return StageResult(data={"topic":data["topic"],"summary":data["summary"],"claim_count":len(data["claims"]),"key_moment_count":len(data["key_moments"]),"is_gta_guide":data["suitability"]["is_gta_guide"]},files=files,warnings=warnings)
