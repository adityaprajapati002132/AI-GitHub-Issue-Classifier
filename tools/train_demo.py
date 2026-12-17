"""Train two small synthetic text baselines and export their weights for offline use."""
from pathlib import Path
from itertools import product
import json
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

ROOT=Path(__file__).resolve().parents[1]
# Synthetic text only. Templates cross all subjects to reduce associations between
# an area and an issue type. Handcrafted examples are not a real-world benchmark.
AREAS={
'annotation': [
'video annotation timestamps', 'image annotation labels', 'bounding box coordinates', 'frame tracking',
'the annotator timeline', 'segmentation masks', 'robotics action boundaries', 'the labeling tool',
'exported annotations', 'the first frame and last frame', 'a video segment timestamp and its label',
'polygon points', 'labels in CVAT', 'audio transcript alignment', 'image tags', 'action start time'],
'data-quality': [
'the CSV import', 'duplicate rows in a dataset', 'the data validation schema', 'the missing column values',
'JSON records', 'the import pipeline', 'null entries in the training set', 'the dataset upload',
'data cleaning', 'the CSV parser', 'the file format', 'database records', 'corrupt data',
'blank fields in a spreadsheet', 'a table with duplicates', 'metadata and dataset splits'],
'model-training': [
'model training','training loss', 'epoch checkpoints','optimizer parameters','a GPU training run',
'model fitting','the learning rate schedule', 'a fine tuning job','a neural network trainer',
'training logs','the gradient update','training on multiple GPUs','the loss function',
'NaN gradients','PyTorch training', 'epochs with small batches'],
'inference': [
'the prediction API','batch predictions','the inference server','the response time','the model endpoint',
'latency for a request','model loading','batch inference','the deployed model','serving predictions',
'the API response','inference speed','memory during prediction','the request timeout',
'a slow endpoint','the inference queue'],
'evaluation': [
'the evaluation dashboard','precision and recall','the macro F1 score','the accuracy metric',
'benchmark results','the confusion matrix','model evaluation','the grading rubric','the scoring formula',
'the accuracy report','validation scores','test metrics','the model comparison report',
'LLM response evaluation','the false positive rate','the benchmark run'],
'documentation': [
'the README','the documentation page','the setup guide','the installation tutorial','a docs link',
'the quickstart example','the API reference','a code snippet in the guide','the wiki','an example in the manual',
'the instructions','the troubleshooting guide','the getting started page','documentation examples','the user guide','the installation steps'],
'interface': [
'the dashboard layout','dark mode','the login screen password authentication sign in','the sign in button','a mobile menu','keyboard shortcuts',
'the UI panel','the user interface login password account','the sidebar','the light theme','the browser window','the submit button',
'the form','the account page','the search bar','the app screen']}
TYPES={
'bug':['{} crashes on startup','{} is broken','{} fails every time','{} shows incorrect results',
'{} does not work','{} is wrong after export','error when using {}','{} unexpectedly stops',
'{} is shifted by two seconds','{} returns the wrong value','{} keeps failing','{} stopped working',
'{} freezes and becomes unresponsive','{} times out under load','{} produces an invalid result',
'{} is not working','{} disappears after saving','{} has a regression','{} fails to load',
'{} shows a blank screen','{} is slower than expected','{} triggers a crash','{} cannot be opened',
'{} hangs forever','{} incorrectly counts duplicates','{} is off by one','{} gets stuck','{} is too slow',
'{} is missing after the update','{} gives an error','{} starts too early','{} becomes NaN','{} gives a timeout','{} has incorrect timestamps','{} exceeds the timeout','{} no longer works','bug in {}','unable to use {}'],
'feature':['please add support for {}','allow users to customise {}','could we add {}','support {}',
'it would be useful to enable {}','add an option for {}','I would like to request {}',
'please implement {}','let users configure {}','feature request for {}','introduce {}','provide a way to export {}',
'add {}','we need a new setting for {}','enable {}','can we have {}','please include {}','allow downloading {}',
'please make {} optional','extend {} with a new filter','add a toggle to {}','allow {} to be shared'],
'question':['how do I use {}','where can I find {}','why does {} look like this','can I use {}',
'what does {} mean','is {} available','when should I use {}','need help understanding {}',
'could someone explain {}','how to set up {}','is there a way to change {}','which version supports {}',
'what is the best way to use {}','I have a question about {}','are there any limits on {}',
'how can I configure {}','does {} support this format','is it possible to use {}'],
'docs':['fix a typo in the README about {}','the documentation is missing steps for {}',
'update the installation guide for {}','document how to use {}','the README is outdated for {}',
'clarify the documentation about {}','correct a spelling mistake in the guide to {}',
'the tutorial needs an example of {}','write a quickstart for {}','broken link in the docs for {}',
'improve the instructions about {}','missing docs for {}','add documentation for {}',
'the setup guide skips {}','wrong instructions in the manual for {}','docs need examples of {}','update README with {}','fix documentation for {}'],
'chore':['refactor {}','clean up {}','upgrade dependencies for {}','remove unused code from {}',
'bump the package version for {}','reorganize the tests for {}','replace deprecated code in {}',
'maintenance task for {}','rename the variables in {}','migrate {} to a new library',
'update CI dependencies for {}','simplify the implementation of {}','format code for {}',
'add unit tests for {}','delete old fixtures for {}','update the lockfile for {}','remove obsolete {}',
'upgrade python packages for {}','cleanup of {}','fix lint warnings in {}']}

