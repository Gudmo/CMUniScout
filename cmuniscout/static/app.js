const PITCH_SPOTS=[
 {key:'gk',label:'GK',name:'Goalkeeper',x:6,y:50,requires:['goalkeeper'],role:'gk',family:'gk',side:null},
 {key:'sw',label:'SW',name:'Sweeper',x:16,y:50,requires:['sweeper'],role:'d',family:'sw',side:null},
 {key:'dl',label:'D L',name:'Defender (Left)',x:25,y:18,requires:['defender','left_side'],role:'d',family:'d',side:'l'},
 {key:'dc',label:'D C',name:'Defender (Centre)',x:25,y:50,requires:['defender','central'],role:'d',family:'d',side:'c'},
 {key:'dr',label:'D R',name:'Defender (Right)',x:25,y:82,requires:['defender','right_side'],role:'d',family:'d',side:'r'},
 {key:'wbl',label:'WB L',name:'Wing Back (Left)',x:35,y:9,requires:['wing_back','left_side'],role:'w',family:'wb',side:'l'},
 {key:'wbr',label:'WB R',name:'Wing Back (Right)',x:35,y:91,requires:['wing_back','right_side'],role:'w',family:'wb',side:'r'},
 {key:'dml',label:'DM L',name:'Defensive Midfielder (Left)',x:41,y:23,requires:['defensive_midfielder','left_side'],role:'dm',family:'dm',side:'l'},
 {key:'dmc',label:'DM C',name:'Defensive Midfielder (Centre)',x:41,y:50,requires:['defensive_midfielder','central'],role:'dm',family:'dm',side:'c'},
 {key:'dmr',label:'DM R',name:'Defensive Midfielder (Right)',x:41,y:77,requires:['defensive_midfielder','right_side'],role:'dm',family:'dm',side:'r'},
 {key:'ml',label:'M L',name:'Midfielder (Left)',x:54,y:18,requires:['midfielder','left_side'],role:'m',family:'m',side:'l'},
 {key:'mc',label:'M C',name:'Midfielder (Centre)',x:54,y:50,requires:['midfielder','central'],role:'m',family:'m',side:'c'},
 {key:'mr',label:'M R',name:'Midfielder (Right)',x:54,y:82,requires:['midfielder','right_side'],role:'m',family:'m',side:'r'},
 {key:'aml',label:'AM L',name:'Attacking Midfielder (Left)',x:68,y:18,requires:['attacking_midfielder','left_side'],role:'am',family:'am',side:'l'},
 {key:'amc',label:'AM C',name:'Attacking Midfielder (Centre)',x:68,y:50,requires:['attacking_midfielder','central'],role:'am',family:'am',side:'c'},
 {key:'amr',label:'AM R',name:'Attacking Midfielder (Right)',x:68,y:82,requires:['attacking_midfielder','right_side'],role:'am',family:'am',side:'r'},
 {key:'fl',label:'F L',name:'Forward (Left)',x:82,y:20,requires:['attacker','left_side'],role:'a',family:'f',side:'l'},
 {key:'st',label:'ST C',name:'Striker (Centre)',x:89,y:50,requires:['attacker','central'],role:'a',family:'f',side:'c'},
 {key:'fr',label:'F R',name:'Forward (Right)',x:82,y:80,requires:['attacker','right_side'],role:'a',family:'f',side:'r'}
];
const FAMILY_PENALTIES={
 gk:{gk:0,sw:50,d:50,wb:50,dm:50,m:50,am:50,f:50},
 sw:{gk:50,sw:0,d:5,wb:15,dm:15,m:25,am:35,f:40},
 d:{gk:50,sw:5,d:0,wb:10,dm:10,m:20,am:25,f:30},
 wb:{gk:50,sw:15,d:10,wb:0,dm:10,m:15,am:20,f:25},
 dm:{gk:50,sw:15,d:10,wb:10,dm:0,m:10,am:20,f:25},
 m:{gk:50,sw:25,d:20,wb:15,dm:10,m:0,am:15,f:15},
 am:{gk:50,sw:35,d:25,wb:20,dm:20,m:15,am:0,f:10},
 f:{gk:50,sw:40,d:30,wb:25,dm:25,m:15,am:10,f:0}
};
const HIDDEN=new Set(['adaptability','ambition','consistency','dirtiness','important_matches','injury_proneness','left_foot','loyalty','pressure','professionalism','right_foot','sportsmanship','temperament','versatility']);
const LOWER_IS_BETTER=new Set(['dirtiness','injury_proneness','interference']);
const ATTRIBUTE_COLOUR_STOPS=[[1,[139,0,0]],[5,[239,91,28]],[10,[255,202,40]],[15,[151,232,45]],[20,[34,255,102]]];
function attributeColour(name,value){
 if(value==null||value===''||!Number.isFinite(Number(value))||Number(value)<1||Number(value)>20)return '#9eabc2';
 const score=LOWER_IS_BETTER.has(name)?21-Number(value):Number(value);
 for(let index=1;index<ATTRIBUTE_COLOUR_STOPS.length;index++){
  const [high,b]=ATTRIBUTE_COLOUR_STOPS[index],[low,a]=ATTRIBUTE_COLOUR_STOPS[index-1];
  if(score<=high){const ratio=(score-low)/(high-low);return `rgb(${a.map((v,i)=>Math.round(v+(b[i]-v)*ratio)).join(',')})`}
 }
}
function attributeValue(name,value){
 const meaning=LOWER_IS_BETTER.has(name)?'lower is better':'higher is better';
 return `<strong style="color:${attributeColour(name,value)}" title="${esc(label(name))}: ${esc(value??'Unknown')}/20; ${meaning}">${esc(value??'—')}</strong>`;
}
function colourAttributeInput(event){const match=event.target.id?.match(/^attr_(.+)_(?:min|max)$/);if(match){event.target.style.color=attributeColour(match[1],event.target.value);event.target.title=LOWER_IS_BETTER.has(match[1])?'Lower is better':'Higher is better'}}
function sourceDescription(metadata){
 if(metadata.save_loaded===false)return 'No save loaded — open a CM01/02 or Boss save to begin.';
 let date;
 if(Number.isFinite(metadata.game_date_unix_ms))date=new Date(metadata.game_date_unix_ms);
 else if(Number.isInteger(metadata.game_year)&&Number.isInteger(metadata.game_day))date=new Date(Date.UTC(metadata.game_year,0,1)+metadata.game_day*86400000);
 const dateText=date&&!Number.isNaN(date.getTime())?date.toLocaleDateString('en-GB',{day:'2-digit',month:'short',year:'numeric',timeZone:'UTC'}):'Unavailable';
 return `${metadata.source_file} · ${metadata.source_format} · In-game date: ${dateText} · ${Number(metadata.player_count).toLocaleString()} players · ${Number(metadata.staff_count).toLocaleString()} staff`;
}
const LABELS={coaching:'Coaching Outfield Players',coaching_goalkeepers:'Coaching Goalkeepers',judgement:'Judging Player Ability',judging_potential:'Judging Player Potential',man_handling:'Man Management',discipline:'Level Of Discipline',tactics:'Tactical Knowledge',youngsters:'Working With Youngsters',important_matches:'Big Matches',injury_proneness:'Injury Proneness'};
const DEFAULT_COLUMNS={players:['name','club','age','position','current_ability','potential_ability','scout_rating','potential_scout_rating','market_value','wage'],staff:['name','employer','nation','age','job','job_rating','current_ability','potential_ability']};
const COLUMN_LABELS={source_id:'Save ID',club_id:'Club ID',nation_id:'Nation ID',division_id:'Division ID',current_ability:'CA',potential_ability:'PA',scout_rating:'Scout Rating',scout_role:'Scout Role',potential_scout_rating:'Projected at PA',job_rating:'Job Rating',job_rating_role:'Rated As',market_value:'Value',home_reputation:'Home Reputation',current_reputation:'Current Reputation',world_reputation:'World Reputation',club_reputation:'Club Reputation',is_regen:'Regen',is_eu:'EU Eligible',is_free_agent:'Free Agent',is_unemployed:'Unemployed',is_retired:'Retired'};
const CURRENCY_COLUMNS=new Set(['wage','market_value','sale_value','release_fee']);
const BOOLEAN_COLUMNS=new Set(['is_regen','is_eu','is_free_agent','is_unemployed','is_retired','contract_expired','contract_expiring','transfer_listed','loan_listed','transfer_arranged','transfer_listed_by_club','transfer_listed_by_request','leaving_bosman']);
const COLUMN_STORAGE_KEY='cmuniscout.columns.v1';
const state={mode:'players',page:1,sort:'potential_ability',dir:'desc',attributes:[],personality:[],staffAttributes:[],positions:[],roles:{},roleWeights:{},selectedSpots:new Set(),columnCatalog:{},selectedColumns:{},sortableColumns:{},lastResults:{}};
let loadVersion=0;
const ADVANCED_SELECT_FIELDS=['region','based_nation','based_region','contract_status','transfer_status','squad_status','clause_non_promotion','clause_minimum_fee','clause_non_playing','clause_relegation','release_fee_min','release_fee_max'];
const ADVANCED_CHECK_FIELDS=['eu_national','exclude_arranged','leaving_bosman'];
const $=id=>document.getElementById(id);
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const label=s=>LABELS[s]||s.replaceAll('_',' ').replace(/\b\w/g,c=>c.toUpperCase());
const columnLabel=key=>COLUMN_LABELS[key]||(key.startsWith('pos_')?'Position: '+label(key.slice(4)):key.startsWith('potential_scout_')?'Projected '+key.slice(16).toUpperCase():key.startsWith('scout_')?key.slice(6).toUpperCase()+' Rating':label(key));
const availableColumns=mode=>state.columnCatalog[mode]?.length?state.columnCatalog[mode]:DEFAULT_COLUMNS[mode];
function selectedColumns(mode){const available=new Set(availableColumns(mode));const selected=(state.selectedColumns[mode]||DEFAULT_COLUMNS[mode]).filter(key=>available.has(key));return selected.length?selected:[availableColumns(mode)[0]]}
function saveColumns(){try{localStorage.setItem(COLUMN_STORAGE_KEY,JSON.stringify(state.selectedColumns))}catch{}}
function restoreColumns(){try{const saved=JSON.parse(localStorage.getItem(COLUMN_STORAGE_KEY)||'{}');for(const mode of ['players','staff'])if(Array.isArray(saved[mode]))state.selectedColumns[mode]=saved[mode].filter(key=>availableColumns(mode).includes(key))}catch{}}
function changeColumns(columns){const mode=state.mode,available=new Set(availableColumns(mode)),next=[...new Set(columns)].filter(key=>available.has(key));if(!next.length)return false;state.selectedColumns[mode]=next;saveColumns();renderHeader(mode);if(state.lastResults[mode])renderRows(mode,state.lastResults[mode]);renderColumnOptions();return true}
function formatColumn(row,key){const value=row[key];if(value===null||value===undefined||value==='')return '—';if(BOOLEAN_COLUMNS.has(key))return value?'Yes':'No';if(key==='scout_role')return String(value).toUpperCase();if(key==='job'||key==='job_rating_role')return label(String(value));if(key==='scout_rating')return Number(value).toFixed(2)+'% ('+String(row.scout_role||'').toUpperCase()+')';if(key==='job_rating')return Number(value).toFixed(2)+'%'+(row.job_rating_role?' ('+label(row.job_rating_role)+')':'');if(key.startsWith('scout_')||key.startsWith('potential_scout_'))return Number(value).toFixed(2)+'%';if(CURRENCY_COLUMNS.has(key))return Number(value).toLocaleString();return String(value)}
function renderHeader(mode){const sortable=state.sortableColumns[mode]||DEFAULT_COLUMNS[mode];$('result-head').innerHTML=selectedColumns(mode).map(key=>{const name=columnLabel(key)+(mode==='staff'&&key==='job_rating'&&$('rate_role').value?' ('+label($('rate_role').value)+')':'');return sortable.includes(key)?`<th data-sort="${esc(key)}">${esc(name)}</th>`:`<th>${esc(name)}</th>`}).join('');bindSort()}
function renderRows(mode,rows){const players=mode==='players';$('players').innerHTML=rows.map(row=>`<tr data-id="${esc(row.id)}">${selectedColumns(mode).map(key=>`<td data-column="${esc(key)}">${esc(formatColumn(row,key))}${players&&key==='name'&&row.is_regen===1?` <small title="${esc(row.regen_source_name?'Original player: '+row.regen_source_name:'Regenerated player')}">· Regen</small>`:''}</td>`).join('')}</tr>`).join('');document.querySelectorAll('#players tr').forEach(element=>element.onclick=()=>players?playerDetail(element.dataset.id):staffDetail(element.dataset.id))}
function renderColumnOptions(){const root=$('column-options');if(!root)return;const columns=selectedColumns(state.mode),filter=($('column-search').value||'').toLowerCase();const matches=availableColumns(state.mode).filter(key=>columnLabel(key).toLowerCase().includes(filter)||key.toLowerCase().includes(filter));root.innerHTML=matches.map(key=>`<label><input type="checkbox" data-column="${esc(key)}" ${columns.includes(key)?'checked':''}><span>${esc(columnLabel(key))}</span></label>`).join('')||'<p class="muted">No matching columns.</p>';$('column-count').textContent=`${columns.length} of ${availableColumns(state.mode).length} columns shown`}
function openColumnChooser(){$('column-search').value='';renderColumnOptions();$('columns-dialog').showModal();$('column-search').focus()}
const activeFields=()=>state.mode==='players'?state.attributes:state.staffAttributes;
const visiblePlayerFields=()=>[...state.attributes.filter(a=>!HIDDEN.has(a)),'determination'];
const hiddenPlayerFields=()=>[...state.attributes,...state.personality].filter((a,i,all)=>HIDDEN.has(a)&&all.indexOf(a)===i);
const selectedRequirements=()=>[...new Set(PITCH_SPOTS.filter(s=>state.selectedSpots.has(s.key)).flatMap(s=>s.requires))];

