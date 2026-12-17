// No network calls and no credentials. Only controlled labels and messages enter Markdown.
const fs = require('node:fs');
require('../docs/model.js');
const classify = require('../docs/engine.js');
const issue = JSON.parse(fs.readFileSync(process.env.GITHUB_EVENT_PATH, 'utf8')).issue;
const r = classify(issue.title, issue.body || '');
const lines = ['### IssueLens local prediction', ''];
if (r.type === 'review') {
  lines.push('**Needs more detail.** ' + r.reason, '', 'No labels suggested.');
} else {
  lines.push('| Type | Area | Severity |', '|---|---|---|',
    '| ' + r.type + ' | ' + r.area + ' | ' + r.severity + ' |', '',
    r.hold ? 'Please review this issue manually.' : 'Review the suggestions before applying labels.');
}
lines.push('', 'This run used the local demo model. No issue comment or labels were written.');
fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY, lines.join('\n') + '\n');
