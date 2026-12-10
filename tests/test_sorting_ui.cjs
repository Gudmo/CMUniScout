// Run with node tests/test_sorting_ui.cjs; no external browser dependencies.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync('cmuniscout/static/app.js','utf8').split("$('search').onclick=")[0];
const elements=new Map(),requests=[];
const saved=new Map();
let headers=[];
function element(id){
 if(!elements.has(id)){
  const e={value:'',checked:false,style:{},textContent:'',dataset:{},setAttribute(k,v){this[k]=v}};
  Object.defineProperty(e,'innerHTML',{set(value){this.html=value;if(id==='result-head')headers=[...value.matchAll(/<th data-sort="([^"]+)">([^<]+)<\/th>/g)].map(m=>({dataset:{sort:m[1]},textContent:m[2],style:{},setAttribute(k,v){this[k]=v}}))},get(){return this.html||''}});
  elements.set(id,e);
 }
 return elements.get(id);
}
const context={URLSearchParams,localStorage:{getItem:key=>saved.get(key)||null,setItem:(key,value)=>saved.set(key,value)},document:{getElementById:element,querySelectorAll:selector=>selector==='#result-head th[data-sort]'?headers:[]},fetch:url=>new Promise(resolve=>requests.push({url,resolve:data=>resolve({json:async()=>data})}))};
vm.createContext(context);vm.runInContext(source,context);
const response=(staff=false,total=0)=>({total,page:1,limit:50,players:[],staff:[],regen_detection_available:true});
async function main(){
 const first=vm.runInContext('load()',context);
 assert(headers.every(h=>typeof h.onclick==='function'));
 // A header click must work before the first request finishes.
 const click=headers.find(h=>h.dataset.sort==='age').onclick();
 assert.match(requests[1].url,/sort=age&dir=desc/);
 requests[1].resolve(response(false,2));await click;
 assert.equal(headers.find(h=>h.dataset.sort==='age')['aria-sort'],'descending');
 requests[0].resolve(response(false,999));await first;
 assert.match(element('count').textContent,/^2 players/);
 const reverse=headers.find(h=>h.dataset.sort==='age').onclick();
 assert.match(requests[2].url,/sort=age&dir=asc/);
 requests[2].resolve(response());await reverse;
 const staff=vm.runInContext("state.mode='staff';load()",context);
 assert.equal(headers.length,8);
 assert(headers.every(h=>typeof h.onclick==='function'));
 requests[3].resolve(response(true));await staff;
 const rating=headers.find(h=>h.dataset.sort==='job_rating').onclick();
 assert.match(requests[4].url,/api\/staff\?.*sort=job_rating&dir=desc/);
 requests[4].resolve(response(true));await rating;
 const name=headers.find(h=>h.dataset.sort==='name').onkeydown({key:'Enter',preventDefault(){}});
 assert.match(requests[5].url,/sort=name&dir=asc/);
 requests[5].resolve(response(true));await name;
 assert.equal(headers.find(h=>h.dataset.sort==='name')['aria-sort'],'ascending');
 assert.equal(vm.runInContext('state.page',context),1);
 vm.runInContext("state.mode='players'",context);
 element('region').value='UK & Ireland';element('based_region').value='Scandinavia';element('eu_national').checked=true;element('exclude_arranged').checked=true;element('transfer_status').value='loan';element('contract_status').value='expired';
 const filter=vm.runInContext('params().toString()',context);
 const query=new URLSearchParams(filter);
 assert.equal(query.get('region'),'UK & Ireland');assert.equal(query.get('eu_national'),'1');assert.equal(query.get('exclude_arranged'),'1');assert.equal(query.get('transfer_status'),'loan');assert.equal(query.get('contract_status'),'expired');
 vm.runInContext("state.mode='staff'",context);
 element('rate_role').value='scout';element('unemployed').checked=true;
 const staffParams=new URLSearchParams(vm.runInContext('params().toString()',context));
 assert.equal(staffParams.get('rate_role'),'scout');assert.equal(staffParams.get('unemployed'),'1');
 assert.equal(new URLSearchParams(vm.runInContext('params().toString()',context)).has('region'),false);
 const before=requests.length;
 await vm.runInContext('state.saveLoaded=false;load()',context);
 assert.equal(requests.length,before);
 assert.match(element('count').textContent,/No save loaded/);
 assert.equal(element('export').hidden,true);
 vm.runInContext("state.columnCatalog={players:[...DEFAULT_COLUMNS.players,'finishing','pos_attacker'],staff:[...DEFAULT_COLUMNS.staff,'judgement']};state.lastResults.players=[{id:7,name:'Example',finishing:20,pos_attacker:15}];state.mode='players'",context);
 assert.equal(vm.runInContext("changeColumns(['name','finishing','pos_attacker'])",context),true);
 assert.match(element('result-head').innerHTML,/Finishing/);
 assert.match(element('players').innerHTML,/20<\/td>/);
 assert.equal(vm.runInContext('selectedColumns("players").length',context),3);
 assert.equal(vm.runInContext('changeColumns([])',context),false);
 vm.runInContext("state.mode='staff';changeColumns(['name','judgement'])",context);
 assert.equal(vm.runInContext('selectedColumns("players").length',context),3);
 assert.equal(vm.runInContext('selectedColumns("staff").length',context),2);
 assert.match(saved.get('cmuniscout.columns.v1'),/judgement/);
 assert.equal(vm.runInContext("formatColumn({scout_role:'am'},'scout_role')",context),'AM');
 const training=vm.runInContext("trainingMarkup({name:'Push Skills',reason:'Improve passing',levels:{Fitness:'Medium',Skills:'Intensive'},workload:74,new_position:'None',new_side:'None',opportunities:[{attribute:'passing',current:12}]})",context);
 assert.match(training,/Suggested training — Push Skills/);
 assert.match(training,/Passing 12\/20/);
 assert.match(training,/Skills<\/span><strong>Intensive/);
 console.log('List UI passed: sorting, stale responses, flexible columns, and separate player/staff choices.');
}
main().catch(error=>{console.error(error);process.exitCode=1});
