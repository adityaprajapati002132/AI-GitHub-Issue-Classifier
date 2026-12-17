# IssueLens model and evaluation

[Back to README](README.md)

## Reproduce the demo model

The portable inference weights are in [docs/model.js](docs/model.js). To regenerate them, use Python 3.12 and run these commands from the repository root.

```sh
python -m pip install scikit-learn==1.8.0
python tools/train_demo.py
node --test tests/demo.test.cjs
```

Two TF-IDF vectorizers use individual words and adjacent word pairs. Logistic regression models train on 12,278 synthetic type examples and 152 area examples. The type classifier includes a review class for incomplete or irrelevant text. The training script exports vocabulary, inverse document frequencies, coefficients and intercepts.

The local classifier requires both a software topic and a recognizable intent. It prioritizes a specific title and can use the first 100 words of the description for missing context. It withholds labels for unclear, conflicting or weak predictions. The top type must match an intent cue, reach a model score of 0.40 and lead the next result by 0.13. These are conservative heuristics chosen for this demo. The area also needs supporting language. Severity is a separate impact rule for bugs.

The UI and no-key workflow omit percentages because the scores are uncalibrated. Matching words explain the rules used to support a suggestion. Specialized terms, other languages and complex reports can be missed or misclassified. Review each suggestion.

### Regression checks

The Node suite includes 32 hand-picked inputs where IssueLens should ask for details, plus the 15 synthetic issues in the Python fixtures. These examples helped guide development. They cannot establish accuracy on real GitHub reports. For a realistic evaluation, reserve independently labeled issues from other repositories, measure the fraction receiving suggestions and report the error rate among those suggestions separately.

## Python CLI and tests

```sh
python -m pip install -e ".[dev]"
python -m pytest -m "not live"
ghtriage classify --help
```

The offline tests use scripted model responses. The supplied export omitted the original VS Code evaluation dataset, so the test suite uses fifteen separate synthetic issues in [tests/example-issues.jsonl](tests/example-issues.jsonl) and the supplied guardrail fixtures. Passing tests verify code behavior, not model accuracy.

For an optional real GitHub data sample, review the target in [config/default.json](config/default.json) and run `ghtriage capture`. It reads public issues from the configured evaluation repository, saving the resulting dataset locally. Respect the data source’s terms. Review the captured data before any API-based evaluation. The historical cost constant and example gate thresholds in the upstream project are illustrative.

## Repository automation

See [START-HERE.md](START-HERE.md) for the steps. The workflow binds the configuration to the current repository at runtime. It checks both issue author and triggering actor against the personal repository owner. Workflow runs use the built-in GitHub token, and the project never embeds a TypeSafe key in static assets.

With a TypeSafe key, issue text is sent to the provider and charges may apply. Use sample issues without confidential data. Set `JEV_TRIAGE_MODE` to `dry-run`, `comment` or `apply`. Create labels before enabling apply mode. Manual live evaluations are opt-in.

