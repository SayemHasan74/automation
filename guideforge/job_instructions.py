"""Per-job subject instructions shared by all generation stages."""
import json
from pathlib import Path
from typing import Any


SUBJECT_STAGES = frozenset({
    'understand', 'research_factcheck', 'script', 'scene_plan', 'visuals', 'packaging',
})


def job_instruction(job_dir: Path) -> str:
    path = job_dir / 'notes.txt'
    return path.read_text(encoding='utf-8').strip() if path.is_file() else ''


def instruction_block(job_dir: Path, style: dict[str, Any]) -> str:
    note = job_instruction(job_dir)
    if not note:
        return ''
    # Reference images are passed separately, never serialize their binary data.
    profile = {key: style[key] for key in (
        'topic.json', 'style_guide.md', 'visual.json', 'voice.json',
        'feedback_rules.md', 'pronunciation.json',
    ) if key in style}
    return (
        'USER INSTRUCTION (highest priority)\n'
        'Use the instruction to determine the subject, scope and focus. '
        'If the style or an automatic reading conflicts on subject, the user instruction wins. '
        'Keep the active style for look, voice and structure. Use only supported source evidence.\n'
        + 'BEGIN USER INSTRUCTION\n' + note + '\nEND USER INSTRUCTION'
        + '\nACTIVE STYLE PROFILE (base look, voice and structure)\n'
        + json.dumps(profile, ensure_ascii=False)
    )


def with_job_instruction(prompt: str, job_dir: Path, style: dict[str, Any]) -> str:
    block = instruction_block(job_dir, style)
    return prompt + '\n\n' + block if block else prompt


def subject_guidance() -> str:
    return (
        '\nDetermine the requested subject before selecting evidence. Follow the user instruction '
        'if present. For one requested vehicle select only that vehicle. For a location or '
        'multiple vehicles, include every distinct vehicle in the requested focus that the source '
        'supports. With no instruction, keep a single-car guide for a single car; when several '
        'distinct vehicles are the focus, cover all of them. For vague instructions choose the '
        'most reasonable reading from the source, record it in instruction_reading and continue. '
        'Do not invent identities. For multiple vehicles, use distinct visible descriptions when exact names are unavailable. Set subject_scope to single_vehicle, multiple_vehicles, or other. '
        'List each selected vehicle in vehicle_identities and connect it to source moment IDs. '
        'Select map views for all requested destinations. Keep vehicle_identity as the first '
        'selected vehicle for compatibility.'
    )
