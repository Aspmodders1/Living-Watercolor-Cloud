"""Script continuity without changing text, voice, or explicit JSON staging."""
import re
from story import parse_script as parse_v5
from continuity import canonical
from catalog import load_catalog
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def parse_script(text,**kwargs):
    catalog=load_catalog(ROOT/'character-engine/demo-catalog.json')
    names={canonical(p['name']):p['name'] for p in catalog.values()}
    names.update({canonical(cid):p['name'] for cid,p in catalog.items()})
    def name(s):
        n=' '.join(s.strip().split());return names.setdefault(canonical(n),n)
    lines=[]
    for line in text.splitlines():
        if ':' not in line:lines.append(line);continue
        tag,value=line.split(':',1);tag=tag.strip()
        if tag in ('शीर्षक','title','स्थान','scene'):lines.append(line);continue
        if tag in ('आवाज़','voice','क्रिया','action'):
            parts=value.split(',')
            if parts:parts[0]=' '+name(parts[0])
            if tag in ('क्रिया','action') and len(parts)==5:parts[4]=' '+name(parts[4])
            lines.append(tag+':'+','.join(parts));continue
        m=re.fullmatch(r'(.+?)\s*\[([^]]+)\]',tag)
        label=name(m[1] if m else tag)
        if m:label+=' ['+m[2]+']'
        lines.append(label+':'+value)
    raw,cat=parse_v5('\n'.join(lines),**kwargs)
    # Same set of performers revisiting the immediately preceding location:
    # keep screen positions and facing stable even when dialogue order reverses.
    prior=None
    for sc in raw['scenes']:
        if prior and prior['location']==sc['location']:
            old={a['character']:a for a in prior['cast']}
            if set(old)=={a['character'] for a in sc['cast']}:
                for a in sc['cast']:
                    p=old[a['character']]
                    a['from']=p['to'].copy();a['to']=p['to'].copy();a['facing']=p['facing']
        prior=sc
    return raw,cat
