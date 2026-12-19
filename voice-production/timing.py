"""Sample-based schedule. No time stretch, no cropped dialogue, no collisions."""
import math

RATE=24000
def schedule(story, lengths):
    if len(lengths)!=len(story['dialogue_timeline']):raise ValueError('Missing dialogue')
    scenes=[];rows=[];offset=0;i=0
    for scene in story['scenes']:
        cursor=0
        for cue in sorted(scene.get('dialogue',[]),key=lambda q:q['at']):
            length=lengths[i]
            if type(length) is not int or length<=0:raise ValueError('Invalid audio length')
            # Keep authored starts when possible, allow later starts if a take needs more time.
            start=max(round(cue['at']*RATE),cursor)
            rows.append({'id':f'{i+1:02d}','scene_id':scene['id'],'character':cue['character'],'text':cue['text'],'start_sample':offset+start,'length_samples':length,'local_start_sample':start})
            cursor=start+length+round(.22*RATE);i+=1
        # Preserve full voice and minimum 220ms tail, extending rather than speeding speech.
        duration=max(scene['duration'],math.ceil(cursor/RATE))
        scenes.append({'scene_id':scene['id'],'start_sample':offset,'duration_samples':duration*RATE,'original_duration_s':scene['duration']})
        offset+=duration*RATE
    return {'sample_rate':RATE,'duration_samples':offset,'scenes':scenes,'cues':rows,'timing_policy':'No truncation or tempo shift; scenes may extend'}
