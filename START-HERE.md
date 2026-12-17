# IssueLens setup and deployment

[Open the live demo](https://ai-git-hub-issue-classifier.vercel.app) · [View the walkthrough](docs/demo.gif) · [Read the project overview](README.md)

IssueLens runs in your browser. You can classify an issue without signing in, installing Python or entering an API key.

## Try the classifier

1. Enter an English title such as **Login failed**.
2. Add a description if you have more context. Include what you expected and what happened instead.
3. Select **Classify issue**. Review the suggested labels and matching words before copying the result.
4. Select **Clear** before testing another report.

| Example title | Expected result |
| --- | --- |
| Video timestamps are wrong after export | Bug report |
| Add dark mode to the dashboard | Feature request |
| How do I export a CSV file? | Question |
| Alex Smith | Needs more detail |

The model uses synthetic training examples. Its accuracy on real GitHub issues has not been measured. See [Model and evaluation](MODEL.md) for training instructions and test coverage.

## Run locally on Windows

1. Download the repository ZIP and select **Extract All** in File Explorer.
2. Open the extracted folder, then open **docs**.
3. Double-click **index.html**. Keep the other files in the same folder so the browser can load the model, scripts and styles.

## Deploy to Vercel

The website lives in the `docs` folder. The Python files in the repository root support training and optional automation.

1. Confirm that `docs/index.html`, `docs/model.js`, `docs/engine.js`, `docs/app.js`, `docs/app.css` and `docs/mark.svg` are on the production branch.
2. For a new deployment, [import the GitHub repository into Vercel](https://vercel.com/new). For an existing project, open **Settings → Build and Deployment**.
3. Set the following options. Select the root directory first, then check the framework preset.

| Setting | Value |
| --- | --- |
| Production branch | `main` |
| Root Directory | `docs` |
| Framework Preset | Other |
| Build Command | Enable Override and leave the field empty |
| Output Directory | Leave Override off |
| Install Command | Leave Override off |
| Development Command | Leave Override off |
| Environment Variables | None required for the browser demo |

4. Select **Deploy** for a new project. For an existing project, save the changes, open **Deployments** and select **Redeploy** from the deployment menu.
5. When the production deployment shows **Ready**, open the production domain in a private browser window. Test both a valid issue and a name alone.
6. Copy the production URL into the repository’s **About → Website** field and the live demo link in `README.md`. Use the production domain so the link stays consistent across releases.

### Alternative hosting with GitHub Pages

Open **Settings → Pages** in the repository. Choose **Deploy from a branch**, select `main` and `/docs`, then save. Once deployment finishes, select **Visit site** to check the published URL.

## Optional GitHub automation

The browser demo works independently of GitHub Actions. To enable automation, check that these files are present on the default branch.

- `.github/workflows/evals.yml` runs project checks.
- `.github/workflows/triage.yml` handles issue triage.

Enable Issues and Actions in the repository. As the personal repository owner, open a test issue titled **Video timestamps are wrong after export**. In the description, explain that the annotation begins at 00:05 but the exported label begins at 00:03.

Open **Actions → Jev issue triage** and select the latest run. Without a TypeSafe key, the local classifier writes a summary and leaves the issue unchanged.

### Enable Jev

1. Review pricing in the [TypeSafe Console](https://console.typesafe.ai/). Jev sends issue text to the provider and may incur charges. Use nonconfidential examples.
2. Open **Settings → Secrets and variables → Actions**. Add a repository secret named `TYPESAFE_API_KEY`. Never commit credentials or include them in browser assets.
3. Open a new test issue. The default mode can post a suggestion when the input and confidence checks pass.
4. To prepare labels, open **Actions → Jev issue triage → Run workflow**. Run `preview-labels`, review the list, then run `create-labels`.
5. Set the Actions variable `JEV_TRIAGE_MODE` to `apply` to apply eligible existing labels. Use `comment` for suggestions or `dry-run` to avoid issue changes. Dry runs can still incur API charges.

Edit the `areas` object in `config/default.json` to change Jev categories. For browser categories, update the training data and matching rules, regenerate the model and rerun the tests described in [MODEL.md](MODEL.md).

## Optional publisher for a new repository

Skip this section if your repository already exists. The publisher creates a new public GitHub repository from a fresh extraction.

Install [Git for Windows](https://git-scm.com/install/windows), [GitHub CLI](https://cli.github.com/) and [Python 3.10 or newer](https://www.python.org/downloads/windows/). Open PowerShell in the folder containing `publish.py` and run these commands.

```powershell
git --version
gh --version
py --version
py publish.py
```

Sign in through GitHub if prompted. Enter the repository name, then review the account, destination and file list. Type `PUBLISH` only if you want those files to be public. Press Enter without typing anything at the confirmation prompt to cancel.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| Vercel reports PYTHON_ENTRYPOINT_NOT_FOUND | Set the root to `docs`, select **Other**, leave the build command empty, save and redeploy. |
| The site returns 404 | Confirm that `index.html` is directly inside the selected deployment folder. |
| The form loads but does not classify | Verify that the JavaScript files and model are present beside `index.html`. |
| No workflow runs | Check the workflow paths, Actions permissions and issue ownership. |
| The publisher shows the wrong account | Cancel before publishing and run `gh auth switch`. |
| A push fails | Check `git status` and `git remote -v`. Verify the destination before retrying. Avoid force pushes. |
