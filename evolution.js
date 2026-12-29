const $=id=>document.getElementById(id), svg=d3.select('svg'), proj=d3.geoAlbersUsa().scale(1260).translate([487,305]), path=d3.geoPath(proj);
const colors={D:'#2264af',R:'#c03934',O:'#8490a1',S:'#8051a2'}, fmt=d3.format(','), pct=d3.format('.1%');
const modes={
 votes:'Where each party gets its votes',half:'Where half the votes come from',center:'The political center of gravity',
 mayors:'Big-city mayors',south:'The changing South',swing:'Swing counties',isolation:'Landslide counties',
 metro:'The metro divide',college:'The college divide',income:'The income divide',region:'Regional realignment',
 split:'Split tickets in the Senate',ev:'Electoral vote redistribution',tri:'State government trifectas',leg:'State legislative control',gov:'Governors',battle:'Battleground states'
};
// July snapshots. Population in thousands, fixed at the 2020 Census for comparison.
const cities=[
 ['New York City',-74,40.71,8804,'DDDDRDDRDDRODD','Van_Wyck Gaynor Hylan Walker La_Guardia O’Dwyer Wagner Lindsay Koch Dinkins Giuliani Bloomberg de_Blasio Adams'],
 ['Los Angeles',-118.24,34.05,3899,'RRDDRRRDDDRDDD','Eaton Alexander Snyder Porter Bowron Bowron Poulson Yorty Bradley Bradley Riordan Villaraigosa Garcetti Bass'],
 ['Chicago',-87.63,41.88,2746,'DRRRDDDDDDDDDD','Harrison Busse Thompson Thompson Kelly Kennelly Richard_J._Daley Richard_J._Daley Byrne Daley Daley Daley Lightfoot Johnson'],
 ['Houston',-95.37,29.76,2305,'UUUDDDDRRDDDDD','Brashear Rice Amerman Monteith Holcombe Holcombe Cutrer Welch McConn Whitmire Brown Parker Turner Whitmire'],
 ['Philadelphia',-75.16,39.95,1604,'RRRRRRDDDDDDDD','Ashbridge Reyburn Moore Mackey Lamberton Samuel Dilworth Tate Green Goode Street Nutter Kenney Parker'],
 ['San Diego',-117.16,32.72,1387,'DRRRRODDRDRRRD','Capps Conard Wilde Clark Benbough Knox Dail Curran Wilson O’Connor Golding Sanders Faulconer Gloria'],
 ['Detroit',-83.05,42.33,639,'DRRRRRRDDDDDDD','Maybury Breitmeyer Couzens Bowles Jeffries Cobo Miriani Gribbs Young Young Archer Bing Duggan Duggan'],
 ['Denver',-104.99,39.74,716,'DUUDDRRUUDDDDD','Johnson Speer Bailey Stapleton Stapleton Newton Batterton McNichols McNichols Peña Webb Hickenlooper Hancock Johnston'],
 ['Boston',-71.06,42.36,676,'RDDDDDDDDDDDDD','Hart Fitzgerald Peters Curley Tobin Hynes Collins White White Flynn Menino Menino Walsh Wu'],
 ['Baltimore',-76.61,39.29,586,'DDRRDDDDDDDDDD','Hayes Mahool Broening Broening Jackson D’Alesandro_Jr. Grady D’Alesandro_III Schaefer Schmoke O’Malley Rawlings-Blake Young Scott'],
 ['Atlanta',-84.39,33.75,499,'DDDDDDDDDDDDDD','Woodward Maddox Key Ragsdale Hartsfield Hartsfield Hartsfield Massell Jackson Jackson Campbell Reed Bottoms Dickens'],
 ['San Francisco',-122.42,37.77,874,'DORRRRRDDDDDDD','Phelan McCarthy Rolph Rolph Rossi Robinson Christopher Alioto Feinstein Agnos Brown Newsom Breed Breed']
];
const params=new URLSearchParams(location.search), mode=$('mode'),group=$('group'),minimum=$('minimum'),slider=$('slider');
for(const [id,title] of Object.entries(modes))mode.add(new Option(title,id));
mode.value=Object.hasOwn(modes,params.get('map'))?params.get('map'):'votes';
let states,counties,historyData,leg,metro,frames,timer,selected,layer;
const party=(r,d)=>r===d?'O':r>d?'R':'D';
const sum=(rows,key)=>d3.sum(rows,a=>a[key]);
function features(t,key){
 return topojson.feature(t,t.objects[key]).features.map(f=>{
 const g=f.geometry;
 for(const rings of g.type==='Polygon'?[g.coordinates]:g.coordinates)
 rings.forEach((r,i)=>{if((d3.polygonArea(r)<0)===(i===0))r.reverse()});
 return {...f.properties,xy:path.centroid(f),shape:path(f),ll:d3.geoCentroid(f)}
 }).filter(a=>a.xy.every(Number.isFinite))
}
async function init(){
 const load=k=>d3.json('data/'+k+'.json');
 const [geo,res,h,l]=await Promise.all(['geo','results','evolution','legislatures'].map(load));
 historyData=h;leg=l;states=features(geo,'states');
 const data=Object.assign({},...await Promise.all(Object.keys(res.states).map(k=>load('cty/'+k))));
 metro=new Set(Object.values(res.metros).filter(m=>m.t==='metro').flatMap(m=>m.c));
 counties=features(geo,'counties').filter(c=>data[c.i]).map(c=>({...c,...data[c.i],i:c.i,iIncome:data[c.i].i,a:res.states[c.i.slice(0,2)].po}));
 svg.append('g').selectAll('path').data(states).join('path').attr('d',d=>d.shape).attr('fill','#e9edf1').attr('stroke','white');
 layer=svg.append('g');
 configure(true);
}
const filters={
 votes:['Both parties','Democratic','Republican'],half:['Democratic','Republican','Both parties'],
 metro:['Metro counties','Nonmetro counties'],college:['35% or more','Below 35%'],income:['$80k or more','Below $80k'],
 region:['Rust Belt','New England','West','Sun Belt']
};
function configure(first=false){
 group.replaceChildren(...(filters[mode.value]||[]).map(x=>new Option(x,x)));
 group.hidden=!group.length;
 if(first){group.selectedIndex=Math.min(group.length-1,Math.max(0,+params.get('filter')||0));minimum.value=params.get('min')||0}
 rebuild(first);
}
function rebuild(first=false){
 stop();selected=null;layer.selectAll('*').remove();
 const m=mode.value,control=['tri','leg','gov'].includes(m),state=control||['ev','split','battle'].includes(m);
 minimum.hidden=state||m==='center';
 $('rewind').hidden=m!=='mayors';
 const years=m==='mayors'?[...d3.range(1900,2021,10),2024]:control?d3.range(1939,2025):d3.range(m==='split'?1916:1900,2025,4);
 frames=years.map((y,j)=>{
 let rows=[],label='',note='',weight='unit';
 function push(c,p,size,text,extra={}){
 rows.push({id:c.i,name:c.n,xy:c.xy,p,size,text,unit:1,...extra})
 }
 if(m==='mayors'){
 for(const [name,x,z,pop,ps,names] of cities){
 if(pop*1000<+minimum.value)continue;
 const affiliation={D:'Democratic',R:'Republican',O:'Independent / other',U:'Unverified'}[ps[j]];
 push({i:name,n:name,xy:proj([x,z])},ps[j]==='U'?'O':ps[j],pop,names.split(' ')[j].replaceAll('_',' ')+' · '+affiliation+' · '+fmt(pop*1000)+' residents')
 }
 const unknown=rows.filter(r=>r.text.includes('Unverified')).length;
 label='Democratic '+rows.filter(r=>r.p==='D').length+' · Republican '+rows.filter(r=>r.p==='R').length+' · Other '+(rows.filter(r=>r.p==='O').length-unknown)+' · Unverified '+unknown;
 note='July snapshots of 12 selected cities. Circle area reflects 2020 Census population, rounded to thousands. Color indicates the mayor’s affiliation, including in nonpartisan elections. Gray groups independents, other parties and unverified affiliations. Select a city for details.';
 }else if(state){
 for(const s of states){
 if(control){
 const v=leg.st[s.a],k=y-leg.y0;if(!v)continue;
 const parts=(m==='gov'?['g']:m==='tri'?['g','s','h']:['s','h']).map(key=>v[key][k]);
 if(parts.some(x=>!x||x==='T'||x==='-'))continue;
 const p=parts.every(x=>x==='D')?'D':parts.every(x=>x==='R')?'R':'O';
 push(s,p,0,parts.join(' / '),{shape:s.shape});
 note='State records in '+(m==='tri'?'governor, upper, lower chamber':m==='leg'?'upper, lower chamber':'governor')+' order. Gray marks divided, nonpartisan or other control.';
 }else{
 const [ev,v,sen]=historyData[y][s.a]||[];if(!v)continue;
 const [r,d]=v,p=party(r,d),gap=Math.abs(r-d)/(r+d);
 if(m==='battle'&&gap>=.05)continue;
 if(m==='split'&&(!['R','D'].includes(sen)||p==='O'))continue;
 push(s,m==='split'&&p!==sen?'S':p,m==='ev'?ev:0,m==='split'?'President '+p+' · Senate '+sen:ev+' electors · '+p+' +'+pct(gap),{shape:m==='ev'?null:s.shape,ev});
 }
 }
 if(m==='ev'){weight='ev';note='Circle area shows allocated electors. Color assigns the whole state to its two-party leader for comparison, including Maine and Nebraska.'}
 if(m==='split'){label=rows.filter(r=>r.p==='S').length+' split results in '+rows.length+' states';note='Purple marks different parties leading for president and winning the regular Senate race. Only states with a Democratic or Republican Senate winner are included. Results cannot identify individual split-ticket voters.'}
 if(m==='battle')note='States within five percentage points in the two-party presidential vote.';
 }else{
 const regions=['IL IN MI OH PA WI','CT ME MA NH RI VT','AZ CA CO ID MT NV NM OR UT WA WY','AL AZ AR CA FL GA LA MS NV NM NC OK SC TN TX'];
 const g=group.selectedIndex;
 for(const c of counties){
 const v=c.h?.[y];if(!v)continue;
 const [r,d]=v,t=r+d;if(!t)continue;
 const pop=c.p?.[y===2024?24:Math.floor((y-1790)/10)]||0;
 if(!minimum.hidden&&pop<+minimum.value)continue;
 const gap=Math.abs(r-d)/t;
 if(m==='south'&&!'AL AR FL GA LA MS NC SC TN TX VA'.split(' ').includes(c.a))continue;
 if(m==='region'&&!regions[g].split(' ').includes(c.a))continue;
 if(m==='swing'&&gap>=.05||m==='isolation'&&gap<.30)continue;
 if(m==='metro'&&metro.has(c.i)!==(g===0))continue;
 if(m==='college'&&(!d3.sum(c.e||[])||(d3.sum(c.e.slice(-2))/d3.sum(c.e)>=.35)!==(g===0)))continue;
 if(m==='income'&&(!c.iIncome||(c.iIncome>=80000)!==(g===0)))continue;
 const focus=['votes','half'].includes(m)?group.value:'Both parties';
 const size=focus==='Democratic'?d:focus==='Republican'?r:t;
 if(size)push(c,focus==='Democratic'?'D':focus==='Republican'?'R':party(r,d),size,'D '+fmt(d)+' · R '+fmt(r),{name:c.n+', '+c.a,r,d,ll:c.ll});
 }
 rows.sort((a,b)=>b.size-a.size);
 if(m==='half'){
 let running=0,goal=sum(rows,'size')/2;
 rows=rows.filter(a=>{const keep=running<goal;running+=a.size;return keep});
 note='Fewest mapped counties reaching half of the selected vote. Bars show the number of counties relative to the busiest year, grouped by circle color.';
 }
 if(m==='center'){
 const base=rows.filter(a=>!['AK','HI'].includes(a.name.slice(-2)));
 rows=['D','R'].map(p=>{
 const key=p.toLowerCase(),total=sum(base,key);
 const point=[0,1].map(i=>d3.sum(base,a=>a.ll[i]*a[key])/total);
 return {id:p,name:p==='D'?'Democratic':'Republican',p,xy:proj(point),size:1,unit:1,text:point.map(n=>n.toFixed(2)+'°').join(', '),total}
 });
 note='Mean longitude and latitude of county centroids weighted by party votes in the contiguous states and D.C. Lines trace earlier elections. Bars show vote shares.';
 label=rows.map(a=>a.p+' '+a.text).join('   ·   ');weight='total';
 }else{
 note+=({swing:'Counties within five points.',isolation:'Counties with a margin of at least 30 points.',metro:'Uses fixed 2023 metropolitan boundaries.',college:'Grouped by 2020–24 ACS share of adults 25+ with at least a bachelor’s degree.',income:'Grouped by 2020–24 ACS median household income.',south:'Eleven former Confederate states.',region:regions[g]}[m]||'');
 note+=' Circle area shows selected votes. With both parties, color shows the local two-party leader.';
 if(!['half','swing','isolation'].includes(m))weight='votes';
 label=fmt(rows.length)+' counties · D '+fmt(sum(rows,'d'))+' · R '+fmt(sum(rows,'r'));
 }
 }
 const totals=weight==='votes'?[sum(rows,'d'),sum(rows,'r'),0,0]:Object.keys(colors).map(p=>sum(rows.filter(a=>a.p===p),weight));
 if(!label)label='D '+totals[0]+' · R '+totals[1]+(totals[2]?' · Other / divided '+totals[2]:'')+(weight==='ev'?' electors':'');
 return {y,rows,label,note,totals,weight}
 });
 finish(first);
}
function finish(first){
 slider.max=frames.length-1;
 const pos=frames.findIndex(f=>f.y===(first?+params.get('year'):+$('year').textContent));
 slider.value=pos<0?slider.max:pos;
 $('headline').textContent=modes[mode.value];
 $('start').textContent=frames[0].y;$('end').textContent=frames.at(-1).y;
 const max=d3.max(frames,f=>d3.sum(f.totals))||1;
 $('bars').replaceChildren(...frames.map((f,i)=>{
 const b=document.createElement('button');b.title=f.y+' · '+f.label;b.ariaLabel=b.title;
 let n=0;const stops=f.totals.map((v,k)=>{
 const start=n;n+=100*v/max;
 return Object.values(colors)[k]+' '+start+'% '+n+'%';
 });
 b.style.background='linear-gradient(to top,'+stops.join(',')+',#e4e9ed '+n+'%)';
 b.onclick=()=>seek(i);return b
 }));
 for(const id of ['play','save','gif','video'])$(id).disabled=false;draw();
}
function draw(){
 const i=+slider.value,f=frames[i],m=mode.value;
 $('year').textContent=f.y;$('metric').textContent=f.label;$('note').textContent=f.note;
 slider.setAttribute('aria-valuetext',f.y);
 Array.from($('bars').children).forEach((b,k)=>b.classList.toggle('active',k===i));
 const shapes=['leg','tri','gov','split','battle'].includes(m);
 layer.selectAll('polyline').remove();
 if(m==='center')for(const k of [0,1])layer.insert('polyline',':first-child').attr('points',frames.slice(0,i+1).map(a=>a.rows[k].xy.join(',')).join(' ')).attr('fill','none').attr('stroke',Object.values(colors)[k]).attr('stroke-width',2);
 const nodes=layer.selectAll('.mark').data(f.rows,d=>d.id).join(shapes?'path':'circle').attr('class','mark')
 .attr('fill',d=>colors[d.p]).attr('stroke','white').attr('stroke-width',shapes?1:.5).attr('fill-opacity',shapes?1:.83)
 .on('pointermove',(e,d)=>{
 const t=$('tip');t.hidden=false;t.textContent=d.name+' · '+d.text;
 t.style.left=Math.min(innerWidth-t.offsetWidth-8,e.clientX+12)+'px';t.style.top=Math.max(4,e.clientY-t.offsetHeight-12)+'px'
 }).on('pointerleave',()=>$('tip').hidden=true).on('click',(e,d)=>{stop();selected=d.id;detail()});
 if(shapes)nodes.attr('d',d=>d.shape).attr('tabindex',0).on('keydown',(e,d)=>{if(e.key==='Enter'){selected=d.id;detail()}});
 else nodes.attr('cx',d=>d.xy[0]).attr('cy',d=>d.xy[1]).attr('r',d=>m==='center'?7:Math.sqrt(d.size)*(m==='mayors'?.255:m==='ev'?3.4:.015));
 layer.selectAll('text').data(m==='mayors'||m==='ev'?f.rows:[],d=>d.id).join('text')
 .attr('x',d=>d.xy[0]+({'New York City':70,Philadelphia:54,Baltimore:38}[d.id]||0)).attr('y',d=>d.xy[1]+(m==='mayors'?({'New York City':-2,Philadelphia:11,Baltimore:17}[d.id]||18):4))
 .attr('text-anchor','middle').attr('font-size',m==='ev'?11:12).attr('font-weight',700).attr('pointer-events','none')
 .attr('fill','#14233a').attr('stroke','white').attr('stroke-width',2.5).attr('paint-order','stroke').text(d=>m==='ev'?d.size:d.name);
 $('legend').innerHTML='<b style="color:#2264af">● Democratic</b> &nbsp; <b style="color:#c03934">● Republican</b> '+(m==='mayors'?' · Gray = other or unverified':m==='split'?' · 🟣 Split':' · Gray = other / divided')+' · Bars show '+({ev:'electors',votes:'two-party votes',total:'two-party votes',unit:shapes?'states':m==='mayors'?'cities':'counties'})[f.weight];
 detail();
 history.replaceState(null,'','?'+new URLSearchParams({map:m,year:f.y,filter:group.selectedIndex,min:minimum.value}));
}
function detail(){
 const el=$('detail');el.replaceChildren();
 if(!selected){el.textContent='Select a place to see its history.';return}
 const rows=frames.map(f=>[f.y,f.rows.find(a=>a.id===selected)]).filter(a=>a[1]);
 const name=rows[0][1].name;
 const a=document.createElement('a');a.textContent=name;
 if(mode.value==='mayors')a.href='https://en.wikipedia.org/wiki/List_of_mayors_of_'+name.replaceAll(' ','_');
 else if(/^\d{5}$/.test(selected))a.href='./#/county/'+selected;
 el.append(a,' · ',rows.map(([y,d])=>y+' '+d.text).join('  /  '));
}
function stop(){clearInterval(timer);timer=null;$('play').textContent='▶ Play';$('tip').hidden=true}
function seek(i){stop();slider.value=i;draw()}
function start(){
 stop();if(slider.value===slider.max)seek(0);
 $('play').textContent='Ⅱ Pause';
 timer=setInterval(()=>{slider.stepUp();draw();if(slider.value===slider.max)stop()},+$('speed').value)
}
$('rewind').onclick=()=>seek(0);
mode.onchange=()=>configure();group.onchange=minimum.onchange=()=>rebuild();
slider.oninput=()=>seek(slider.value);$('play').onclick=()=>timer?stop():start();$('speed').onchange=()=>{if(timer)start()};
$('full').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.querySelector('main').requestFullscreen();
$('share').onclick=async()=>{stop();try{await navigator.clipboard.writeText(location.href);$('share').textContent='Copied';setTimeout(()=>$('share').textContent='Copy link',1600)}catch{prompt('Copy link',location.href)}};
async function snapshot(scale=2){
 stop();const img=new Image(),copy=svg.node().cloneNode(true);copy.setAttribute('width',975);copy.setAttribute('height',610);
 img.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(new XMLSerializer().serializeToString(copy));await img.decode();
 const c=document.createElement('canvas');c.width=1024*scale;c.height=776*scale;const ctx=c.getContext('2d');ctx.scale(scale,scale);ctx.fillStyle='white';ctx.fillRect(0,0,1024,776);ctx.fillStyle='#152139';ctx.font='bold 34px system-ui';ctx.fillText($('headline').textContent+' · '+$('year').textContent,25,48);
 ctx.font='18px system-ui';ctx.fillText($('metric').textContent,25,85);ctx.drawImage(img,25,100);ctx.fillText([group.hidden?'':group.value,$('legend').textContent].join('  '),25,744,970);
 return c;
}
$('save').onclick=async()=>{
 const c=await snapshot();
 const a=document.createElement('a');a.href=c.toDataURL();a.download=mode.value+'-'+$('year').textContent+'.png';a.click()
};
init().catch(e=>{console.error(e);$('headline').textContent='Map data unavailable. Reload to retry.'});
async function exportTimeline(button){
 stop();
 const original=slider.value,title=button.textContent,delay=+$('speed').value;
 const controls=document.querySelectorAll('main button,main select,main input');
 controls.forEach(el=>el.disabled=true);
 let recorder,stream;
 try{
 const gif=button.id==='gif',encoder=gif?await import('https://cdn.jsdelivr.net/npm/gifenc@1.0.3/dist/gifenc.esm.js'):null;
 const animation=encoder?.GIFEncoder(),chunks=[];
 const video=document.createElement('canvas');video.width=1024;video.height=776;
 const ctx=video.getContext('2d');
 let ext='gif',done;
 if(!gif){
 ext=MediaRecorder.isTypeSupported('video/mp4')?'mp4':'webm';
 stream=video.captureStream(10);
 recorder=new MediaRecorder(stream,{mimeType:'video/'+ext});
 done=new Promise(resolve=>recorder.onstop=resolve);
 recorder.ondataavailable=e=>chunks.push(e.data);
 recorder.start();
 }
 for(let i=0;i<frames.length;i++){
 button.textContent=(i+1)+' / '+frames.length;
 seek(i);
 const c=await snapshot(1);
 ctx.drawImage(c,0,0);
 if(gif){
 const pixels=ctx.getImageData(0,0,1024,776).data;
 const palette=encoder.quantize(pixels,128);
 animation.writeFrame(encoder.applyPalette(pixels,palette),1024,776,{palette,delay});
 }else await new Promise(resolve=>setTimeout(resolve,delay));
 }
 if(gif){animation.finish();chunks.push(animation.bytes())}
 else{recorder.stop();await done}
 const link=document.createElement('a');
 link.download=mode.value+'.'+ext;link.href=URL.createObjectURL(new Blob(chunks,{type:gif?'image/gif':'video/'+ext}));
 link.click();setTimeout(()=>URL.revokeObjectURL(link.href),60000);
 }catch(e){console.error(e);alert('Export unavailable in this browser. Try PNG.')}
 finally{
 stream?.getTracks().forEach(t=>t.stop());seek(original);button.textContent=title;controls.forEach(el=>el.disabled=false)
 }
}
$('gif').onclick=$('video').onclick=e=>exportTimeline(e.currentTarget);