function params(){
 const p=new URLSearchParams({page:state.page,sort:state.sort,dir:state.dir});
 ['q','club','nation','region','based_nation','based_region','division','ca_min','ca_max','pa_min','pa_max','age_min','age_max','wage_max','home_rep_min','home_rep_max','current_rep_min','current_rep_max','world_rep_min','world_rep_max'].forEach(id=>{if($(id).value)p.set(id,$(id).value)});
 if(state.mode==='players'){
  ['position','contract_type','scout_min','contract_end_max','value_max'].forEach(id=>{if($(id).value)p.set(id,$(id).value)});
  if($('free_agent').checked)p.set('free_agent','1');
  if($('regen').checked)p.set('regen','1');
  [...ADVANCED_SELECT_FIELDS.filter(id=>!['region','based_nation','based_region'].includes(id)),'value_min','wage_min','scout_max','club_rep_min','club_rep_max'].forEach(id=>{if($(id).value)p.set(id,$(id).value)});
  ADVANCED_CHECK_FIELDS.forEach(id=>{if($(id).checked)p.set(id,'1')});
  selectedRequirements().forEach(v=>p.append('pos',v));
 }else{
  if($('job').value)p.set('job',$('job').value);
  if($('rate_role').value)p.set('rate_role',$('rate_role').value);
  if($('unemployed').checked)p.set('unemployed','1');
 }
 [...activeFields(),...state.personality].forEach(a=>['min','max'].forEach(b=>{const e=$(`attr_${a}_${b}`);if(e&&e.value)p.set(`attr_${a}_${b}`,e.value)}));
 return p;
}

