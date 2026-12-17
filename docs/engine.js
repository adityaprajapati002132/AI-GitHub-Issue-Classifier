// The browser and the optional local GitHub Action share this offline classifier.
(function () {
'use strict';

const words = text => text.toLowerCase().replace(/[’']/g, "'").match(/[a-z0-9]+/g) || [];
const tokens = text => {
  const list = words(text);
  return list.concat(list.slice(1).map((item, i) => list[i] + ' ' + item));
};

// Match train_demo.py's sublinear TF, adjacent bigrams and L2 normalization.
// Keep title and body separate so a phrase cannot bridge the two fields.
function predict(model, features) {
  const counts = new Map();
  for (const token of features) {
    if (Object.hasOwn(model.features, token)) counts.set(token, (counts.get(token) || 0) + 1);
  }
  const vals = [...counts].map(([w, n]) => [w, (1 + Math.log(n)) * model.features[w][0]]);
  const norm = Math.sqrt(vals.reduce((a, [, v]) => a + v * v, 0)) || 1;
  const logits = model.bias.map((base, i) =>
    base + vals.reduce((s, [w, v]) => s + (v / norm) * model.features[w][i + 1], 0));
  const max = Math.max(...logits);
  const raw = logits.map(v => Math.exp(v - max));
  const total = raw.reduce((a, b) => a + b, 0);
  return model.classes.map((label, i) => ({label, score: raw[i] / total}))
    .sort((a, b) => b.score - a.score);
}

// Require independent software context. A name, an action word or a question
// mark alone should never select a class, even with a very large model score.
const domains = {
  'model-training': /\b(training|trainer|train|epochs?|loss|gradients?|optimizer|learning rate|checkpoint[s]?|fine tuning|backpropagation|pytorch|tensorflow|gpu|cuda|hyperparameters?)\b/,
  'inference': /\b(inference|inferencing|predict(?:ion)?s?|prediction api|latency|model serving|model endpoint|batching|model loading)\b/,
  'annotation': /\b(annotations?|annotator|labeling|labelling|timestamps?|bounding box(?:es)?|cvat|transcripts?|segmentation|keyframes?|video labels?|robotics|polygon|subtitles?)\b/,
  'evaluation': /\b(evaluation|precision|recall|accuracy|f1|benchmarks?|metrics?|rubric|confusion matrix|validation scores?|model scores?|scoring)\b/,
  'data-quality': /\b(csv|json|parquet|datasets?|spreadsheets?|database|columns?|schema|records?|duplicate rows?|data import|data quality|data validation|data export|sql)\b/,
  'documentation': /\b(readme|docs?|documentation|tutorials?|wiki|quickstart|manual|instructions|api reference|guides?)\b/,
  'interface': /\b(log ?in|sign ?in|log ?out|sign ?up|passwords?|ui|buttons?|dashboards?|menus?|sidebar|dark mode|light mode|themes?|toolbars?|screens?|dialogs?|forms?|keyboard shortcuts?|layout|browser|windows?|editor|interface|settings|navigation|profile page|search bar|web page|tabs?)\b/
};
const software = /\b(apps?|application|website|page|mobile app|api|endpoints?|servers?|clients?|webhooks?|repositories|repo|repository|github|git|push|pull request|commits?|pipeline|builds?|deploy(?:ment)?|cache|compiler|plugins?|extensions?|packages?|dependency|dependencies|lockfile|npm|pip|python|javascript|typescript|react|node|linux|windows|macos|android|ios|chrome|firefox|safari|docker|vscode|cli|terminal|command|config(?:uration)?|logging|logs?|authentication|oauth|tokens?|session|accounts?|users?|notifications?|permissions?|downloads?|uploads?|export(?:s|ing)?|import(?:s|ing)?|search|files?|folders?|parser|websocket|memory|code|function|variables?|modules?|lint|unit tests?|test suite|test fixtures?|ci|labels?|models?|llm|images?|videos?|audio|sync|metadata|status code|url|http|https|pdf|xlsx|ssl|payment|checkout|cart|2fa|otp)\b/;
const cues = {
  bug: /\b(crash(?:es|ed|ing)?|fail(?:s|ed|ure|ing)?|breaks?|broken|freez(?:es?|ing)|froze|unresponsive|is down|not responding|(?:isn t|not) (?:working|loading|showing|saving|opening|found|updating|available)|(?:doesn t|does not|won t|will not|cannot|can t|unable to|no longer) (?:work|load|open|save|submit|start|connect|log ?in|sign ?in|access|run|send|show|display|close|download|upload|export|import|install|update|respond|build|use|reset|click|sync)\w*|wrong|incorrect(?:ly)?|errors?|exception|timeouts?|times? out|timed out|nan|invalid|regression|stuck|hangs?|stops? unexpectedly|unexpectedly (?:stops?|closes?)|stopped (?:working|responding)|misaligned|shift(?:s|ed)?|too early|blank screen|is blank|too slow|is slow|slower|data loss|loses data|corrupts?|leaks?|out of memory|returns? (?:a )?(?:[45]\d\d|null|empty)|does nothing|disappears?|bug|off by one|missing|duplicates?|appears twice|unavailable for all|security breach)\b/,
  feature: /\b(add|allow|introduce|implement|enable|include|extend|support|feature request|request a new|new feature|let (?:users|me)|would like|would be useful|make .{1,40} (?:optional|configurable)|provide a way|can we have|new setting)\b/,
  question: /\b(how (?:do|does|can|to|would|should|is|many)|what (?:is|does|are|s)|when (?:can|do|should)|where (?:do|can|is|are)|which (?:version|setting|file|option)|why (?:does|is|are|can)|can i|could i|does .{1,36} support|is there|is it possible|is .{1,34} available|any limits|explain|question about|help understanding)\b/,
  docs: /\b(typos?|outdated|skips?|incorrect|wrong|clarify|broken link|missing|spelling|update|improve|document|write|add|needs?|fix|correct|include|examples? needed)\b/,
  chore: /\b(refactor(?:ing)?|clean ?up|upgrad(?:e|ing)|bump|migrate|simplify|rename|reorganize|lint(?:ing)?|maintenance|unused|obsolete|deprecated|format code|(?:add|update|remove) (?:unit )?tests?|update (?:ci |the )?(?:packages?|dependencies|lockfile)|update .{1,28} dependencies)\b/
};
const negated = /\b(no (?:more )?(?:errors?|crash(?:es)?|bugs?|failures?|data loss)|(?:does not|doesn t|never|no longer|not) (?:fails?|crash(?:es)?|freezes?|broken|failing|crashing|freezing|a bug)|works? (?:fine|perfectly|as expected)|working (?:fine|correctly)|(?:is|was|has been) (?:fixed|resolved))\b/;
const reasons = {
  topic: 'Name the part of the software involved, such as the login screen, API or training job.',
  intent: 'Describe what went wrong, what you want to add, or the question you need answered.',
  unclear: 'The text points to more than one possible issue type. Describe one issue at a time.',
  uncertain: 'The model could not identify a clear issue type. Add the expected and actual behavior.',
  resolved: 'This sounds like working or resolved behavior. Describe the problem that still needs attention.'
};

function review(reason) {
  return {type:'review', area:'other', severity:'Review', hold:true, reason:reasons[reason],
    terms:[], scores:[], labels:[]};
}

function signals(text) {
  const areas = Object.keys(domains).filter(k => domains[k].test(text));
  const intent = Object.keys(cues).filter(k => cues[k].test(text));
  if (!areas.includes('documentation') && !/\bdocument\b/.test(text)) {
    const index = intent.indexOf('docs');
    if (index >= 0) intent.splice(index, 1);
  }
  return {areas, intent, topic:areas.length > 0 || software.test(text)};
}

function classify(title, body = '') {
  const t = title.trim().slice(0, 180);
  if (!t) throw new Error('Enter an issue title first.');
  const b = body.trim().slice(0, 4000);
  const titleText = words(t).join(' '), bodyText = words(b).slice(0, 100).join(' ');
  const head = signals(titleText), details = signals(bodyText);
  if (!head.topic && !head.intent.length) return review('topic');
  if (!head.topic && !details.topic) return review('topic');
  const source = head.intent.length ? titleText : bodyText;
  const active = head.intent.length ? head : details;
  // Suppress claims that are negated in a follow-up description as well.
  if (head.intent.includes('bug') && negated.test(bodyText) &&
      !/\b(no (?:errors?|data loss)|without data loss)\b/.test(bodyText)) return review('unclear');
  if (negated.test(source) && !/\bno data loss\b/.test(source)) return review('resolved');
  if (!active.intent.length) return review('intent');
  if (active.intent.includes('bug') && active.intent.includes('feature') &&
      /\b(and (?:please )?add|also add|(?:and|but|also) (?:[a-z0-9]+ ){0,5}(?:fails|crashes|broken|not working|error|missing))\b/.test(source)) {
    return review('unclear');
  }

  // If an informative title exists, the body should not silently reverse it.
  const tt = tokens(titleText), bt = tokens(bodyText);
  const typeInput = head.intent.length ? tt : bt;
  const ranks = predict(issueWeights.type, typeInput);
  const best = ranks[0];
  if (best.label !== 'question' && /^(how (?:can i|do i|to)|where (?:can|do)|what is)\b/.test(source)) {
    return review('uncertain');
  }
  if (best.label === 'review' || best.score < 0.40 || best.score - ranks[1].score < 0.13 ||
      !active.intent.includes(best.label)) return review('uncertain');
  const type = best.label;
  if (head.intent.length && details.intent.length && !details.intent.includes(type) &&
      ((type === 'bug' && /^(please )?(add|implement|enable|allow)\b/.test(bodyText)) ||
       (type === 'feature' && details.intent.includes('bug') && details.topic))) return review('unclear');

  const topics = head.areas.length ? head.areas : details.areas;
  const areas = predict(issueWeights.area, head.areas.length ? tt : bt);
  let area = 'other';
  if (type === 'docs' && (head.areas.includes('documentation') || details.areas.includes('documentation'))) {
    area = 'documentation';
  } else if (topics.includes(areas[0].label) && areas[0].score >= 0.25 &&
             (topics.length === 1 || areas[0].score - areas[1].score >= 0.05)) {
    area = areas[0].label;
  }
  const raw = titleText + ' ' + bodyText;
  const severe = type === 'bug' && !/\b(no|without|prevent|avoid) data loss\b/.test(raw) &&
    /\b(data loss|lost all|deleted all|leaks? private|corrupts? files|unavailable for all|security breach|blocks? everyone|crash(?:es)? on startup)\b/.test(raw);
  const blocking = /\b(crash(?:es|ed|ing)?|fails? (?:every time|to (?:start|load))|cannot (?:log ?in|sign ?in|open)|stops? unexpectedly|unresponsive|freezes|blocks? (?:all|training)|out of memory|stuck|hangs?|does not work|not working)\b/.test(raw);
  const severity = type !== 'bug' ? 'Unrated' : severe ? 'Critical' : blocking ? 'High' : 'Unrated';
  const terms = [source.match(cues[type])[0]];
  const context = area === 'other' ? software : domains[area];
  const match = raw.match(context);
  if (match && !terms.includes(match[0])) terms.push(match[0]);
  const labels = ['type: ' + type];
  if (area !== 'other') labels.push('area: ' + area);
  if (severe || severity === 'High') labels.push('severity: high');
  return {type, area, severity, terms, labels, hold:area === 'other' || severe,
    reason:'', scores:ranks};
}

globalThis.classifyIssue = classify;
if (typeof module !== 'undefined') module.exports = classify;
})();
