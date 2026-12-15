"""Focused static checks for dashboard security and portable runtime code."""
import ast
import re
from pathlib import Path

root=Path(__file__).resolve().parents[2]
web=list((root/'web').rglob('*'))
issues=[]
for file in web:
    if not file.is_file():continue
    text=file.read_text(encoding='utf-8')
    if 'innerHTML' in text:issues.append(file.name+': unsafe HTML API')
    if re.search(r'https?://[A-Za-z0-9]',text):issues.append(file.name+': external URL')
    if re.search(r'(?:/Users/|[A-Z]:\\\\)',text):issues.append(file.name+': hard-coded machine path')
for file in (root/'guideforge').rglob('*.py'):
    text=file.read_text(encoding='utf-8')
    for node in ast.walk(ast.parse(text)):
        if isinstance(node,ast.Call) and any(k.arg=='shell' and isinstance(k.value,ast.Constant) and k.value.value is True for k in node.keywords):issues.append(file.name+': shell execution')
    if re.search(r'(?:/Users/|[A-Z]:\\\\)',text):issues.append(file.name+': hard-coded machine path')
# Compare actual configured secrets without printing their values.
from dotenv import dotenv_values
secrets=[value for key,value in dotenv_values(root/'.env').items() if value and len(value)>=12 and any(word in key.lower() for word in ('token','secret','api_key','password'))]
for file in [*web,*list((root/'data/part13_acceptance').rglob('*.log'))]:
    if file.is_file() and file.suffix in {'.html','.js','.css','.log'}:
        text=file.read_text(encoding='utf-8',errors='replace')
        if any(value in text for value in secrets):issues.append(file.name+': configured secret found')
if issues:raise SystemExit('\n'.join(issues))
print('PASS: no unsafe HTML, external UI URLs, hard-coded machine paths, shell execution or configured secrets in checked UI/log files')