function positionLevel(v){return v>=20?'natural':v>=15?'accomplished':v>=10?'competent':v>=5?'unconvincing':v>0?'awkward':'unavailable'}
function positionLevelLabel(v){return v>=20?'Natural':v>=15?'Accomplished':v>=10?'Competent':v>=5?'Unconvincing':v>0?'Awkward':'Unavailable'}
function stars(v){const n=Math.max(0,Math.min(5,Math.round(v/4)));return `<span class="stars" aria-label="${v} of 20">${'★'.repeat(n)}${'☆'.repeat(5-n)}</span>`}
function proficiency(player,spot){return Math.min(...spot.requires.map(r=>Number(player[`pos_${r}`]||0)))}
function sideTransitionPenalty(source,target){if(!source.side||!target.side||source.side===target.side)return 0;if((source.side==='l'&&target.side==='r')||(source.side==='r'&&target.side==='l'))return 15;return source.side==='c'?8:5}
function baseTransitionPenalty(source,target){if(source.family==='gk'||target.family==='gk')return source.family===target.family?0:50;return Math.min(50,FAMILY_PENALTIES[source.family][target.family]+sideTransitionPenalty(source,target))}
function positionAdjustment(player,target){
 const prof=proficiency(player,target),versatility=Math.max(0,Math.min(20,Number(player.versatility||0)));
 if(prof>=15)return {penalty:20-prof,basePenalty:20-prof,source:target,proficiency:prof,versatility,special:false};
 let sources=PITCH_SPOTS.filter(s=>proficiency(player,s)>=15);
 if(!sources.length)sources=[[...PITCH_SPOTS].sort((a,b)=>proficiency(player,b)-proficiency(player,a))[0]];
 const ranked=sources.map(source=>({source,basePenalty:baseTransitionPenalty(source,target)})).sort((a,b)=>a.basePenalty-b.basePenalty);
 const best=ranked[0],special=best.source.family==='gk'||target.family==='gk';
 const familiarityFactor=1-.35*(prof/15),versatilityFactor=1-.20*(versatility/20);
 const penalty=special?best.basePenalty:best.basePenalty*familiarityFactor*versatilityFactor;
 return {penalty:Math.min(50,penalty),basePenalty:best.basePenalty,source:best.source,proficiency:prof,versatility,special};
}
function adjustedRating(player,spot){const adjustment=positionAdjustment(player,spot);return Number(player[`scout_${spot.role}`]||0)*(1-adjustment.penalty/100)}

