const $=id=>document.getElementById(id), svg=d3.select('svg'), proj=d3.geoAlbersUsa().scale(1260).translate([487,305]), path=d3.geoPath(proj);
const colors={D:'#2264af',R:'#c03934',O:'#8490a1',S:'#8051a2'}, fmt=d3.format(','), pct=d3.format('.1%');
const modes={
 votes:'Where each party gets its votes',half:'Where half the votes come from',center:'The political center of gravity',
 mayors:'Big-city mayors · Top 10',south:'The changing South',swing:'Swing counties',isolation:'Landslide counties',
 metro:'The metro divide',college:'The college divide',income:'The income divide',region:'Regional realignment',
 split:'Split tickets in the Senate',ev:'Electoral vote redistribution',tri:'State government trifectas',leg:'State legislative control',gov:'Governors',battle:'Battleground states'
};
// City proper, ranked by population. Each July officeholder is paired with the census or estimate for that year.
const locations={
 "Baltimore": [
  -76.61,
  39.29
 ],
 "Boston": [
  -71.06,
  42.36
 ],
 "Buffalo": [
  -78.88,
  42.89
 ],
 "Chicago": [
  -87.63,
  41.88
 ],
 "Cincinnati": [
  -84.51,
  39.1
 ],
 "Cleveland": [
  -81.69,
  41.5
 ],
 "Dallas": [
  -96.8,
  32.78
 ],
 "Detroit": [
  -83.05,
  42.33
 ],
 "Houston": [
  -95.37,
  29.76
 ],
 "Jacksonville": [
  -81.66,
  30.33
 ],
 "Los Angeles": [
  -118.24,
  34.05
 ],
 "New York City": [
  -74,
  40.71
 ],
 "Philadelphia": [
  -75.16,
  39.95
 ],
 "Phoenix": [
  -112.07,
  33.45
 ],
 "Pittsburgh": [
  -79.99,
  40.44
 ],
 "San Antonio": [
  -98.49,
  29.42
 ],
 "San Diego": [
  -117.16,
  32.72
 ],
 "San Francisco": [
  -122.42,
  37.77
 ],
 "San Jose": [
  -121.89,
  37.34
 ],
 "St. Louis": [
  -90.2,
  38.63
 ],
 "Washington": [
  -77.04,
  38.91
 ]
};
const rankings={
 1900: [["New York City", 3437202, "D", "Van Wyck"], ["Chicago", 1698575, "D", "Harrison"], ["Philadelphia", 1293697, "R", "Ashbridge"], ["St. Louis", 575238, "R", "Ziegenhein"], ["Boston", 560892, "R", "Hart"], ["Baltimore", 508957, "D", "Hayes"], ["Cleveland", 381768, "D", "Farley"], ["Buffalo", 352387, "D", "Diehl"], ["San Francisco", 342782, "D", "Phelan"], ["Cincinnati", 325902, "R", "Fleischmann"]],
 1910: [["New York City", 4766883, "D", "Gaynor"], ["Chicago", 2185283, "R", "Busse"], ["Philadelphia", 1549008, "R", "Reyburn"], ["St. Louis", 687029, "R", "Kreismann"], ["Boston", 670585, "D", "Fitzgerald"], ["Cleveland", 560663, "R", "Baehr"], ["Baltimore", 558485, "D", "Mahool"], ["Pittsburgh", 533905, "R", "Magee"], ["Detroit", 465766, "R", "Breitmeyer"], ["Buffalo", 423715, "D", "Fuhrmann"]],
 1920: [["New York City", 5620048, "D", "Hylan"], ["Chicago", 2701705, "R", "Thompson"], ["Philadelphia", 1823779, "R", "Moore"], ["Detroit", 993078, "R", "Couzens"], ["Cleveland", 796841, "R", "Fitzgerald"], ["St. Louis", 772897, "R", "Kiel"], ["Boston", 748060, "D", "Peters"], ["Baltimore", 733826, "R", "Broening"], ["Pittsburgh", 588343, "R", "Babcock"], ["Los Angeles", 576673, "D", "Snyder"]],
 1930: [["New York City", 6930446, "D", "Walker"], ["Chicago", 3376438, "R", "Thompson"], ["Philadelphia", 1950961, "R", "Mackey"], ["Detroit", 1568662, "R", "Bowles"], ["Los Angeles", 1238048, "D", "Porter"], ["Cleveland", 900429, "R", "Morgan"], ["St. Louis", 821960, "R", "Miller"], ["Baltimore", 804874, "R", "Broening"], ["Boston", 781188, "D", "Curley"], ["Pittsburgh", 669817, "R", "Kline"]],
 1940: [["New York City", 7454995, "R", "La Guardia"], ["Chicago", 3396808, "D", "Kelly"], ["Philadelphia", 1931334, "R", "Lamberton"], ["Detroit", 1623452, "R", "Jeffries"], ["Los Angeles", 1504277, "R", "Bowron"], ["Cleveland", 878336, "R", "Burton"], ["Baltimore", 859100, "D", "Jackson"], ["St. Louis", 816048, "D", "Dickmann"], ["Boston", 770816, "D", "Tobin"], ["Pittsburgh", 671659, "D", "Scully"]],
 1950: [["New York City", 7891957, "D", "O’Dwyer"], ["Chicago", 3620962, "D", "Kennelly"], ["Philadelphia", 2071605, "R", "Samuel"], ["Los Angeles", 1970358, "R", "Bowron"], ["Detroit", 1849568, "R", "Cobo"], ["Baltimore", 949708, "D", "D’Alesandro Jr."], ["Cleveland", 914808, "D", "Burke"], ["St. Louis", 856796, "D", "Darst"], ["Washington", 802178, "R", "Young (commissioner)"], ["Boston", 801444, "D", "Hynes"]],
 1960: [["New York City", 7781984, "D", "Wagner"], ["Chicago", 3550404, "D", "Richard J. Daley"], ["Los Angeles", 2479015, "R", "Poulson"], ["Philadelphia", 2002512, "D", "Dilworth"], ["Detroit", 1670144, "R", "Miriani"], ["Baltimore", 939024, "D", "Grady"], ["Houston", 938219, "D", "Cutrer"], ["Cleveland", 876050, "D", "Celebrezze"], ["Washington", 763956, "R", "McLaughlin (commissioner)"], ["St. Louis", 750026, "D", "Tucker"]],
 1970: [["New York City", 7894862, "R", "Lindsay"], ["Chicago", 3366957, "D", "Richard J. Daley"], ["Los Angeles", 2816061, "D", "Yorty"], ["Philadelphia", 1948609, "D", "Tate"], ["Detroit", 1511482, "D", "Gribbs"], ["Houston", 1232802, "R", "Welch"], ["Baltimore", 905759, "D", "D’Alesandro III"], ["Dallas", 844401, "U", "Jonsson"], ["Washington", 756510, "D", "Washington (mayor-commissioner)"], ["Cleveland", 750903, "D", "Stokes"]],
 1980: [["New York City", 7071639, "D", "Koch"], ["Chicago", 3005072, "D", "Byrne"], ["Los Angeles", 2966850, "D", "Bradley"], ["Philadelphia", 1688210, "D", "Green"], ["Houston", 1595138, "R", "McConn"], ["Detroit", 1203339, "D", "Young"], ["Dallas", 904078, "U", "Folsom"], ["San Diego", 875538, "R", "Wilson"], ["Phoenix", 789704, "R", "Hance"], ["Baltimore", 786775, "D", "Schaefer"]],
 1990: [["New York City", 7322564, "D", "Dinkins"], ["Los Angeles", 3485398, "D", "Bradley"], ["Chicago", 2783726, "D", "Daley"], ["Houston", 1630553, "D", "Whitmire"], ["Philadelphia", 1585577, "D", "Goode"], ["San Diego", 1110549, "D", "O’Connor"], ["Detroit", 1027974, "D", "Young"], ["Dallas", 1006877, "U", "Strauss"], ["Phoenix", 983403, "D", "Johnson"], ["San Antonio", 935933, "U", "Cockrell"]],
 2000: [["New York City", 8009185, "R", "Giuliani"], ["Los Angeles", 3694257, "R", "Riordan"], ["Chicago", 2895966, "D", "Daley"], ["Houston", 1973648, "D", "Brown"], ["Philadelphia", 1517562, "D", "Street"], ["Phoenix", 1323107, "R", "Rimsza"], ["San Diego", 1222920, "R", "Golding"], ["Dallas", 1187742, "D", "Kirk"], ["San Antonio", 1151314, "U", "Peak"], ["Detroit", 951232, "D", "Archer"]],
 2010: [["New York City", 8175133, "O", "Bloomberg"], ["Los Angeles", 3792621, "D", "Villaraigosa"], ["Chicago", 2695598, "D", "Daley"], ["Houston", 2099451, "D", "Parker"], ["Philadelphia", 1526006, "D", "Nutter"], ["Phoenix", 1445632, "D", "Gordon"], ["San Antonio", 1327407, "D", "Castro"], ["San Diego", 1307402, "R", "Sanders"], ["Dallas", 1197816, "R", "Leppert"], ["San Jose", 945942, "D", "Reed"]],
 2020: [["New York City", 8804190, "D", "de Blasio"], ["Los Angeles", 3898747, "D", "Garcetti"], ["Chicago", 2746388, "D", "Lightfoot"], ["Houston", 2304580, "D", "Turner"], ["Phoenix", 1608139, "D", "Gallego"], ["Philadelphia", 1603797, "D", "Kenney"], ["San Antonio", 1434625, "O", "Nirenberg"], ["San Diego", 1386932, "R", "Faulconer"], ["Dallas", 1304379, "D", "Johnson"], ["San Jose", 1013240, "D", "Liccardo"]],
 2024: [["New York City", 8478072, "D", "Adams"], ["Los Angeles", 3878704, "D", "Bass"], ["Chicago", 2721308, "D", "Johnson"], ["Houston", 2390125, "D", "Whitmire"], ["Phoenix", 1673164, "D", "Gallego"], ["Philadelphia", 1573916, "D", "Parker"], ["San Antonio", 1526656, "O", "Nirenberg"], ["San Diego", 1404452, "D", "Gloria"], ["Dallas", 1326087, "R", "Johnson"], ["Jacksonville", 1009833, "D", "Deegan"]],
};
const params=new URLSearchParams(location.search), mode=$('mode'),group=$('group'),minimum=$('minimum'),slider=$('slider');
const compactMap=matchMedia('(max-width:800px)');
function positionRanking(){
 (compactMap.matches?$('mobileRank'):$('mapArea')).append($('ranking'));
}
compactMap.addEventListener('change',positionRanking);
positionRanking();
const categories = {
 votes:['votes','half','center','swing','isolation','metro','college','income'],
 mayors:['mayors'], south:['south','region'], tri:['tri','leg','gov','split','ev','battle']
};
const shortcuts=document.querySelectorAll('.picks button');
for(const button of shortcuts){
 const category=document.createElement('optgroup');
 category.label=button.textContent;
 for(const id of categories[button.dataset.map])category.append(new Option(modes[id],id));
 mode.append(category);
 button.onclick=()=>{mode.value=button.dataset.map;configure()};
 button.disabled=true;
}
mode.disabled=true;
$('headline').style.display='block';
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
 const load=k=>d3.json('data/'+k+'.json?v=al48b');
 const [geo,res,h,l]=await Promise.all(['geo','results','evolution','legislatures'].map(load));
 historyData=h;leg=l;states=features(geo,'states');
 const data=Object.assign({},...await Promise.all(Object.keys(res.states).map(k=>load('cty/'+k))));
 metro=new Set(Object.values(res.metros).filter(m=>m.t==='metro').flatMap(m=>m.c));
 counties=features(geo,'counties').filter(c=>data[c.i]).map(c=>({...c,...data[c.i],i:c.i,iIncome:data[c.i].i,a:res.states[c.i.slice(0,2)].po}));
 svg.append('g').selectAll('path').data(states).join('path').attr('d',d=>d.shape).attr('fill','#e9edf1').attr('stroke','white');
 layer=svg.append('g');
 $('headline').style.display='';mode.disabled=false;shortcuts.forEach(b=>b.disabled=false);
 configure(true);
}
const filters={
 votes:['Both parties','Democratic','Republican'],half:['Democratic','Republican','Both parties'],
 metro:['Metro counties','Nonmetro counties'],college:['35% or more','Below 35%'],income:['$80k or more','Below $80k'],
 region:['Rust Belt','New England','West','Sun Belt']
};
function configure(first=false){
 shortcuts.forEach(b=>b.setAttribute('aria-pressed',categories[b.dataset.map].includes(mode.value)));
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
 const years=m==='mayors'?Object.keys(rankings).map(Number):control?d3.range(1939,2025):d3.range(m==='split'?1916:1900,2025,4);
 frames=years.map((y,j)=>{
 let rows=[],label='',note='',weight='unit';
 function push(c,p,size,text,extra={}){
 rows.push({id:c.i,name:c.n,xy:c.xy,p,size,text,unit:1,...extra})
 }
 if(m==='mayors'){
 const previous=rankings[years[j-1]];
 rankings[y].forEach(([name,pop,p,office],rank)=>{
 if(pop<+minimum.value)return;
 const old=previous?.findIndex(a=>a[0]===name);
 const change=!previous?'':old<0?'New':old===rank?'–':(old>rank?'▲':'▼')+Math.abs(old-rank);
 const affiliation={D:'Democratic',R:'Republican',O:'Independent / other',U:'Unverified'}[p];
 push({i:name,n:name,xy:proj(locations[name])},p==='U'?'O':p,pop/1000,
 '#'+(rank+1)+' · '+fmt(pop)+' residents · '+office+' · '+affiliation,{rank:rank+1,pop,change});
 });
 const unknown=rows.filter(r=>r.text.includes('Unverified')).length;
 label='Democratic '+rows.filter(r=>r.p==='D').length+' · Republican '+rows.filter(r=>r.p==='R').length+' · Other '+(rows.filter(r=>r.p==='O').length-unknown)+' · Unverified '+unknown;
 note='Top 10 U.S. cities by city-proper population. Circle area uses '+(y===2024?'July 2024 estimates':'the '+y+' census')+'. Arrows compare ranks with the previous snapshot. New means outside the previous top ten. Filters apply after ranking. Colors show July officeholders. Washington, D.C. had appointed commissioners during these years.';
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
 const [r,d]=v,p=y===1948&&['AL','MS','SC','LA'].includes(s.a)?'O':party(r,d),gap=Math.abs(r-d)/(r+d);
 if(m==='battle'&&gap>=.05)continue;
 if(m==='split'&&(!['R','D'].includes(sen)||p==='O'))continue;
 push(s,m==='split'&&p!==sen?'S':p,m==='ev'?ev:0,m==='split'?'President '+p+' · Senate '+sen:p==='O'&&y===1948?'Thurmond · '+ev+' electors':ev+' electors · '+p+' +'+pct(gap),{shape:m==='ev'?null:s.shape,ev});
 }
 }
 if(m==='ev'){weight='ev';note='Circle area shows allocated electors. Color assigns the whole state to its two-party leader for comparison, including Maine and Nebraska.'+(y===1948?' Gray marks Thurmond’s four states.':'')}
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
 if(!first && pos<0 && +$('year').textContent)slider.value=d3.leastIndex(frames,f=>Math.abs(f.y-Number($('year').textContent)));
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
 .attr('x',d=>d.xy[0]+({'New York City':70,Philadelphia:54,Baltimore:65,Washington:64,Cleveland:-28,Pittsburgh:10,Buffalo:-10}[d.id]||0)).attr('y',d=>d.xy[1]+(m==='mayors'?({'New York City':-2,Philadelphia:11,Baltimore:20,Washington:33,Cleveland:-10,Pittsburgh:22,Buffalo:-14}[d.id]||18):4))
 .attr('text-anchor','middle').attr('font-size',m==='ev'?11:12).attr('font-weight',700).attr('pointer-events','none')
 .attr('fill','#14233a').attr('stroke','white').attr('stroke-width',2.5).attr('paint-order','stroke').text(d=>m==='ev'?d.size:d.name);
 $('legend').innerHTML='<b style="color:var(--dem)">● Democratic</b> &nbsp; <b style="color:var(--rep)">● Republican</b> '+(m==='mayors'?' · Gray = other or unverified':m==='split'?' · 🟣 Split':' · Gray = other / divided')+' · Bars show '+({ev:'electors',votes:'two-party votes',total:'two-party votes',unit:shapes?'states':m==='mayors'?'cities':'counties'})[f.weight];
 const panel=$('ranking');
 panel.hidden=m!=='mayors';
 $('mapArea').classList.toggle('ranked',!panel.hidden);
 if(!panel.hidden){
 panel.replaceChildren(...f.rows.map(d=>{
 const b=document.createElement('button');
 b.innerHTML='<b>'+d.rank+'</b><span>'+d.name+'</span><strong>'+fmt(d.pop)+'</strong><small>'+d.change+'</small>';
 b.style.borderLeftColor=colors[d.p];b.title=d.text;
 b.onclick=()=>{stop();selected=d.id;detail()};
 return b
 }));
 }
 detail();
 history.replaceState(null,'','?'+new URLSearchParams({map:m,year:f.y,filter:group.selectedIndex,min:minimum.value}));
}
function detail(){
 const el=$('detail');el.replaceChildren();
 if(!selected||!frames.some(f=>f.rows.some(d=>d.id===selected))){el.textContent='Select a place to see its history.';return}
 const rows=frames.map(f=>[f.y,f.rows.find(a=>a.id===selected)]).filter(a=>a[1]);
 const name=rows[0][1].name;
 const a=document.createElement('a');a.textContent=name;
 if(mode.value==='mayors')a.href='https://en.wikipedia.org/wiki/List_of_mayors_of_'+(name+({Washington:', D.C.',Buffalo:', New York',Phoenix:', Arizona','San Jose':', California',Jacksonville:', Florida'}[name]||'')).replaceAll(' ','_');
 else if(/^\d{5}$/.test(selected))a.href='elections.html#/county/'+selected;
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
init().catch(e=>{console.error(e);$('headline').style.display='block';$('headline').textContent='Map data unavailable. Reload to retry.'});
async function exportTimeline(button){
 stop();
 const original=slider.value,title=button.textContent,delay=+$('speed').value;
 const controls=document.querySelectorAll('.picks button,main button,main select,main input');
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
