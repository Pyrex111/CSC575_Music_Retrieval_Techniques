import fs from 'node:fs';
import vm from 'node:vm';
const page=fs.readFileSync(process.argv[2],'utf8');
const script=page.match(/<script>([\s\S]*?)<\/script>/)[1];
const fields=[...page.matchAll(/<select data-trial="([^"]+)" data-question="([^"]+)"/g)].map(m=>({dataset:{trial:m[1],question:m[2]},value:''}));
const button={};let blob,filename;
const context={localStorage:{getItem:()=>null,setItem:()=>{}},Blob,URL:{createObjectURL:b=>(blob=b,'blob:test'),revokeObjectURL:()=>{}},setTimeout:()=>0,
 document:{querySelectorAll:()=>fields,getElementById:()=>button,querySelector:s=>{const m=s.match(/data-trial="([^"]+)"\]\[data-question="([^"]+)"/);return fields.find(f=>f.dataset.trial===m[1]&&f.dataset.question===m[2]);},createElement:()=>({set href(x){},set download(x){filename=x;},click:()=>{}})}};
vm.runInNewContext(script,context);button.onclick();let text=await blob.text();
if(!text.startsWith('participant_id,trial_id,style_fit,source_recognizability,musical_coherence\n'))throw Error('CSV header/newlines invalid');
const rows=text.trimEnd().split('\n');if(rows.length!==19)throw Error('Wrong number of trial rows');
if(rows.slice(1).some(row=>row.split(',').slice(2).some(Boolean)))throw Error('Initial ratings must be blank');
fields[0].value='4';fields[1].value='5';fields[2].value='3';button.onclick();text=await blob.text();
if(!text.split('\n')[1].endsWith(',4,5,3'))throw Error('Human-entered ratings not exported');
if(filename!=='P001_responses.csv')throw Error('Wrong participant download name');
console.log('Participant export control passed: 18 blank trials, then exact synthetic input values; no actual responses generated');