function pitchMarkup({player=null,selected=new Set()}={}){
 const spots=PITCH_SPOTS.map(s=>{const value=player?proficiency(player,s):null;const title=player?`${s.name}: ${value}/20`:`${s.name}: ${s.requires.map(label).join(' + ')}`;return `<button type="button" class="pitch-spot ${player?positionLevel(value):''}${selected.has(s.key)?' selected':''}" data-spot="${s.key}" style="--x:${s.x}%;--y:${s.y}%" title="${esc(title)}"><span>${s.label}</span>${player?`<b>${value}</b>`:''}</button>`}).join('');
 return `<div class="pitch" role="group" aria-label="Football positions"><div class="pitch-half"></div><div class="centre-circle"></div><div class="penalty left"></div><div class="penalty right"></div><div class="goal left"></div><div class="goal right"></div>${spots}</div>`;
}
function renderSearchPitch(){
 $('search-pitch').innerHTML=pitchMarkup({selected:state.selectedSpots});
 $('search-pitch').querySelectorAll('.pitch-spot').forEach(b=>b.onclick=()=>{state.selectedSpots.has(b.dataset.spot)?state.selectedSpots.delete(b.dataset.spot):state.selectedSpots.add(b.dataset.spot);renderSearchPitch()});
 const chosen=PITCH_SPOTS.filter(s=>state.selectedSpots.has(s.key));
 $('position-selection').textContent=chosen.length?`Selected: ${chosen.map(s=>s.label).join(', ')}`:'Any position';
}
function fieldControls(items){return items.map(a=>`<label>${label(a)}<span><input id="attr_${a}_min" type="number" min="1" max="20" placeholder="min"><input id="attr_${a}_max" type="number" min="1" max="20" placeholder="max"></span></label>`).join('')}
function renderFields(){
 if(state.mode==='players'){$('attribute-summary').textContent='Playing attribute ranges';$('hidden-summary').textContent='Hidden attribute ranges';$('attributes').innerHTML=fieldControls(visiblePlayerFields());$('personality').innerHTML=fieldControls(hiddenPlayerFields())}
 else{$('attribute-summary').textContent='Staff attribute ranges';$('hidden-summary').textContent='Personality ranges';$('attributes').innerHTML=fieldControls(state.staffAttributes);$('personality').innerHTML=fieldControls(state.personality)}
}

async function load(){
 if(state.saveLoaded===false){++loadVersion;$('count').textContent='No save loaded — click Open Save Game to begin.';$('players').innerHTML='';$('export').hidden=true;$('previous').disabled=true;$('next').disabled=true;return}
 if(state.mode==='staff'&&$('unemployed').checked&&state.staffEmploymentReady===false){++loadVersion;$('count').textContent='Restart CMUniScout and reopen the save to include national-team jobs in employment checks.';$('players').innerHTML='';$('export').hidden=true;$('previous').disabled=true;$('next').disabled=true;return}
 if(state.mode==='players'&&state.advancedReady===false&&(ADVANCED_SELECT_FIELDS.some(id=>$(id).value)||ADVANCED_CHECK_FIELDS.some(id=>$(id).checked))){++loadVersion;$('count').textContent='Restart CMUniScout and reopen the save with Open Save Game to use region and contract filters.';$('players').innerHTML='';$('export').hidden=true;$('previous').disabled=true;$('next').disabled=true;return}
 const version=++loadVersion,p=params();
 if(state.mode==='staff')return loadStaff(p,version);
 $('export').hidden=false;$('export').href='/api/export.csv?'+p;renderHeader('players');
 const d=await fetch('/api/players?'+p).then(r=>r.json());
 if(version!==loadVersion)return;
 $('regen').disabled=false;
 const regenHelp=d.regen_detection_available===undefined?'Restart CMUniScout and refresh this page to enable regen search.':d.regen_detection_available===false?'Use Open Save Game to reopen a Boss save and populate regen data. Original CM01/02 regen detection is not yet supported.':'Uses the explicit regenerated-player flag in the Boss save.';
 $('regen-filter').title=regenHelp;
 if($('regen').checked&&d.regen_detection_available!==true){$('count').textContent=regenHelp;$('players').innerHTML='';$('export').hidden=true;$('previous').disabled=true;$('next').disabled=true;return}
 $('count').textContent=`${d.total.toLocaleString()} players — page ${d.page}`;
 state.lastResults.players=d.players;renderRows('players',d.players);paging(d);
}
async function loadStaff(p,version){
 $('export').hidden=true;renderHeader('staff');
 const d=await fetch('/api/staff?'+p).then(r=>r.json());if(version!==loadVersion)return;
 $('count').textContent=`${d.total.toLocaleString()} staff — page ${d.page}`;
 state.lastResults.staff=d.staff;renderRows('staff',d.staff);paging(d);
}
function bindSort(){document.querySelectorAll('#result-head th[data-sort]').forEach(th=>{
 const active=state.sort===th.dataset.sort;
 th.setAttribute('aria-sort',active?(state.dir==='asc'?'ascending':'descending'):'none');
 th.tabIndex=0;th.style.cursor='pointer';
 th.title='Sort by '+th.textContent;
 if(active)th.textContent+=state.dir==='asc'?' ▲':' ▼';
 const activate=()=>{const sort=th.dataset.sort;state.dir=state.sort===sort?(state.dir==='desc'?'asc':'desc'):['name','club','nation','position','job'].includes(sort)?'asc':'desc';state.sort=sort;state.page=1;return load()};
 th.onclick=activate;th.onkeydown=event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();return activate()}};
})}
function paging(d){$('previous').disabled=state.page<=1;$('next').disabled=state.page*d.limit>=d.total}
function selectRole(role){document.querySelectorAll('.role-card').forEach(e=>e.classList.toggle('selected',e.dataset.role===role));const w=state.roleWeights[role]||{};document.querySelectorAll('#detail-content .attribute-list [data-attr]').forEach(e=>{const n=w[e.dataset.attr]||0;e.classList.toggle('important',n>0);e.querySelector('em').textContent=n?`×${n}`:''});$('role-help').textContent=`${state.roles[role]} rating — highlighted attributes use the exact CM Scout 2.00 weights.`}
const field=(a,x)=>`<div data-attr="${a}"><span>${label(a)}${LOWER_IS_BETTER.has(a)?' <small>(lower is better)</small>':''}</span><em></em>${attributeValue(a,x[a])}</div>`;
function trainingMarkup(plan){
 if(!plan)return '';
 const levels=Object.entries(plan.levels||{}).map(([category,intensity])=>`<div><span>${esc(category)}</span><strong>${esc(intensity)}</strong></div>`).join('');
 const attributes=(plan.opportunities||[]).map(item=>`${esc(label(item.attribute))} ${esc(item.current)}/20`).join(', ');
 return `<section class="training-advice"><h3>Suggested training — ${esc(plan.name)}</h3><p>${esc(plan.reason)}${attributes?` Main trainable gaps: ${attributes}.`:''}</p><div class="training-levels">${levels}</div><p>New Position: <strong>${esc(plan.new_position)}</strong> · New Side: <strong>${esc(plan.new_side)}</strong> · Approximate workload: <strong>${esc(plan.workload)}/100</strong></p><p class="muted">Copy these settings into a schedule in the game. This is a role-based recommendation, not a guaranteed improvement. Training does not raise CA; coaching and match experience matter. Check condition and injuries, and use a lighter recovery schedule temporarily when needed. <a href="https://boss0102.com/guides/cm-01-02-training.html" target="_blank" rel="noopener noreferrer">How CM 01/02 training works</a>.</p></section>`;
}

