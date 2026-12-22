#!/usr/bin/env python3
"""Summarize nested latency events for each slow frame gap. No ROM data."""
import argparse
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('log',type=Path)
a=p.parse_args()
events=[]
for line in a.log.read_text().splitlines():
    fields=line.split()
    if len(fields)!=4: continue
    us, name, elapsed, detail=fields
    try: t, duration, value=int(us), int(elapsed), int(detail)
    except ValueError: continue
    if t>=0 and duration>=0 and (name.startswith('ra.') or name.startswith('mupen.')):
        events.append((t,t+duration,name,value))
events.sort()
for start,end,name,_ in events:
    if name != 'ra.frame_gap': continue
    print(f'{start/1000000:.6f}s: {(end-start)/1000:.2f} ms gap')
    for t,finish,event,value in events:
        if event=='ra.frame_gap' or t>=end or finish<=start: continue
        print(f'  {event:26s} {(finish-t)/1000:8.2f} ms  offset={(t-start)/1000:+.2f} ms  detail={value}')
