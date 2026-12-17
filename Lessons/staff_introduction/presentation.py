# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Read presentation geometry from the accepted Score-rendered animatics.

Musical coordinates still come from the Kernel. This only transfers the accepted
engraving, header spacing and display sizes into the introductory reveal scene.
"""
import json
import pathlib
import re
import xml.etree.ElementTree as ET
from build_page import box

HERE = pathlib.Path(__file__).resolve().parent

def presentation():
    source = (HERE.parent / 'crescent_clef_satb/One_Fingering.html').read_text()
    facts = json.JSONDecoder().raw_decode(source.split('const FACTS = ', 1)[1])[0]
    svg = ET.fromstring(re.search(r'<svg\b[\s\S]*?</svg>', source)[0])
    pc = facts['per_cent']
    moving = next(n for n in svg.iter() if n.get('id') == 'moving-head')
    row = next(n for n in moving if n.get('data-class') == 'Do')
    dot, ring, *text_marks = list(row)
    bbox = lambda n: box(ET.tostring(n, encoding='unicode'))
    x0, y0, x1, y1 = bbox(dot)
    cx, cy = (x0+x1)/2, (y0+y1)/2
    # Score may emit the name and octave subscript as separate glyph paths.
    label_boxes = [bbox(n) for n in text_marks if bbox(n)[2] < x0]
    pitch_boxes = [bbox(n) for n in text_marks if bbox(n)[0] > x1 and n.get('fill') != '#ffffff']
    if not label_boxes or not pitch_boxes:
        raise ValueError('the Do row needs a full left label and right pitch label')
    ring_box = bbox(ring)
    clef = next(n for n in svg.iter() if n.get('class') == 'StaffLines' and n.get('fill') == '#ffffff' and n.get('d', '').count('C') == 4)
    clef_left = bbox(clef)[0]
    score_label = next(n for n in svg.iter() if n.get('id') == 'score-label')
    tuning_box = bbox(next(iter(score_label)))
    # Edwin's capital M is 722/1000 em high; this accepted outline is its ink height.
    tuning_em = (tuning_box[3]-tuning_box[1])/.722/pc
    quarter = (HERE.parent / 'crescent_clef_satb/Crescent_Clef_SATB.html').read_text()
    quarter_facts = json.JSONDecoder().raw_decode(quarter.split('const FACTS = ', 1)[1])[0]
    cursor_pc = quarter_facts['octave_px']/1200
    quarter_svg = ET.fromstring(re.search(r'<svg\b[\s\S]*?</svg>', quarter)[0])
    head = next(n for n in quarter_svg.iter() if n.get('class') == 'Note' and n.get('d','').count('M') == 1)
    head.attrib.pop('transform', None)
    hb = bbox(head)
    return dict(cursor_width_cents=26/cursor_pc, cursor_overhang_cents=60/cursor_pc, source='One_Fingering.html / Crescent_Clef_SATB.html',
                dot_path=dot.get('d'), dot_center=[cx,cy], dot_scale=1/pc,
                head_path=head.get('d'), head_center=[(hb[0]+hb[2])/2,(hb[1]+hb[3])/2], head_scale=(y1-y0)/pc/(hb[3]-hb[1]),
                ring_cents=(ring_box[3]-ring_box[1])/pc, ring_pen_cents=float(ring.get('stroke-width'))/pc,
                dot_to_clef_left_cents=(clef_left-cx)/pc,
                left_label_cents=(cx-max(b[2] for b in label_boxes))/pc, right_label_cents=(min(b[0] for b in pitch_boxes)-cx)/pc,
                tuning_em_cents=tuning_em, label_em_cents=tuning_em*.9,
                tuning_above_cents=(facts['staff_top']-tuning_box[3])/pc)