async function playerDetail(id){
 const x=await fetch('/api/player/'+id).then(r=>r.json());
 const roles=Object.entries(state.roles).map(([r,n])=>`<button class="role-card ${x.scout_role===r?'best':''}" data-role="${r}"><span>${n}</span><strong>${Number(x['scout_'+r]).toFixed(2)}%</strong></button>`).join('');
 $('detail-title').textContent=x.name||'Player';
 $('detail-content').innerHTML=`<div class="detail-title"><div><p>${esc(x.club)} · ${esc(x.division)} · ${esc(x.nation)} · Age ${esc(x.age)} · ${esc(x.position)}</p></div><button id="show-positions" type="button">Positions</button></div><div class="cards"><b>CA ${x.current_ability}</b><b>PA ${x.potential_ability}</b><b>Value ${Number(x.market_value||0).toLocaleString()}</b><b>Wage ${Number(x.wage||0).toLocaleString()}</b></div><div class="facts"><span>Squad # <b>${esc(x.squad_number)}</b></span><span>Morale <b>${esc(x.morale)}</b></span><span>Caps/Goals <b>${x.international_caps}/${x.international_goals}</b></span><span>Reputation H/C/W <b>${x.home_reputation}/${x.current_reputation}/${x.world_reputation}</b></span><span>Contract <b>${x.joined_year}–${x.contract_end_year}</b></span><span>Sale value <b>${x.sale_value==null?'Not stored':Number(x.sale_value).toLocaleString()}</b></span></div><h3>Scout ratings</h3><div class="role-grid">${roles}</div><p id="role-help" class="muted"></p>${trainingMarkup(x.training_recommendation)}<h3>Playing attributes</h3><div class="attribute-list">${visiblePlayerFields().map(a=>field(a,x)).join('')}</div><h3>Hidden attributes</h3><p class="muted">Underlying values not displayed numerically on the normal in-game player profile.</p><div class="attribute-list hidden-attributes">${hiddenPlayerFields().map(a=>field(a,x)).join('')}</div>`;
 if(x.is_regen===1){const original=x.regen_source_name?esc(x.regen_source_name):x.regen_source_id!=null?`ID ${esc(x.regen_source_id)} (name unavailable)`:'Not recorded';$('detail-content').querySelector('.facts').insertAdjacentHTML('beforeend',`<span>Regenerated player · Original player <b>${original}</b></span>`)}
 const availability=[x.transfer_listed===1?'Listed for transfer':'',x.loan_listed===1?'Listed for loan':'',x.transfer_arranged===1?'Transfer arranged':'',x.leaving_bosman===1?'Leaving on Bosman':''].filter(Boolean).join(' · ');
 $('detail-content').querySelector('.facts').insertAdjacentHTML('beforeend',`<span>Second nationality <b>${esc(x.second_nation||'—')}</b></span><span>Based <b>${esc(x.based_nation||'Unknown')}</b></span><span>EU eligible (game) <b>${x.is_eu==null?'Unknown':x.is_eu?'Yes':'No'}</b></span><span>Contract expires <b>${esc(x.contract_end_date||'Unknown')}</b></span><span>Squad status <b>${esc(x.squad_status||'Unknown')}</b></span>${availability?`<span>${esc(availability)}</span>`:''}${x.release_fee!=null?`<span>Release fee <b>${Number(x.release_fee).toLocaleString()}</b></span>`:''}`);
 document.querySelectorAll('.role-card').forEach(e=>e.onclick=()=>selectRole(e.dataset.role));$('show-positions').onclick=()=>showPlayerPositions(x);$('detail').querySelector('.dialog-body').scrollTop=0;$('detail').showModal();selectRole(x.scout_role);
}

function showPlayerPositions(player){
 const ranked=[...PITCH_SPOTS].sort((a,b)=>adjustedRating(player,b)-adjustedRating(player,a));
 $('positions-title').textContent=`${player.name} — Positions`;
 $('positions-content').innerHTML=`<p class="muted">Select a pitch point for the current position rating, current rating at natural proficiency, PA projection, source values, and key attributes.</p>${pitchMarkup({player})}<div class="position-legend"><span class="natural">Natural 20</span><span class="accomplished">Accomplished 15–19</span><span class="competent">Competent 10–14</span><span class="unconvincing">Unconvincing 5–9</span><span class="awkward">Awkward 1–4</span></div><div id="position-summary"></div>`;
 const choose=spot=>{
  document.querySelectorAll('#positions-content .pitch-spot').forEach(b=>b.classList.toggle('focused',b.dataset.spot===spot.key));
  const prof=proficiency(player,spot),base=Number(player[`scout_${spot.role}`]||0),maximum=Number(player[`potential_scout_${spot.role}`]||base),adjustment=positionAdjustment(player,spot),effective=adjustedRating(player,spot);
  const components=spot.requires.map(r=>`<span>${label(r)} ${attributeValue(r,player[`pos_${r}`])}</span>`).join('');
  const attrs=Object.entries(state.roleWeights[spot.role]||{}).sort((a,b)=>b[1]-a[1]).slice(0,9).map(([name,weight])=>`<div><span>${label(name)}</span><em>×${weight}</em>${attributeValue(name,player[name])}</div>`).join('');
  const retained=100-adjustment.penalty,route=adjustment.source.key===spot.key?spot.label:`${adjustment.source.label} → ${spot.label}`;
  const modifierText=adjustment.special?'Goalkeeper/outfield transition: fixed special-case penalty.':`Base transition ${adjustment.basePenalty.toFixed(1)}%; adjusted by target familiarity ${prof}/20 and Versatility ${adjustment.versatility}/20.`;
  $('position-summary').innerHTML=`<div class="position-summary-head"><div><h3>${spot.name} ${stars(prof)}</h3><p><strong>${prof}/20 — ${positionLevelLabel(prof)}</strong></p></div><div class="position-rating effective"><span>Current Position Rating</span><strong>${effective.toFixed(2)}%</strong><small>Includes ${adjustment.penalty.toFixed(2)}% position penalty</small></div><div class="position-rating potential"><span>Current at Natural Position</span><strong>${base.toFixed(2)}%</strong><small>At position proficiency 20<br>Projected at PA ${player.potential_ability}: <b>${maximum.toFixed(2)}%</b></small></div></div><p class="rating-note">Best positional route: <strong>${route}</strong>. ${modifierText} Final penalty: <strong>${adjustment.penalty.toFixed(2)}%</strong>; rating retained: <strong>${retained.toFixed(2)}%</strong>. The first player overlay retains the current raw CM Scout role ratings. The PA projection assumes CA reaches PA; it estimates CA-dependent attribute changes while keeping current direct attributes, personality and positions.</p><div class="facts">${components}</div><h4>Key attributes for the current scout formula</h4><div class="attribute-list position-attributes">${attrs}</div>`;
 };
 document.querySelectorAll('#positions-content .pitch-spot').forEach(b=>b.onclick=()=>choose(PITCH_SPOTS.find(s=>s.key===b.dataset.spot)));choose(ranked[0]);$('positions-dialog').querySelector('.dialog-body').scrollTop=0;$('positions-dialog').showModal();
}

