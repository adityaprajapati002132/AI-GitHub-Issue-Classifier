const test=require('node:test');
const assert=require('node:assert/strict');
require('../docs/model.js');
const classify=require('../docs/engine.js');
const cases=[
  ['Video timestamps are wrong after export','bug','annotation'],
  ['Add dark mode to the dashboard','feature','interface'],
  ['How do I compare model evaluation scores?','question','evaluation'],
  ['Update README with installation steps','docs','documentation'],
  ['Refactor the CSV import parser','chore','data-quality'],
  ['Training loss becomes NaN after two epochs','bug','model-training'],
  ['Batch inference times out under load','bug','inference']
];
for(const [t,k,a] of cases)test('Case: '+t,()=>{
  const r=classify(t);
  assert.equal(r.type,k);assert.equal(r.area,a);
  assert.ok(Math.abs(r.scores.reduce((s,v)=>s+v.score,0)-1)<0.00001);
});
test('Empty titles are rejected',()=>assert.throws(()=>classify('  ')));
test('Unseen terms require review',()=>assert.equal(classify('qwerty zzzxxy').type,'review'));
test('Untrusted strings do not become labels',()=>{
  const r=classify('Add dark mode to the dashboard','<span>sample</span>');
  assert.ok(r.labels.every(v=>!v.includes('<')));
});
test('Repeated inference is deterministic',()=>assert.deepEqual(classify(cases[0][0]),classify(cases[0][0])));

const noIssue = [
  'Ada Lovelace', 'I am Alex Smith', 'My name is Lee', 'hello world', 'hey there', 'what is my name',
  'How are you?', 'What is the capital of France?', 'What is 2 + 2?', 'I am a software engineer',
  'qwerty zzzxxy', '123456', '!!!', '😀', 'नाम', 'hello how are you', 'please add', 'Add',
  'crash', 'login', 'The app', 'model training', 'dark mode', 'test test', 'I like the app',
  'Login works fine', 'The app never crashes', 'No errors in the app', 'The app does not crash',
  'Add dark mode but login crashes', 'I have a problem with login', 'The login error is resolved'
];
for (const title of noIssue) test('Abstain on ' + title, () => {
  const r = classify(title);
  assert.equal(r.type, 'review');
  assert.equal(r.hold, true);
  assert.equal(r.severity, 'Review');
  assert.equal(r.area, 'other');
  for (const key of ['labels', 'scores', 'terms']) assert.deepEqual(r[key], []);
  assert.ok(r.reason.length);
});
test('A name cannot inherit a classification from a stale sample description', () => {
  const r = classify('Jordan Lee', 'The training job crashes on startup. The loss becomes NaN.');
  assert.equal(r.type, 'review');
  assert.deepEqual(r.labels, []);
});
test('A vague component can use a specific description', () => {
  assert.equal(classify('Login', 'The page does not load after a password reset.').type, 'bug');
});
test('Conflicting title and body require review', () => {
  assert.equal(classify('Add dark mode', 'The login screen crashes.').type, 'review');
});
test('Use severity only with explicit impact evidence', () => {
  const r = classify('Training loss becomes NaN after two epochs',
    'The machine learning model fails during training. After the second epoch, the loss becomes NaN and the training process stops unexpectedly.');
  assert.deepEqual([r.type,r.area,r.severity], ['bug','model-training','High']);
  assert.equal(classify('Training loss becomes NaN after two epochs').severity, 'Unrated');
  assert.equal(classify('App crashes on startup').severity, 'Critical');
  assert.equal(classify('How do I reset my password?').severity, 'Unrated');
});
for (const [text,kind] of [
  ['How to add a login button?', 'question'], ['Add a login button', 'feature'],
  ['The login button is not working', 'bug'], ['Login failed', 'bug'],
  ['I cannot sign in', 'bug'], ['Fix typo in README', 'docs'],
  ['Update dependencies', 'chore'], ['How do I export a CSV file?', 'question'],
  ['Add dark mode', 'feature'], ['The API returns 500', 'bug']
]) test('Intent check: '+text, () => assert.equal(classify(text).type,kind));

const fs = require('node:fs');
const path = require('node:path');
const fixtures = fs.readFileSync(path.join(__dirname,'example-issues.jsonl'),'utf8').trim().split('\n');
for (const line of fixtures) {
  const row = JSON.parse(line);
  test('Synthetic issue '+row.number+': '+row.title, () => {
    assert.equal(classify(row.title,row.body).type, row.expected_type);
  });
}
test('The no-key GitHub summary omits predictions on unclear input', () => {
  const dir = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'issuelens-'));
  try {
    const input=path.join(dir,'event.json'), output=path.join(dir,'result.md');
    fs.writeFileSync(input,JSON.stringify({issue:{title:'Jordan Lee',body:''}}));
    require('node:child_process').execFileSync(process.execPath,[path.join(__dirname,'../tools/issue-summary.cjs')],
      {env:{...process.env,GITHUB_EVENT_PATH:input,GITHUB_STEP_SUMMARY:output}});
    const markdown=fs.readFileSync(output,'utf8');
    assert.match(markdown,/No labels suggested/);
    assert.doesNotMatch(markdown,/%|Jordan Lee|severity|bug/i);
  } finally { fs.rmSync(dir,{recursive:true,force:true}); }
});
