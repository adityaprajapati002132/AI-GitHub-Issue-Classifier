# IssueLens | GitHub Issue Classifier

> IssueLens helps maintainers sort incoming GitHub issues and spot reports that need more detail before assigning labels.

![IssueLens walkthrough showing the form, a video timestamp bug and a request for more detail](docs/demo.gif)

**[Try the live demo](https://issuelens-qa-triage.miniaturefruit512.chatgpt.site)** · [Windows setup guide](START-HERE.md) · [Model and tests](MODEL.md)

## Features

- **Classify an issue** as a bug, feature request, question, documentation change or maintenance task.
- **Check the evidence** behind each suggestion. See the matching words and what to verify before applying a label.
- **Catch incomplete reports.** A name alone triggers a request for more detail and leaves the issue unlabeled.
- **Review potential impact.** A bug that blocks work or risks data loss gets a severity hint. When the impact is unclear, the app says so.
- **Copy a result** without connecting a repository. The demo processes text in the browser.

## Tech Stack

| Component | Tools |
| --- | --- |
| Model training | Python, scikit-learn, NumPy |
| Text classification | TF-IDF over words and word pairs, logistic regression |
| Browser inference | JavaScript with exported model weights |
| Interface | HTML, CSS, JavaScript |
| Tests and automation | Node.js test runner, pytest, GitHub Actions |
| Optional GitHub integration | Python CLI, Jev via TypeSafe, GitHub API |

## Getting Started

### Prerequisites

A modern browser is enough for the demo. The optional Python CLI requires Python 3.10 or newer. Use Node.js 20 or newer for the JavaScript tests.

### Installation

1. Select **Code → Download ZIP** on GitHub and extract the archive.
2. Open the extracted folder containing this README.
3. Double-click [docs/index.html](docs/index.html) to run the classifier offline.

If you prefer a local server, run this command from the project folder and open [localhost](http://127.0.0.1:8000/).

```bash
python -m http.server 8000 --directory docs --bind 127.0.0.1
```

## Environment Variables

The browser demo and default GitHub Actions summary require no API keys. For the optional Jev CLI, copy [.env.example](.env.example) to a local `.env` file. Keep credentials out of the repository.

| Variable | When to use it |
| --- | --- |
| `TYPESAFE_API_KEY` | Enable Jev classification. Issue text goes to the provider and charges may apply. |
| `GITHUB_TOKEN` | Authorize local GitHub writes. Actions supplies its own token. |

For repository automation, follow the [GitHub setup guide](START-HERE.md). Keep secrets in GitHub Actions secrets.

## Usage

1. Enter a short English title, such as **Training loss becomes NaN after two epochs**.
2. Add what happened and what you expected. Select **Classify issue**.
3. Review the suggested type, area and matching words. Select **Copy result** to share your findings.

| Try this title | Expected response |
| --- | --- |
| Training loss becomes NaN after two epochs | Bug report · Model training |
| Add dark mode to the dashboard | Feature request · Interface |
| How do I compare model evaluation scores? | Question · Evaluation |
| Alex Smith | Needs more detail |

The local models learn from synthetic examples. Accuracy on real GitHub issues has not been established. [Read how the model is trained and tested](MODEL.md).

## Screenshots

| Issue form | Classification result |
| --- | --- |
| [![Empty issue form](docs/home.png)](docs/home.png) | [![Video timestamp bug with matching words and review tips](docs/result.png)](docs/result.png) |

## Folder Structure

| Path | Contents |
| --- | --- |
| [docs/](docs/) | Interactive demo, model weights, GIF and screenshots |
| [tools/](tools/) | Training and offline GitHub summary scripts |
| [src/ghtriage/](src/ghtriage/) | Python CLI, Jev integration and evaluation code |
| [config/](config/) | Label definitions and repository settings |
| [evals/](evals/) | Evaluation thresholds and safety fixtures |
| [tests/](tests/) | Offline regression tests and sample issues |
| [.github/workflows/](.github/workflows/) | Automated checks and issue triage |
| [.env.example](.env.example) | Environment variable template |

## Contributing

For a misclassification, open an issue with a sanitized title, the expected label and the observed result. Include a regression test in your pull request. For larger changes, discuss the proposal in an issue first.

```bash
node --test tests/demo.test.cjs
python -m pip install -e ".[dev]"
python -m pytest -m "not live"
```

## License

Released under the [MIT License](LICENSE). The original copyright notice is preserved.

## Author

**Aditya Kumar** · IssueLens adaptation

This project builds on [GitHub Issue Classification Using Jev](https://github.com/KalyanM45/GitHub-Issue-Classification-Using-Jev) by Hema Murapaka. The adaptation adds browser inference, a reproducible training script, a no-key GitHub summary and regression tests for unclear input.