# Give the model examples from outside the original ML-specific categories.
# A component by itself is intentionally insufficient evidence for any issue type.
AREAS['interface'] += [
    'the app', 'the application', 'login', 'sign in', 'the login button', 'the settings page',
    'the navigation menu', 'the password reset screen', 'dark mode', 'the editor window',
    'the search field', 'the profile page', 'the mobile app', 'the submit form', 'log in', 'user login',
    'the login page', 'a password reset', 'the password', 'a button', 'login authentication', 'the browser',
]
AREAS['inference'] += ['model inference', 'prediction request', 'batch predictions', 'the prediction endpoint']
AREAS['model-training'] += ['training', 'loss during training', 'gradient descent', 'a training epoch']
AREAS['data-quality'] += ['the CSV export', 'data import', 'the uploaded CSV file', 'the dataset']
AREAS['annotation'] += ['video timestamps', 'video labels', 'a bounding box', 'the annotation']
AREAS['evaluation'] += ['F1 scores', 'the benchmark', 'evaluation metrics', 'recall']
OTHER = ['the CI pipeline', 'an extension', 'the server', 'the webhook', 'logging', 'the build',
         'the file upload', 'the package manager', 'the cache', 'the plugin', 'the API', 'the compiler']

TYPES['bug'] += [
    '{} crashes', '{} crashed', '{} crash', '{} failed', '{} failure', '{} not working', '{} breaks',
    '{} fails', '{} error', '{} is crashing', '{} timeout', '{} does not load', '{} won t open',
    '{} returns 500', '{} returns a 404', '{} is blank', '{} is stuck', '{} returns NaN',
    '{} shifts on export', '{} keeps freezing', '{} is not responding', '{} does nothing',
    '{} stopped responding', '{} is not loading', '{} no longer opens', '{} does not save',
    '{} unexpectedly closes', '{} is misaligned', '{} loses data', '{} is throwing an exception',
    '{} returns null', 'cannot open {}', 'cannot log in to {}', 'unable to access {}', 'fix the crash in {}',
    '{} leaks memory', '{} freezes', '{} hangs', '{} hangs on startup', '{} throws an error',
    '{} is slow', '{} is missing', '{} is missing from the page', '{} is slow after the update',
    'I cannot sign in to {}', 'unable to sign in to {}', 'cannot download {}',
    'I cannot log in to {}', 'I cannot open {}', 'I can t sign in to {}', 'I can t log in to {}',
    '{} does not open', '{} is not opening', '{} won t load', '{} isn t working',
    '{} is not available', '{} doesn t work', '{} raises an error', '{} runs out of memory',
    '{} is down', '{} is not saving', '{} is not responding', '{} returns a server error',
    '{} won t start', '{} crashes when I click save', '{} is not showing', 'incorrect {}', '{} was working before',
    'wrong {}', 'broken {}', '{} stops unexpectedly', '{} appears twice', 'regression in {}',
    '{} gets slower', '{} is unresponsive', '{} returns an empty response', '{} gives the wrong output',
    'I get an error in {}', '{} cannot connect', '{} crashes after the update',
]
TYPES['feature'] += [
    'add support for {}', 'support for {}', 'add {} to settings', 'please add {}', 'allow {}',
    'can you add {}', 'can we add {}', 'implement {}', 'add a new {}', 'add {} support',
    'add an option to disable {}', 'let me enable {}', 'make {} configurable',
    'add a button for {}', 'request a new {}', 'add keyboard shortcuts for {}', 'new feature for {}',
    'include an option to change {}', 'allow users to export {}', 'would like {}',
]
TYPES['question'] += [
    'how do I configure {}', 'how can I enable {}', 'where is {}', 'how to enable {}',
    'what is {}', 'can I export {}', 'why is {} slow', 'how can I export {}', 'can I disable {}',
    'where are {} stored', 'does {} support csv', 'which setting controls {}', 'how to reset {}',
    'how to add {}', 'how do I add {}', 'how can I add {}', 'how to implement {}',
    'how to install {}', 'how do I install {}', 'how to use {}', 'how do I fix {}',
    'is there an option to enable {}', 'how do I compare {}', 'how do I change {}',
]
TYPES['docs'] += [
    'typo in {} documentation', 'add a README for {}', 'update the docs for {}',
    '{} docs are outdated', 'document {}', 'the README is missing {}', 'update the guide to {}',
    '{} is missing from the docs', 'add examples for {} to the guide', 'fix a broken README link to {}',
    'incorrect documentation for {}', '{} documentation has a typo', 'write docs for {}',
]
TYPES['chore'] += [
    'refactor {} code', 'upgrade {}', 'bump the version of {}', 'update dependencies in {}',
    'remove unused {}', 'delete unused {}', 'add tests for {}', 'clean up the code for {}',
    'migrate {}', 'upgrade the dependency versions for {}', 'fix linting for {}', 'update {} dependencies',
]
TYPES['review'] = [
    '{}', 'the {}', 'test {}', '{} issue', 'problem with {}', '{} help', 'I like {}',
    'hello {}', 'my name is {}', '{} works fine', 'I use {}', '{} is great', '{} is working',
    'I am testing {}', '{} is not broken', 'no errors in {}', '{} does not crash',
    '{} is working correctly', '{} was fixed', 'checking {}', 'need help with {}',
]
SMALL_TALK = [
    'hello', 'hi there', 'how are you', 'I am', 'this is a test', 'hello world', 'my name is',
    'what is your name', 'can you help me', 'please help', 'good morning', 'where are you',
    'I like it', 'what is the time', 'what is my name', 'are you there', 'tell me a story',
    'nothing is wrong', 'are you working', 'who are you', 'can we talk', 'test test', 'does it work',
]


