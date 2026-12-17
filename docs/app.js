'use strict';
const $=id=>document.getElementById(id);
const icon=key=>'<svg aria-hidden="true"><use href="#'+key+'"/></svg>';
const names={bug:'Bug',feature:'Feature',question:'Question',docs:'Docs',chore:'Chore',review:'Review'};
const titles={bug:'Bug report',feature:'Feature request',question:'Question',docs:'Documentation',chore:'Maintenance',review:'Needs review'};
const pretty=s=>s.charAt(0).toUpperCase()+s.slice(1).replaceAll('-',' ');
const samples=[
 ['bug','Video timestamps are wrong after export','The first annotation starts at 00:05, but the exported video label starts at 00:03. I reproduced the error twice with the same clip.'],
 ['feature','Add dark mode to the dashboard','Please add a toggle so users can switch between light and dark themes from the settings menu.'],
 ['question','How do I compare model evaluation scores?','I have results from two benchmark runs. Is there a way to compare precision and recall in one report?'],
 ['docs','Update README with installation steps','The setup guide skips the Python installation instructions. Please include a quickstart example.'],
 ['chore','Refactor the CSV import parser','Remove unused code and simplify the validation of dataset columns without changing existing behavior.'],
 ['bug','Training loss becomes NaN after two epochs','The first epoch works. Training fails on the next batch, even at a lower learning rate.'],
 ['bug','Batch inference times out under load','The prediction API returns a timeout for every batch of 30 records. Single predictions still work.']
];
let selected=-1, current=null, timer;
function notify(msg){$('toast').textContent=msg;$('toast').style.display='block';clearTimeout(timer);timer=setTimeout(()=>$('toast').style.display='none',2300)}
function updateInputs(){
  $('count').textContent=$('body').value.length+' / 4000';
  [...$('quick').children].forEach((btn,i)=>btn.setAttribute('aria-pressed',String(i===selected)));
  $('title').setCustomValidity('');
}
function reset(){
  current=null;selected=-1;$('copy').disabled=true;updateInputs();
  $('content').innerHTML='<div class="empty">'+icon('scan')+'<h3>Ready to classify</h3><p>Enter a title and select Classify issue to see the new result.</p></div>';
}
const why = {
  bug: 'The report describes unexpected behavior or a failure.',
  feature: 'The request asks for a new option or capability.',
  question: 'The author asks how something works or where to find it.',
  docs: 'The issue asks for a change to written guidance.',
  chore: 'The request concerns code maintenance, tooling or tests.'
};
const verify = {
  bug: 'Reproduce the issue and compare the actual behavior with what you expected.',
  feature: 'Check if the option already exists and describe what users should be able to do.',
  question: 'Check the relevant guide or setting before opening a change request.',
  docs: 'Find the affected section and confirm the correct wording or steps.',
  chore: 'Run the relevant tests to check that the existing behavior still works.'
};
const spell = {nan:'NaN',csv:'CSV',api:'API',readme:'README',ui:'UI',json:'JSON',gpu:'GPU',cli:'CLI',ci:'CI'};
function details(r) {
  const impact = r.severity==='Critical' ? 'Check the reported impact immediately. Confirm how many users and files are affected.' :
    r.severity==='High' ? 'Confirm whether this blocks the task and whether there is a workaround.' : verify[r.type];
  const status = r.area==='other' ? 'The component is unclear. Check the suggested type.' : 'Review these suggestions before applying labels.';
  return {impact, status};
}
function showReview(r) {
  $('content').innerHTML='<div class="summary review"><div class="symbol">'+icon('question')+'</div><div><h3>Needs more detail</h3><p>No labels suggested</p></div></div>'+
    '<p class="explain">'+r.reason+'</p><div class="advice"><h4>Try a more specific title</h4>'+
    '<p>Login button does nothing when I click it</p><p>Add dark mode to the dashboard</p><p>How do I export a CSV file?</p></div>'+
    '<div class="hint hold">'+icon('file')+'Use an English title and describe one issue.</div>';
}
function showSuggestion(r) {
  const {impact,status}=details(r);
  const area = r.area==='other' ? '' : '<span class="tag area">'+icon('tag')+pretty(r.area)+'</span>';
  const severity = r.severity!=='Unrated' ? '<span class="tag high">'+r.severity+' severity</span>' :
    r.type==='bug' ? '<span class="tag neutral">Impact unclear</span>' : '';
  $('content').innerHTML='<div class="summary '+r.type+'"><div class="symbol">'+icon(r.type)+'</div><div><h3>'+titles[r.type]+'</h3><p>Suggested issue type</p></div></div>'+
    '<div class="tags"><span class="tag '+r.type+'">'+icon('tag')+names[r.type]+'</span>'+area+severity+'</div>'+
    '<div class="reason"><h4>Why this suggestion?</h4><p>'+why[r.type]+'</p><div id="evidence" aria-label="Matching words"></div></div>'+
    '<div class="advice"><h4>What to check</h4><p>'+impact+'</p></div>'+
    '<div class="hint '+(r.hold?'hold':'')+'">'+icon(r.hold?'question':'check')+status+'</div>';
  for (const term of r.terms) {
    const chip=document.createElement('span');
    chip.textContent=Object.hasOwn(spell,term)?spell[term]:term;
    $('evidence').append(chip);
  }
}
function run(move){
  if(!$('title').value.trim()){$('title').setCustomValidity('Enter an issue title.');$('title').reportValidity();return}
  current=classifyIssue($('title').value,$('body').value);
  const review=current.type==='review';
  $('copy').disabled=review;
  if (review) showReview(current);
  else showSuggestion(current);
  if(move&&matchMedia('(max-width:900px)').matches)document.querySelector('.output').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth',block:'start'});
}
function loadIssue(i){selected=i;$('title').value=samples[i][1];$('body').value=samples[i][2];updateInputs();run(false)}
samples.slice(0,3).forEach(([kind],i)=>{
  const btn=document.createElement('button');btn.type='button';btn.className='sample '+kind;btn.innerHTML=icon(kind)+names[kind];
  btn.onclick=()=>loadIssue(i);$('quick').append(btn)
});
$('issueForm').onsubmit=e=>{e.preventDefault();run(true)};
$('title').oninput=()=>{
  // Only discard the unedited sample description. Never clear user-written text.
  if (selected>=0 && $('body').value===samples[selected][2]) $('body').value='';
  reset();
};
$('body').oninput=reset;
$('clear').onclick=()=>{$('title').value='';$('body').value='';reset();$('title').focus()};
$('issueForm').onkeydown=e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();run(true)}};
function showDialog(label,html){$('dialogTitle').textContent=label;$('inside').innerHTML=html;$('modal').showModal()}
$('dismiss').onclick=()=>$('modal').close();
$('modal').addEventListener('click',e=>{if(e.target===$('modal')){const b=e.target.getBoundingClientRect();if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)$('modal').close()}});
$('examples').onclick=()=>{
  showDialog('Example issues','');
  samples.forEach(([kind,title],i)=>{const btn=document.createElement('button');btn.className='dialogRow '+kind;btn.innerHTML=icon(kind)+'<span><b>'+names[kind]+'</b>'+title+'</span>';btn.onclick=()=>{$('modal').close();loadIssue(i);$('title').focus()};$('inside').append(btn)});
};
$('about').onclick=$('modelBtn').onclick=()=>showDialog('How it works',
'<p><b>1. Describe the issue.</b> Use an English title and add context if needed. Select an example to see a complete result immediately.</p>'+
'<p><b>2. Check the suggestions.</b> The classifier looks for a software component and a clear request, problem or question. If it cannot identify both, it asks for details. When editing an example title, the original sample description clears automatically.</p>'+
'<p><b>3. Review the evidence.</b> Two TF-IDF and logistic regression models trained on synthetic examples suggest a type and area. The highlighted words show matching cues. The model has no verified accuracy percentage for real issues. Rules flag potential impact when a bug appears to block work or cause serious harm.</p>'+
'<p><b>Local demo.</b> Analysis stays in this tab. Copy the result to share it. Connecting the separate Jev workflow to GitHub requires a TypeSafe key. This demo never writes to a repository.</p>'+
'<p>Based on the <a href="https://github.com/KalyanM45/GitHub-Issue-Classification-Using-Jev" target="_blank" rel="noopener noreferrer">original Jev project</a> by Hema Murapaka.</p>');
$('copy').onclick=async()=>{
  if(!current)return;
  const r=current;
  if (r.type==='review') return;
  const text=[$('title').value, 'Suggested type: '+titles[r.type],
    r.area!=='other'?'Area: '+pretty(r.area):'Area unclear',
    r.severity!=='Unrated'?'Possible severity: '+r.severity:'',
    'Matching words: '+r.terms.join(', '), 'Suggested labels: '+r.labels.join(', '),
    details(r).impact,'IssueLens • Local demo'].filter(Boolean).join('\n');
  try{await navigator.clipboard.writeText(text);notify('Result copied')}catch{
    showDialog('Copy result','<textarea id="manual" aria-label="Result to copy" readonly style="margin-top:16px;height:220px"></textarea>');$('manual').value=text;$('manual').select();
  }
};
reset();
