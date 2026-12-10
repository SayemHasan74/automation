"""Deterministic offline replies, including simple structured-output schemas."""
import json
import re
from pathlib import Path
from typing import Any
import jsonschema
from guideforge.providers.base import LLMResult
from guideforge.providers.registry import register
from guideforge.errors import LLMOutputError


def schema_value(schema: dict[str, Any], root: dict[str, Any] | None = None) -> Any:
    root = root or schema
    if "$ref" in schema:
        target: Any = root
        for part in schema["$ref"].removeprefix("#/").split("/"):
            target = target[part.replace("~1","/").replace("~0","~")]
        return schema_value(target,root)
    if "const" in schema:
        return schema["const"]
    if "enum" in schema:
        return schema["enum"][0]
    for option in ("anyOf", "oneOf"):
        if option in schema:
            return schema_value(schema[option][0],root)
    kind = schema.get("type", "object" if "properties" in schema else "string")
    if isinstance(kind,list):
        kind = next((k for k in kind if k != "null"),"null")
    if kind == "object":
        return {name:schema_value(value,root) for name,value in schema.get("properties",{}).items()}
    if kind == "array":
        count = max(1,schema.get("minItems",0))
        count = min(count,schema.get("maxItems",count))
        return [schema_value(schema.get("items",{}),root) for _ in range(count)]
    if kind in {"number","integer"}:
        return max(schema.get("minimum",0),min(0,schema.get("maximum",0)))
    if kind == "boolean":
        return True
    if kind == "null":
        return None
    return ("fake" + "x"*schema.get("minLength",0))[:schema.get("maxLength",max(4,schema.get("minLength",0)))]


@register("llm", "fake")
class FakeLLM:
    def complete(self, task: str, prompt: str, *, schema: dict | None = None, images: list[Path] | None = None, model: str | None = None, timeout: int | None = None, search: bool = False) -> LLMResult:
        if task == "smoke":
            match = re.search(r"<the word (.*?)>",prompt,re.DOTALL)
            data = {"ok":True,"word":match.group(1) if match else "fake"}
        elif task == "understand" and schema is not None:
            data={"topic":"Plan a faster GTA route","game_context":"GTA Online","speech_language":"en","summary":"The guide recommends planning a route and using cover. Check the map before moving to the next objective.","suitability":{"is_gta_guide":True,"reason":"A practical GTA route-planning guide."},"claims":[{"id":"route","claim":"Plan your route before starting the objective.","type":"tip","time_s":0.2,"evidence":"spoken","confidence":"medium"}],"key_moments":[{"id":"map","time_s":1.0,"description":"Check the route on the map.","importance":5,"needs_screenshot":True}],"on_screen_text":[],"risk_flags":["none"]}
        elif schema is not None:
            data = schema_value(schema)
        else:
            text = "Save time in GTA: plan your route before starting. Pick a nearby objective. Use cover. Check the map. Try this on your next run."
            return LLMResult(text,{"task":task,"text":text},model or "fake-default",{"calls":1})
        if schema is not None:
            try:
                jsonschema.validate(data,schema)
            except jsonschema.ValidationError as exc:
                raise LLMOutputError(f"Fake reply cannot satisfy this schema: {exc.message}") from exc
        return LLMResult(json.dumps(data),data,model or "fake-default",{"calls":1})
