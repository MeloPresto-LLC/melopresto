# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Recognition evidence must survive failure and never certify score accuracy."""
from pathlib import Path
from types import SimpleNamespace
import json

import pytest

from tools.musicxml_to_melo.optical_source import recognize
from tools.tests.test_melo_ready_complete import SCORE


def inputs(tmp_path):
    source=tmp_path/'source.pdf';source.write_bytes(b'%PDF-test')
    binary=tmp_path/'Audiveris';binary.write_bytes(b'launcher')
    runtime=tmp_path/'audiveris.jar';runtime.write_bytes(b'engine and weights')
    renderer=tmp_path/'pdftoppm';renderer.write_bytes(b'renderer')
    return source,binary,runtime,renderer


def test_finite_recognition_keeps_page_identity_and_requires_independent_verification(tmp_path,monkeypatch):
    source,binary,runtime,renderer=inputs(tmp_path);calls=[]
    bundle=tmp_path/'engine';bundle.mkdir();runtime.rename(bundle/'audiveris.jar');runtime=bundle
    def run(args,**kwargs):
        calls.append(args)
        if args[0]==str(renderer):
            Path(str(args[-1])+'.png').write_bytes(b'image')
        else:
            folder=Path(args[args.index('-output')+1]);folder.mkdir(exist_ok=True)
            (folder/'page.musicxml').write_bytes(SCORE)
            (folder/'page.omr').write_bytes(b'editable recognition evidence')
        return SimpleNamespace(returncode=0,stdout='recognition log')
    monkeypatch.setattr('tools.musicxml_to_melo.optical_source.subprocess.run',run)
    receipt=recognize(source,tmp_path/'result',executable=binary,runtime_files=[runtime],renderer=renderer,pages=[2])
    assert receipt['dependencies'][3]['members'][0]['path']=='audiveris.jar'
    assert calls[0][calls[0].index('-f')+1]=='2'
    assert calls[0][calls[0].index('-l')+1]=='2'
    assert receipt['pages'][0]['page']==2
    assert receipt['pages'][0]['status']=='unverified-recognition'
    assert receipt['ready_for_analysis'] is False
    assert len(receipt['pages'][0]['candidates'])==1
    assert (tmp_path/'result/source.pdf').read_bytes()==source.read_bytes()
    assert json.loads((tmp_path/'result/recognition-receipt.json').read_text())==receipt
    assert (tmp_path/'result/page-2/recognition/page.omr').exists()


def test_failed_recognition_keeps_diagnostics_and_rejects_unbounded_selection(tmp_path,monkeypatch):
    source,binary,runtime,renderer=inputs(tmp_path)
    def run(args,**kwargs):
        if args[0]==str(renderer):
            Path(str(args[-1])+'.png').write_bytes(b'image')
            return SimpleNamespace(returncode=0,stdout='rendered')
        return SimpleNamespace(returncode=1,stdout='No regularly spaced lines found')
    monkeypatch.setattr('tools.musicxml_to_melo.optical_source.subprocess.run',run)
    for selection in ([],[0],[1,1]):
        with pytest.raises(ValueError,match='page'):
            recognize(source,tmp_path/'invalid',executable=binary,runtime_files=[runtime],renderer=renderer,pages=selection)
    receipt=recognize(source,tmp_path/'failed',executable=binary,runtime_files=[runtime],renderer=renderer,pages=[32])
    assert receipt['pages'][0]['status']=='recognition-failed'
    assert receipt['ready_for_analysis'] is False
    assert 'No regularly spaced' in (tmp_path/'failed/page-32/recognition.log').read_text()
    assert not receipt['pages'][0]['candidates']


def test_runtime_mutation_and_invalid_archive_cannot_look_verified(tmp_path,monkeypatch):
    source,binary,runtime,renderer=inputs(tmp_path)
    def run(args,**kwargs):
        if args[0]==str(renderer):
            Path(str(args[-1])+'.png').write_bytes(b'image')
        else:
            folder=Path(args[args.index('-output')+1]);(folder/'invalid.mxl').write_bytes(b'not a ZIP archive')
            runtime.write_bytes(b'changed engine')
        return SimpleNamespace(returncode=0,stdout='exported')
    monkeypatch.setattr('tools.musicxml_to_melo.optical_source.subprocess.run',run)
    with pytest.raises(ValueError,match='dependencies changed'):
        recognize(source,tmp_path/'stale',executable=binary,runtime_files=[runtime],renderer=renderer,pages=[1])
    receipt=json.loads((tmp_path/'stale/recognition-receipt.json').read_text())
    assert receipt['dependencies_unchanged'] is False
    assert receipt['pages'][0]['status']=='recognition-failed'
    assert receipt['pages'][0]['invalid_exports']
    assert receipt['ready_for_analysis'] is False


def test_image_pages_use_pinned_decoder_and_preserve_original_pixels(tmp_path,monkeypatch):
    from PIL import Image
    _,binary,runtime,_=inputs(tmp_path)
    source=tmp_path/'two-pages.tiff'
    Image.new('RGB',(100,120),'white').save(source,save_all=True,
        append_images=[Image.new('RGB',(100,120),'black')])
    original=source.read_bytes()
    def run(args,**kwargs):
        image=Image.open(args[-1]);assert image.getpixel((0,0))==(0,0,0)
        assert image.size==(400,480)
        return SimpleNamespace(returncode=1,stdout='No staff lines on the selected page')
    monkeypatch.setattr('tools.musicxml_to_melo.optical_source.subprocess.run',run)
    receipt=recognize(source,tmp_path/'image-result',executable=binary,runtime_files=[runtime],pages=[2],image_scale=4)
    assert (tmp_path/'image-result/source.tiff').read_bytes()==original
    assert receipt['pages'][0]['page']==2
    assert receipt['pages'][0]['decoder']['name']=='Pillow'
    assert receipt['pages'][0]['status']=='recognition-failed'
    assert receipt['ready_for_analysis'] is False
    assert receipt['dependencies_unchanged'] is True


def test_missing_image_page_keeps_failure_receipt_without_invoking_engine(tmp_path,monkeypatch):
    from PIL import Image
    _,binary,runtime,_=inputs(tmp_path)
    source=tmp_path/'one-page.png';Image.new('RGB',(100,120),'white').save(source)
    def forbidden(*args,**kwargs):
        raise AssertionError('an absent page must not reach the engine')
    monkeypatch.setattr('tools.musicxml_to_melo.optical_source.subprocess.run',forbidden)
    receipt=recognize(source,tmp_path/'absent',executable=binary,runtime_files=[runtime],pages=[2])
    assert receipt['pages'][0]['status']=='render-failed'
    assert 'page' in (tmp_path/'absent/page-2/render.log').read_text().lower()