async function staffDetail(id){
 const role=$('rate_role').value;
 const x=await fetch('/api/staff/'+id+(role?'?rate_role='+encodeURIComponent(role):'')).then(r=>r.json());
 const weights=Object.entries(x.job_rating_weights||{}),total=weights.reduce((sum,[,weight])=>sum+weight,0);
 const breakdown=weights.map(([key,weight])=>`<div><span>${esc(label(key))} (${(100*weight/total).toFixed(1)}%)</span><em>×${weight}</em>${attributeValue(key,x[key])}</div>`).join('');
 $('detail-title').textContent=x.name||'Staff';
 $('detail-content').innerHTML=`<p>${esc(label(x.job||'unemployed'))} · ${esc(x.club||'Unemployed')} · ${esc(x.nation)} · Age ${esc(x.age)}</p><div class="cards"><b>Job Rating ${x.job_rating==null?'Unavailable':Number(x.job_rating).toFixed(2)+'%'}</b><b>CA ${x.current_ability}</b><b>PA ${x.potential_ability}</b><b>Wage ${Number(x.wage||0).toLocaleString()}</b><b>Reputation H/C/W ${x.home_reputation}/${x.current_reputation}/${x.world_reputation}</b></div><h3>Job Rating${x.job_rating_role?' — '+esc(label(x.job_rating_role)):''}</h3><p class="muted">CMUniScout estimate: weighted attributes divided by 20, expressed as a percentage. This is not the game's star rating. CA and reputation are not added separately.${x.job==='unemployed'?' Shows the highest-rated football role.':''}</p>${breakdown?`<div class="attribute-list">${breakdown}</div>`:'<p>No rating is available for this job or its required attributes.</p>'}<h3>Personality</h3><div class="attribute-list">${state.personality.map(a=>field(a,x)).join('')}</div><h3>Staff attributes</h3><div class="attribute-list">${state.staffAttributes.map(a=>field(a,x)).join('')}</div>`;
 const employers=[x.club,x.national_team?`${x.national_team} (National team — ${label(x.national_job)})`:''].filter(Boolean).join(' / ')||(x.is_unemployed===1?'Unemployed':'Employment unknown');
 $('detail-content').querySelector('p').textContent=`Recorded club role: ${x.job==='unemployed'?'None':label(x.job||'Unknown')} · ${employers} · ${x.nation||''} · Age ${x.age??'Unknown'}`;
 $('detail-content').querySelector('.muted').textContent="CMUniScout attribute estimate; not the game's star rating. CA and reputation are not added separately. "+(x.rating_role_override?'Assessed for the selected role.':x.job==='unemployed'&&x.is_unemployed===1?'Shows the highest-rated football role.':'Shows the recorded club or national-team role rating.');
 $('detail').querySelector('.dialog-body').scrollTop=0;$('detail').showModal();
}
const TEAM_COLUMNS={players:[['name','Player'],['position','Position'],['current_ability','CA'],['potential_ability','PA'],['scout_rating','Scout Rating'],['potential_scout_rating','Projected at PA']],staff:[['name','Staff'],['job','Job'],['current_ability','CA'],['potential_ability','PA']]};
const TEAM_NUMERIC=new Set(['current_ability','potential_ability','scout_rating','potential_scout_rating']);
let teamView=null;
function sortedTeamRows(group){
 const rows=[...teamView[group]],sort=teamView.sort[group];
 if(!sort)return rows;
 return rows.sort((a,b)=>{const left=a[sort.key],right=b[sort.key];if(left==null)return right==null?0:1;if(right==null)return -1;const comparison=TEAM_NUMERIC.has(sort.key)?Number(left)-Number(right):String(left).localeCompare(String(right),undefined,{numeric:true,sensitivity:'base'});return (sort.dir==='asc'?comparison:-comparison)||String(a.name).localeCompare(String(b.name),undefined,{sensitivity:'base'})});
}
function teamTable(group){
 const sort=teamView.sort[group],headers=TEAM_COLUMNS[group].map(([key,name])=>{const active=sort?.key===key,direction=active?sort.dir==='asc'?'ascending':'descending':'none',arrow=active?sort.dir==='asc'?' ▲':' ▼':'';return `<th scope="col" aria-sort="${direction}"><button class="team-sort-button" type="button" data-team-group="${group}" data-team-sort="${key}">${esc(name)}${arrow}</button></th>`}).join('');
 const rows=sortedTeamRows(group).map(x=>group==='players'?`<tr class="p" data-id="${esc(x.id)}"><td>${esc(x.name)}</td><td>${esc(x.position)}</td><td>${esc(x.current_ability)}</td><td>${esc(x.potential_ability)}</td><td>${x.scout_rating==null?'—':Number(x.scout_rating).toFixed(2)+'%'}</td><td>${x.potential_scout_rating==null?'—':Number(x.potential_scout_rating).toFixed(2)+'%'}</td></tr>`:`<tr class="s" data-id="${esc(x.id)}"><td>${esc(x.name)}</td><td>${esc(label(x.job||'Unknown'))}</td><td>${esc(x.current_ability)}</td><td>${esc(x.potential_ability)}</td></tr>`).join('');
 return `<div class="table-wrap"><table aria-label="${group==='players'?'Team players':'Team staff'}"><thead><tr>${headers}</tr></thead><tbody>${rows}</tbody></table></div>`;
}
function clubOverviewMarkup(info,summary){
 const fmt=v=>v==null?'—':Number(v).toLocaleString();
 const yn=v=>v==null?'Unknown':v?'Yes':'No';
 const pct=v=>v==null?'—':(Number(v)/100).toFixed(1)+'%';
 const sq=summary||{};
 if(!info){
  return `<p class="muted">Reopen the save with Open Save Game to load full club, stadium, attendance, and finance details.</p><div class="cards"><b>Squad Value ${fmt(sq.squad_value)}</b><b>Player Wages ${fmt(sq.player_wages)}</b><b>Avg CA / PA ${sq.avg_ca??'—'} / ${sq.avg_pa??'—'}</b><b>Avg Age ${sq.avg_age??'—'}</b></div>`;
 }
 const subtitle=[info.nation,info.division,info.status,info.last_position?`Last season: #${info.last_position}${info.last_division?' ('+info.last_division+')':''}`:''].filter(Boolean).join(' · ');
 const extraSeats=info.stadium_expansion&&info.stadium_capacity&&info.stadium_expansion>info.stadium_capacity?` (+${(info.stadium_expansion-info.stadium_capacity).toLocaleString()} expandable)`:'';
 const facts=(items)=>items.filter(([,v])=>v!==null&&v!==undefined&&v!=='').map(([k,v])=>`<span>${esc(k)} <b>${v}</b></span>`).join('');
 const stadiumFacts=facts([
  ['Stadium',esc(info.stadium_name||'Unknown')],
  ['Capacity',fmt(info.stadium_capacity)],
  ['Seating',fmt(info.stadium_seating)],
  ['Expansion Capacity',info.stadium_expansion!=null?fmt(info.stadium_expansion)+esc(extraSeats):'—'],
  ['Owns Stadium',yn(info.own_stadium)],
  ['Covered',yn(info.stadium_covered)],
  ['Undersoil Heating',yn(info.stadium_undersoil_heating)],
  ['Reserve Stadium',info.reserve_stadium?esc(info.reserve_stadium):null],
  ['Avg Attendance',fmt(info.avg_attendance)],
  ['Min Attendance',fmt(info.min_attendance)],
  ['Max Attendance',fmt(info.max_attendance)],
  ['Training Facilities',info.training!=null?attributeValue('training',info.training)+'/20':'—']
 ]);
 const financeFacts=facts([
  ['Balance',fmt(info.balance)],
  ['Club Cash',info.cash!=null&&info.cash!==info.balance?fmt(info.cash):null],
  ['Season Start Balance',info.season_start_balance!=null?fmt(info.season_start_balance):null],
  ['Transfer Budget',info.transfer_budget!=null?fmt(info.transfer_budget):null],
  ['Transfer Spend',info.transfer_spend!=null?fmt(info.transfer_spend):null],
  ['Weekly Wage Bill',info.wage_bill!=null?fmt(info.wage_bill):fmt(sq.player_wages)],
  ['Top Wage',info.top_wage!=null?fmt(info.top_wage):null],
  ['Wage Ceiling',info.wage_ceiling!=null?fmt(info.wage_ceiling):null],
  ['Instalments',info.instalments!=null?fmt(info.instalments):null],
  ['Season Tickets Sold',info.tickets_sold!=null?fmt(info.tickets_sold):null],
  ['PLC',yn(info.plc)],
  ['Squad Value',fmt(sq.squad_value)],
  ['Avg CA / PA',`${sq.avg_ca??'—'} / ${sq.avg_pa??'—'}`],
  ['Avg Age',sq.avg_age??'—']
 ]);
 const boardFacts=facts([
  ['Board Confidence',info.board_confidence!=null?pct(info.board_confidence):null],
  ['Supporters',info.supporters_confidence!=null?pct(info.supporters_confidence):null],
  ['Players',info.players_confidence!=null?pct(info.players_confidence):null],
  ['Staff',info.staff_confidence!=null?pct(info.staff_confidence):null],
  ['Chairman',info.chairman?esc(info.chairman):null],
  ['Manager',info.manager?esc(info.manager):null],
  ['Assistant',info.assistant_manager?esc(info.assistant_manager):null],
  ['Rivals',info.rivals?esc(info.rivals):null],
  ['Favourite Personnel',info.favourite_staff?esc(info.favourite_staff):null],
  ['Disliked Personnel',info.disliked_staff?esc(info.disliked_staff):null]
 ]);
 return `<p class="muted">${esc(subtitle)}</p><div class="cards"><b>Reputation ${fmt(info.reputation)}</b><b>Balance ${fmt(info.balance)}</b><b>Transfer Budget ${fmt(info.transfer_budget)}</b><b>Wage Bill ${fmt(info.wage_bill??sq.player_wages)}</b></div><h3>Stadium &amp; Attendance</h3><div class="facts">${stadiumFacts}</div><h3>Finances &amp; Squad</h3><div class="facts">${financeFacts}</div>${boardFacts?`<h3>Board &amp; Club Info</h3><div class="facts">${boardFacts}</div>`:''}`;
}
function renderTeam(){
 $('team-title').textContent=teamView.club||'Team';
 $('team-content').innerHTML=`${clubOverviewMarkup(teamView.clubInfo,teamView.summary)}<h3>Squad (${teamView.players.length})</h3>${teamTable('players')}<h3>Staff (${teamView.staff.length})</h3>${teamTable('staff')}`;
 document.querySelectorAll('#team-content button[data-team-sort]').forEach(button=>button.onclick=()=>sortTeam(button.dataset.teamGroup,button.dataset.teamSort));
 document.querySelectorAll('#team-content tr.p').forEach(row=>row.onclick=()=>playerDetail(row.dataset.id));
 document.querySelectorAll('#team-content tr.s').forEach(row=>row.onclick=()=>staffDetail(row.dataset.id));
}
function sortTeam(group,key){
 const previous=teamView.sort[group];
 teamView.sort[group]={key,dir:previous?.key===key?(previous.dir==='asc'?'desc':'asc'):(TEAM_NUMERIC.has(key)?'desc':'asc')};
 renderTeam();
}
async function openTeam(){
 const club=$('club').value;if(!club){alert('Select a club first.');return}
 const data=await fetch('/api/team?club='+encodeURIComponent(club)).then(response=>response.json());
 teamView={club,clubInfo:data.club_info||null,summary:data.summary||{},players:data.players,staff:data.staff,sort:{players:null,staff:null}};
 renderTeam();$('team-dialog').querySelector('.dialog-body').scrollTop=0;$('team-dialog').showModal();
}
function setMode(mode){state.mode=mode;state.page=1;document.querySelector('header nav .active')?.classList.remove('active');$(mode==='staff'?'staff-mode':'player-mode')?.classList.add('active');document.querySelectorAll('.player-only').forEach(e=>e.hidden=mode==='staff');document.querySelectorAll('.staff-only').forEach(e=>e.hidden=mode!=='staff');$('q').placeholder=mode==='staff'?'Staff member or club':'Player or club';renderFields();load()}
async function init(){
 const i=await fetch('/api/meta').then(r=>r.json());
 if(i.app_window){
  const beat=()=>fetch('/api/heartbeat',{method:'POST'}).catch(()=>{});
  beat();setInterval(beat,2000);
  window.addEventListener('pagehide',()=>{try{navigator.sendBeacon('/api/close')}catch{}});
 }
 Object.assign(state,{saveLoaded:i.metadata.save_loaded!==false,staffEmploymentReady:i.metadata.staff_employment_ready===true,advancedReady:i.metadata.advanced_search_ready===true,attributes:i.attributes,personality:i.personality,staffAttributes:i.staff_attributes,positions:i.positions,roles:i.roles,roleWeights:i.role_weights,columnCatalog:i.columns||{},sortableColumns:i.sortable_columns||{}});
 restoreColumns();
 $('source').textContent=sourceDescription(i.metadata);
 const opts=a=>a.map(x=>`<option>${esc(x)}</option>`).join('');
 $('club').innerHTML+=opts(i.clubs);$('nation').innerHTML+=opts(i.nations);$('division').innerHTML+=opts(i.divisions);$('contract_type').innerHTML+=opts(i.contract_types);$('job').innerHTML+=i.staff_jobs.filter(x=>x!=='unemployed').map(x=>`<option value="${esc(x)}">${esc(label(x))}</option>`).join('');
 $('rate_role').innerHTML+=(i.staff_rating_roles||[]).map(x=>`<option value="${esc(x)}">Rate as ${esc(label(x))}</option>`).join('');
 $('region').innerHTML+=opts(i.regions||[]);$('based_region').innerHTML+=opts(i.regions||[]);$('based_nation').innerHTML+=opts(i.based_nations||[]);$('squad_status').innerHTML+=opts(i.squad_statuses||[]);
 $('advanced-search-note').hidden=!state.saveLoaded||state.advancedReady;$('advanced-search-note').textContent=state.saveLoaded&&!state.advancedReady?'Restart CMUniScout and reopen this save to populate the new region, EU and contract filters.':'';
 renderSearchPitch();renderFields();load();
}
async function openSaveGame(file){if(!file)return;$('open-save').disabled=true;$('open-save').textContent='Importing save…';$('source').textContent=`Opening ${file.name}…`;try{const response=await fetch('/api/open-save',{method:'POST',headers:{'X-Filename':encodeURIComponent(file.name)},body:file});const result=await response.json();if(!response.ok)throw new Error(result.error||'Unable to open save');location.reload()}catch(error){alert(`Open Save Game failed: ${error.message}`);$('open-save').disabled=false;$('open-save').textContent='Open Save Game';$('source').textContent=state.saveLoaded===false?'No save loaded — click Open Save Game to begin.':'The previous save remains open.'}finally{$('save-file').value=''}}
$('search').onclick=()=>{state.page=1;load()};
 $('rate_role').onchange=()=>{state.sort='job_rating';state.dir='desc';state.page=1;load()};
 $('attributes').oninput=colourAttributeInput;$('personality').oninput=colourAttributeInput;
