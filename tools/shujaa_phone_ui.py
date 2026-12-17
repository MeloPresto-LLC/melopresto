#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Drive the normal MeloPresto Jammer game connection UI using observed accessibility bounds."""
import argparse
from pathlib import Path
import re
import subprocess
import time
import xml.etree.ElementTree as ET

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--adb',default=str(Path.home()/'Library/Android/sdk/platform-tools/adb'))
    parser.add_argument('--serial',required=True)
    parser.add_argument('--host',default='10.0.2.2')
    parser.add_argument('--port',type=int)
    parser.add_argument('--evidence',type=Path,required=True)
    parser.add_argument('--tap-re',action='store_true')
    parser.add_argument('--repeat-taps',type=int,default=1)
    parser.add_argument('--hold-ms',type=int,default=350)
    parser.add_argument('--gap-ms',type=int,default=60)
    parser.add_argument('--move-class',type=int,default=0)
    parser.add_argument('--home-view',action='store_true')
    args=parser.parse_args()
    assert 1<=args.repeat_taps<=128 and 1<=args.hold_ms<=2000 and 0<=args.gap_ms<=500
    assert -34<=args.move_class<=34
    args.evidence.mkdir(parents=True,exist_ok=True)
    step=0
    def adb(*command):return subprocess.check_output([args.adb,'-s',args.serial,*command])
    def dump():
        nonlocal step
        raw=adb('exec-out','uiautomator','dump','/dev/tty').decode()
        xml=raw[raw.index('<?xml'):raw.index('</hierarchy>')+len('</hierarchy>')]
        step+=1;(args.evidence/f'phone-ui-{step}.xml').write_text(xml)
        return ET.fromstring(xml)
    def center(node):
        x1,y1,x2,y2=map(int,re.findall(r'\d+',node.attrib['bounds']))
        # Android accepts fractional coordinates. Truncating an odd-sized field
        # moves a nominal center contact into the neighboring chording zones.
        return str((x1+x2)/2),str((y1+y2)/2)
    def tap(node):adb('shell','input','tap',*center(node))
    tree=dump()
    if any(n.get('text')=='Free Play' for n in tree.iter('node')):
        tap(next(n for n in tree.iter('node') if n.get('text')=='Jammer Shujaa'));tree=dump()
    if args.port is not None:
        assert 1<=args.port<=65535 and re.fullmatch(r'[a-zA-Z0-9.:-]+',args.host)
        reconnect=next((n for n in tree.iter('node') if n.get('text')=='Reconnect'),None)
        if reconnect is not None:tap(reconnect);tree=dump()
        for label,value in [('Mac address',args.host),('Port shown by the game',str(args.port))]:
            field=next(n for n in tree.iter('node') if n.get('class')=='android.widget.EditText' and any(c.get('text')==label for c in n.iter('node')))
            tap(field);adb('shell','input','keyevent','123')
            if field.get('text'):adb('shell','input','keyevent',*(['67']*len(field.get('text'))))
            adb('shell','input','text',value);adb('shell','input','keyevent','4');tree=dump()
        tap(next(n for n in tree.iter('node') if n.get('text')=='Connect'))
        tree=dump()
    if args.home_view:
        tap(next(n for n in tree.iter('node') if n.get('text')=='Re0'));tree=dump()
    for _ in range(abs(args.move_class)):
        label='Notes →' if args.move_class>0 else '← Notes'
        tap(next(n for n in tree.iter('node') if n.get('text')==label));tree=dump()
        print(next((n.get('content-desc') for n in tree.iter('node') if n.get('content-desc','').startswith('MeloPresto button field;')),'Field description missing'),flush=True)
    if args.tap_re:
        node=next(n for n in tree.iter('node') if n.get('content-desc')=='MeloPresto button field; Re0 at center')
        point=center(node)
        for _ in range(args.repeat_taps):
            adb('shell','input','swipe',*point,*point,str(args.hold_ms))
            if args.repeat_taps>1:time.sleep(args.gap_ms/1000)
        tree=dump()
    (args.evidence/'phone-screen.png').write_bytes(adb('exec-out','screencap','-p'))
    print('\n'.join(n.get('text','') for n in tree.iter('node') if n.get('text')))

if __name__=='__main__':main()