def fit(samples, regularization=0.55):
    text, label = zip(*samples)
    vector = TfidfVectorizer(token_pattern=r'[a-z0-9]+', sublinear_tf=True, ngram_range=(1, 2))
    x = vector.fit_transform(text)
    clf = LogisticRegression(C=regularization, max_iter=500, random_state=19, class_weight='balanced').fit(x, label)
    return dict(classes=clf.classes_.tolist(), bias=np.round(clf.intercept_, 7).tolist(),
                features={str(w): [round(float(vector.idf_[i]), 7), *np.round(clf.coef_[:, i], 7).tolist()]
                          for i, w in enumerate(vector.get_feature_names_out())}, samples=len(text))


def build():
    subjects = [s for values in AREAS.values() for s in values]
    # All classes share the same subjects so component names alone don't imply a type.
    topics = list(dict.fromkeys(subjects[::5] + OTHER))
    examples = [(template.format(s), k) for k, templates in TYPES.items()
                for template, s in product(templates, topics)]
    examples += [(text, 'review') for text in SMALL_TALK]
    areas = [(s, k) for k, values in AREAS.items() for s in set(values)]
    model = {'type': fit(sorted(set(examples))), 'area': fit(sorted(areas), regularization=3.0)}
    target = ROOT / 'docs' / 'model.js'
    target.write_text('globalThis.issueWeights=' + json.dumps(model, separators=(',', ':')) + ';\n', encoding='utf8')
    print('Generated', target, 'with', model['type']['samples'], 'type examples and', len(areas), 'area examples.')


if __name__ == '__main__':
    build()
