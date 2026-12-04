const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync('dual_scout/static/app.js','utf8').split("$('search').onclick=")[0];
const context={};vm.createContext(context);vm.runInContext(source,context);
const colour=(name,value)=>context.attributeColour(name,value);
assert.equal(colour('finishing',20),'rgb(34,255,102)');
assert.equal(colour('finishing',1),'rgb(139,0,0)');
for(const name of ['dirtiness','injury_proneness','interference']){
 for(let value=1;value<=20;value++)assert.equal(colour(name,value),colour('finishing',21-value));
 assert.match(context.attributeValue(name,1),/lower is better/);
 assert.match(vm.runInContext(`field('${name}',{'${name}':20})`,context),/rgb\(139,0,0\)/);
}
for(const value of [null,undefined,'',0,21,'unknown'])assert.equal(colour('coaching',value),'#9eabc2');
assert.equal(new Set(Array.from({length:20},(_,i)=>colour('physiotherapy',i+1))).size,20);
assert.match(context.attributeValue('physiotherapy',20),/rgb\(34,255,102\)/);
const target={id:'attr_injury_proneness_max',value:'1',style:{}};
context.colourAttributeInput({target});assert.equal(target.style.color,'rgb(34,255,102)');
assert.equal(target.title,'Lower is better');
console.log('Attribute colours passed: full gradient, reversed attributes, missing values, staff values and search inputs.');
