"""Unique technical-reference fallbacks; safety rejections are never retried."""
from pathlib import Path
from typing import Any,Callable
from guideforge.errors import ImageReferenceError


def generate_with_fallback(call: Callable[...,Path], *, reference: Path | None,style_references: list[Path],**kwargs: Any) -> tuple[Path,dict]:
    variants=[('references',reference,style_references),('style_references_removed',reference,[]),('text_only',None,[])]
    if reference and str(kwargs.get('variant','')).startswith(('preserve:','redraw:')):
        variants=[entry for entry in variants if entry[1] is not None]
    tried=set();attempts=[];last=None
    for label,scene,styles in variants:
        key=(str(scene) if scene else None,tuple(str(p) for p in styles))
        if key in tried:continue
        tried.add(key);attempts.append(label)
        try:return call(reference=scene,style_references=styles,billable=len(attempts)==1,**kwargs),{'fallback':label,'attempts':attempts}
        except ImageReferenceError as exc:
            import logging
            from guideforge.config import redact
            logging.getLogger('guideforge').warning('Technical image reference rejection (%s): %s',label,redact(str(exc)))
            from guideforge.activity import current,emit
            runtime=current()
            if runtime:emit(runtime.job_id,'image_fallback',level='warning',data={'i':'current'})
            last=exc
    if last:raise last
    raise ImageReferenceError('No reference-compatible request was available')
