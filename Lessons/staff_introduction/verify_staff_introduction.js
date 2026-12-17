// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
// Browser checks of the rendered scene and synchronized audio clock. Uses installed Playwright and Chrome.
const fs=require('fs'),path=require('path'),{pathToFileURL}=require('url'),{chromium}=require('playwright');
const file=path.resolve(process.argv[2]||path.join(__dirname,'Staff_Introduction.html'));
const out=path.resolve(process.argv[3]||'/tmp/staff-introduction-check');fs.mkdirSync(out,{recursive:true});
const geometryOnly=process.argv.includes('--geometry-only');
const assert=(ok,msg)=>{if(!ok)throw Error(msg)};
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--mute-audio']});
 const page=await browser.newPage({viewport:{width:1440,height:960}}),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.goto(pathToFileURL(file).href);await page.waitForFunction(()=>window.STAFF_INTRO);
 const inspect=()=>page.evaluate(()=>{
  const visible=n=>getComputedStyle(n).visibility!=='hidden'&&getComputedStyle(n).display!=='none';
  const list=id=>[...document.querySelectorAll(id+' > g')].filter(visible);
  return {data:{...document.querySelector('#stage').dataset},clefs:document.querySelectorAll('#clef').length,
   shown:Object.fromEntries(['octaves','ratio-lines','tonic','pitch','meter','score','phone','tuning-indicator','slider'].map(id=>[id,visible(document.getElementById(id))])),
   dots:list('#scale-dots').map(n=>({label:n.dataset.label,transform:n.getAttribute('transform'),opacity:getComputedStyle(n).opacity})),
   notes:list('#score').map(n=>({label:n.dataset.label,transform:n.getAttribute('transform'),dim:n.classList.contains('dim'),active:n.classList.contains('active')})),
   phone:document.querySelector('#phone').innerHTML.replaceAll(' pressed',''),
   lines:document.querySelector('#ratio-lines').innerHTML,
   active:[...document.querySelectorAll('.cell.pressed')].map(n=>n.dataset.label),
   caption:document.querySelector('#caption').textContent,
   overflows:document.documentElement.scrollWidth>innerWidth,
   state:STAFF_INTRO.state()};
 });
 const steps=await page.evaluate(()=>STAFF_INTRO.steps.map((s,i)=>({i,key:s.key,seconds:s.seconds,cue:s.cue})));
 const keys=steps.map(s=>s.key);
 assert(keys.slice(11,14).join(',')==='staff.ratios,staff.near,staff.scale','ratio-line discussion must start at Step 12 immediately before the first scale');
 assert(keys.filter(k=>k==='staff.ratios').length===1&&keys.filter(k=>k==='staff.near').length===1,'ratio-line discussion must occur only once');
 assert(keys[keys.indexOf('staff.invariant')+1]==='staff.apprentice','later tuning section must not repeat the moved discussion');
 const controlMetrics=()=>{
   const bar=document.querySelector('.controls'),s=getComputedStyle(document.querySelector('#play')),r=bar.getBoundingClientRect(),stage=document.querySelector('#stage').getBoundingClientRect();
   return {order:[...bar.children].map(n=>n.id),font:s.fontFamily,background:s.backgroundColor,border:s.borderRadius,padding:s.padding,minHeight:s.minHeight,gap:getComputedStyle(bar).gap,below:r.top>=stage.bottom-1};
 };
 const reference=await browser.newPage({viewport:{width:1440,height:960}});
 await reference.goto(pathToFileURL(path.join(__dirname,'../crescent_clef_satb/Crescent_Clef_SATB.html')).href);
 const expected=await reference.evaluate(controlMetrics),actual=await page.evaluate(controlMetrics);
 assert(JSON.stringify(actual)===JSON.stringify(expected),'controls must match accepted animatics: '+JSON.stringify({actual,expected}));
 const appearance=()=>{
  const cell=document.querySelector('.cell.white'),button=cell.querySelector('polygon');
  button.style.transition='none';cell.classList.add('pressed');
  const b=getComputedStyle(button),t=getComputedStyle(cell.querySelector('text'));
  const result={fill:b.fill,stroke:b.stroke,width:b.strokeWidth,textFill:t.fill,textStroke:t.stroke};
  cell.classList.remove('pressed');button.style.removeProperty('transition');return result;
 };
 assert(JSON.stringify(await page.evaluate(appearance))===JSON.stringify(await reference.evaluate(appearance)),'pressed phone styling must match the accepted animatic');
 const expectedCursor=await reference.evaluate(()=>getComputedStyle(document.querySelector('#cursor')).stroke);
 assert(await page.evaluate(()=>getComputedStyle(document.querySelector('#playback-cursor')).stroke)===expectedCursor,'staff cursor color must match');
 await reference.close();
 const show=async(key,t=50)=>{const s=steps.find(s=>s.key===key);await page.evaluate(({i,t})=>STAFF_INTRO.show(i,t),{i:s.i,t});return inspect()};
 let q=await show('staff.clef',0);assert(q.clefs===1&&!Object.values(q.shown).some(Boolean)&&q.dots.length===0,'opening must show one clef and no other staff elements');
 await page.screenshot({path:path.join(out,'01-clef.png')});
 q=await show('staff.tips');assert(q.shown.octaves&&q.dots.length===0,'tips reveal only the two octave lines');
 const tipsX=await page.evaluate(()=>+document.querySelector('#octaves line').getAttribute('x1'));
 await show('staff.lower',0);assert(await page.evaluate(()=>+document.querySelector('#octaves line').getAttribute('x1'))<tipsX,'extend red lines left before the first scale dot is spoken');
 for(const [key,count]of[['staff.lower',1],['staff.upper',2],['staff.white',8]]){q=await show(key);assert(q.dots.length===count,key+' dot count');}
 for(const key of ['staff.lower','staff.upper']){const s=steps.find(s=>s.key===key);q=await show(key,s.cue-.01);const before=q.dots.length;q=await show(key,s.cue+.01);assert(q.dots.length===before+1,key+' reveal must follow measured speech cue');}
 q=await show('staff.tonic');assert(q.shown.tonic&&!q.shown.pitch,'tonic before pitch indicator');
 assert(await page.evaluate(()=>getComputedStyle(document.querySelector('#tonic')).opacity==='1'&&getComputedStyle(document.querySelector('#clef')).opacity==='0.2'&&getComputedStyle(document.querySelector('#tonic')).filter==='none'),'emphasis must dim other marks without adding a glow');
 q=await show('staff.pitch');assert(q.shown.pitch&&q.data.pitch==='C4'&&!q.shown.meter,'C4 before meter');
 q=await show('staff.time');assert(!q.shown['ratio-lines'],'ratio lines must wait for their introduction');
 for(const key of ['staff.ratios','staff.near']){q=await show(key);assert(q.shown['ratio-lines']&&!q.shown.score&&!q.shown.phone&&q.notes.length===0,'explain the visible ratio lines before adding staff notes or the phone');}
 await page.screenshot({path:path.join(out,'02-ratio-lines-before-notes.png')});
 q=await show('staff.scale',0);assert(q.shown['ratio-lines']&&q.notes.length===0,'ratio lines must already be visible before the first sung note appears');
 q=await show('staff.scale');assert(q.shown.phone&&q.notes.length===8,'full scale and phone');
 await page.evaluate(()=>document.fonts.ready);
 const header=await page.evaluate(()=>{
  const bounds=id=>document.querySelector(id).getBoundingClientRect();
  const clef=bounds('#clef'),dots=bounds('#scale-dots'),ring=bounds('#tonic'),pitch=bounds('#pitch'),tune=bounds('#tuning-indicator');
  return {left:dots.right<clef.left&&pitch.right<clef.left&&ring.right<clef.left,
   labels:[...document.querySelectorAll('.scale-label')].map(n=>n.textContent),
   height:document.querySelector('#tonic').getBBox().height*+document.querySelector('#tonic').dataset.scale,
   font:getComputedStyle(document.querySelector('#tuning-indicator')).fontFamily,
   tuningLeft:tune.left<clef.left&&tune.bottom<clef.top,
   lineLeft:+document.querySelector('#octaves line').getAttribute('x1'),dotX:document.querySelector('#scale-dots').getBBox().x,
   blue:getComputedStyle(document.querySelector('.cell.white polygon')).fill};
 });
 assert(header.left,'scale dots, both-side labels, tonic and pitch must be LEFT of the clef');
 assert(header.labels.join(',')==='Do₀,Re₀,Mi₀,Fa₀,So₀,La₀,Ti₀,Do₁','scale-dot labels must name each full note including its octave');
 assert(Math.abs(header.height-58.75)<.1,'tonic ring must match accepted Score presentation (235 cents)');
 assert(header.font.includes('Edwin')&&header.tuningLeft,'tuning indicator must use Edwin above the left header');
 assert(header.lineLeft<header.dotX,'red lines must extend behind the whole header');
 const meterBounds=await page.evaluate(()=>{
  const m=document.querySelector('#meter').getBoundingClientRect(),c=document.querySelector('#clef').getBoundingClientRect();
  return {inside:m.left>c.left+c.width*.35&&m.right<c.right&&m.top>c.top&&m.bottom<c.bottom,large:m.height>c.height*.45};
 });
 assert(meterBounds.inside&&meterBounds.large,'large time signature must nest inside the crescent curve');
 assert(await page.evaluate(()=>document.querySelector('#pitch').textContent)==='C4','pitch indicator must not have a colon');

 await page.screenshot({path:path.join(out,'02-c4.png')});
 const fixed=q.notes.map(n=>n.transform).join('|'),phone=q.phone;
 for(const [key,pitch]of[['staff.higher','C5'],['staff.new-key','A3']]){q=await show(key);assert(q.data.pitch===pitch,key+' pitch');assert(await page.locator('#pitch').textContent()===pitch,'transposed pitch indicator must not have a colon');assert(q.notes.map(n=>n.transform).join('|')===fixed,'transposition moved notes');assert(q.phone===phone,'transposition moved phone buttons');}
 await page.screenshot({path:path.join(out,'03-a3.png')});
 for(const key of ['staff.watch','staff.a']){const s=steps.find(s=>s.key===key),before=await show(key,s.cue-.01),after=await show(key,s.cue+.01);assert(before.data.pitch!==after.data.pitch,'pitch change must follow the measured spoken cue');}
 const lines=(await show('staff.slider')).lines;
 for(const key of ['staff.widen','staff.moving','staff.return']){const s=steps.find(s=>s.key===key);const a=await show(key,0),b=await show(key,s.seconds*.44),c=await show(key,s.seconds);assert(a.data.generator!==b.data.generator&&b.data.generator!==c.data.generator,key+' moves continuously');assert(a.lines===lines&&b.lines===lines&&c.lines===lines,'ratio-lines moved');assert(a.phone===phone&&b.phone===phone&&c.phone===phone,'phone changed under tuning');}
 q=await show('staff.seven');assert(Math.abs(+q.data.generator-1200*4/7)<1e-6,'7-edo endpoint');await page.screenshot({path:path.join(out,'04-seven.png')});
 q=await show('staff.pentatonic');assert(q.dots.length===8&&q.dots.every(n=>n.opacity==='1'),'pentatonic hides or dims scale dots');assert(q.notes.filter(n=>n.dim).map(n=>n.label).join(',')==='Fa₀,Ti₀','dim only Fa and Ti staff notes');await page.screenshot({path:path.join(out,'05-five.png')});
 const musicKeys=['staff.scale','staff.higher','staff.new-key','staff.seven','staff.pentatonic'];
 for(const key of musicKeys){const track=await page.evaluate(key=>STAFF_INTRO.facts.tracks[key],key),s=steps.find(s=>s.key===key);for(let j=0;j<track.indices.length;j++){q=await show(key,s.seconds+.3+(j+.5)*track.beat);assert(q.active.length===1&&q.notes.filter(n=>n.active).length===1,'one staff and phone highlight');assert(q.active[0]===q.notes.find(n=>n.active).label,'staff/phone highlights disagree');assert(await page.evaluate(()=>getComputedStyle(document.querySelector('#playback-cursor')).visibility==='visible'&&getComputedStyle(document.querySelector('#playback-cursor')).opacity==='0.55'&&getComputedStyle(document.querySelector('.note.active .head')).fill==='rgb(0, 0, 0)'),'playback uses the accepted red cursor and black noteheads');if(key==='staff.pentatonic')assert(!['Fa₀','Ti₀'].includes(q.active[0]),'pentatonic plays omitted note');if(key==='staff.scale'&&j===2){await page.waitForTimeout(150);await page.screenshot({path:path.join(out,'07-playing-mi.png')});}}}
 q=await show('staff.return');assert(+q.data.generator===700&&q.notes.every(n=>!n.dim)&&q.shown.phone,'final restore');await page.screenshot({path:path.join(out,'06-return.png')});
 // Every state fits the stage; tuning-label ink must never be clipped at its left edge.
 for(const s of steps){q=await show(s.key);assert(!q.overflows,'horizontal page overflow');assert(!q.caption.includes('['),'stage direction in caption');}
 assert(await page.evaluate(()=>[...document.querySelectorAll('.slider-name')].every(n=>n.getBBox().x>=0)),'slider label clipped');
 for(const size of [{width:390,height:844},{width:844,height:390}]){await page.setViewportSize(size);q=await show('staff.pentatonic');assert(!q.overflows,'mobile horizontal overflow');await page.waitForTimeout(150);await page.screenshot({path:path.join(out,`phone-${size.width}.png`),fullPage:true});}
 if(!geometryOnly){
  await page.setViewportSize({width:1440,height:960});await show('staff.clef',0);await page.click('#play');await page.waitForTimeout(700);q=await inspect();assert(q.state.playing&&q.state.elapsed>.2,'Play must start narration');
  await page.click('#play');const paused=(await inspect()).state.elapsed;await page.waitForTimeout(350);assert(Math.abs((await inspect()).state.elapsed-paused)<.02,'Pause advances');
  // Exercise actual music from its narration's ended event.
  for(const key of musicKeys){await show(key,0);await page.click('#play');await page.waitForFunction(()=>STAFF_INTRO.voice.readyState>=2);await page.evaluate(()=>STAFF_INTRO.voice.currentTime=STAFF_INTRO.voice.duration-.12);await page.waitForFunction(()=>STAFF_INTRO.state().phase==='music');await page.waitForTimeout(200);q=await inspect();assert(q.active.length===1,'playing music has no synchronized highlight');await page.evaluate(()=>STAFF_INTRO.music.currentTime=STAFF_INTRO.music.duration-.12);await page.waitForFunction(()=>['tail','voice'].includes(STAFF_INTRO.state().phase));await page.evaluate(()=>STAFF_INTRO.pause());}
 }
 if(process.argv.includes('--full')&&!geometryOnly){
  await page.reload();await page.waitForFunction(()=>window.STAFF_INTRO);const started=Date.now();await page.click('#play');
  const expectedSeconds=await page.evaluate(()=>STAFF_INTRO.steps.reduce((sum,s)=>sum+s.seconds+(STAFF_INTRO.facts.tracks[s.key]?.seconds||0)+.6,0));
  await page.waitForFunction(()=>STAFF_INTRO.state().index===STAFF_INTRO.steps.length-1&&!STAFF_INTRO.state().playing&&STAFF_INTRO.heard.filter(x=>x.kind==='voice').length===STAFF_INTRO.steps.length,null,{timeout:(expectedSeconds+30)*1000});
  const receipt=await page.evaluate(()=>({heard:STAFF_INTRO.heard,generator:+document.querySelector('#stage').dataset.generator,expected:STAFF_INTRO.steps.flatMap(s=>[{key:s.key,kind:'voice'},...(STAFF_INTRO.facts.tracks[s.key]?[{key:s.key,kind:'music'}]:[])])}));
  assert(JSON.stringify(receipt.heard.map(({key,kind})=>({key,kind})))===JSON.stringify(receipt.expected),'uninterrupted playback changed the narration/music sequence');
  assert(receipt.generator===700,'uninterrupted playback did not restore 12-edo');
  await page.waitForFunction(()=>!document.querySelector('#proceed').disabled);
  receipt.actualSeconds=(Date.now()-started)/1000;receipt.expectedSeconds=expectedSeconds;
  assert(Math.abs(receipt.actualSeconds-expectedSeconds)<12,'uninterrupted playback duration differs from the assembled timeline');
  fs.writeFileSync(path.join(out,'uninterrupted-playback.json'),JSON.stringify(receipt,null,2));
 }
 assert(errors.length===0,'browser errors: '+errors.join('; '));
 fs.writeFileSync(path.join(out,'browser-receipt.json'),JSON.stringify({pass:true,geometryOnly,steps:steps.length,musicalExamples:5,errors},null,2));
 await browser.close();console.log(`PASS: ${steps.length} visual states; transposition invariance; continuous retuning; five synchronized examples; three screen sizes${geometryOnly?'; geometry-only pass':'; live audio controls'}`);
})().catch(e=>{console.error(e);process.exit(1)});