$('reset').onclick=()=>{document.querySelectorAll('.filters input').forEach(x=>{x.value='';x.checked=false});document.querySelectorAll('.filters select').forEach(x=>x.selectedIndex=0);state.selectedSpots.clear();renderSearchPitch();state.page=1;load()};
$('clear-positions').onclick=()=>{state.selectedSpots.clear();renderSearchPitch()};$('previous').onclick=()=>{state.page--;load()};$('next').onclick=()=>{state.page++;load()};
$('column-settings').onclick=openColumnChooser;$('close-columns').onclick=()=>$('columns-dialog').close();$('column-search').oninput=renderColumnOptions;
$('select-all-columns').onclick=()=>changeColumns(availableColumns(state.mode));$('clear-columns').onclick=()=>changeColumns(['name']);$('reset-columns').onclick=()=>changeColumns(DEFAULT_COLUMNS[state.mode]);
$('column-options').onchange=event=>{const input=event.target;if(!input.matches('input[data-column]'))return;const current=selectedColumns(state.mode);const next=input.checked?[...current,input.dataset.column]:current.filter(key=>key!==input.dataset.column);if(!changeColumns(next))input.checked=true};
$('close').onclick=()=>$('detail').close();$('close-positions').onclick=()=>$('positions-dialog').close();$('close-team').onclick=()=>$('team-dialog').close();$('open-team').onclick=openTeam;$('open-save').onclick=()=>$('save-file').click();$('save-file').onchange=()=>openSaveGame($('save-file').files[0]);$('staff-mode').onclick=()=>setMode('staff');document.querySelector('header nav .active').id='player-mode';$('player-mode').onclick=()=>setMode('players');init();
