# IssueLens setup | Windows 11

**[Public demo kholo](https://issuelens-qa-triage.miniaturefruit512.chatgpt.site)**. Example select karo, ya English mein issue likh kar **Classify issue** dabao. Local testing ke liye ZIP extract karke `docs/index.html` par double-click karo. Iske liye Python ya API key ki zarurat nahi hai.

**Quick test**

1. Title mein `Alex Smith` likho aur **Classify issue** dabao. **Needs more detail** aayega.
2. Ab `Login failed` likho. **Bug report** aur matching words dikhenge.
3. `Add dark mode` se **Feature request** aur `How do I enable dark mode?` se **Question** aana chahiye.

Pehle jo percentage dikhta tha woh ek model score tha. Real GitHub issues par accuracy measure nahi hui hai. Ab tumhe matching words aur review tips dikhenge. Example ka title edit karne par original sample description khud clear hoti hai. Apni likhi hui description clear karne ke liye **Clear** dabao.

## 1. New GitHub repository banana aur source upload karna

1. [Git for Windows](https://git-scm.com/download/win), [GitHub CLI](https://cli.github.com/) aur [Python](https://www.python.org/downloads/windows/) install karo. Publisher ke liye Python 3.10+ use karo. Terminal dobara kholo.
2. ZIP extract karo. Usi folder mein jao jahan `publish.py`, `README.md` aur `docs` dikhte hain. File Explorer ke address bar mein `powershell` likho, phir Enter dabao.
3. Pehle ye check karo.

```powershell
git --version
gh --version
py --version
```

4. Nayi PUBLIC repo banana chahte ho toh ye command chalao. Pehle GitHub website par repository banane ki zarurat nahi hai.

```powershell
py publish.py
```

5. Agar login prompt aaye toh official GitHub window mein sign in karo. Browser authorization code sirf GitHub mein enter karna. Chat, README ya issue mein password, token ya API key mat dena.
6. Repository name ke liye Enter dabao. Default naam `AI-GitHub-Issue-Classifier` hai. Agar ye pehle se hai toh koi aur naya naam daalo.
7. Screen par account, repo URL aur file list check karo. Files internet par public ho jayengi. Sahi hai toh `PUBLISH` type karo aur Enter dabao. Cancel karne ke liye Enter dabao.
8. Script local Git commit banayegi, GitHub CLI se nayi public repo create karegi, code push karegi aur remote commit check karegi. Account ka GitHub no-reply address local repo ke liye use hoga. Live demo README aur About mein linked rahega. GitHub ke Actions tab mein checks dekho.

## 2. GitHub Pages ka extra link

Live demo ka existing link use kar sakte ho. Apne username wala link chahiye toh repository mein **Settings → Pages → Build and deployment** kholo. Source mein **Deploy from a branch**, branch mein **main** aur folder mein **/docs** select karke Save karo. Pages deployment complete hone par **Visit site** se correct URL copy karo. URL usually `https://YOUR-USERNAME.github.io/AI-GitHub-Issue-Classifier/` hota hai. Agar repo ka naam badla hai toh URL bhi badlega. About ke gear icon mein Website field aur README ka demo link update kar sakte ho.

## 3. Bina API key GitHub test

Apne personal repo mein Issues aur Actions enabled rakho. **Issues → New issue** mein khud ek example open karo.

- Title — Video timestamps are wrong after export
- Description — The exported annotation starts at 00:03. The actual action starts at 00:05.

**Actions → Jev issue triage → latest run → Summary** mein model prediction dekho. Without a key, workflow sirf summary banata hai. Public demo dekhne ke liye kisi ko issue kholna zaroori nahi hai.

## 4. Original Jev integration optional hai

1. [TypeSafe Console](https://console.typesafe.ai/) par usage aur price check karke key generate karo. Issue text TypeSafe par process hoga, isliye confidential data use mat karna.
2. Repo mein **Settings → Secrets and variables → Actions → Secrets → New repository secret**. Name `TYPESAFE_API_KEY` rakho. Value mein actual key paste karke save karo. GitHub token khud issue karta hai.
3. Apne account se naya test issue kholo. Normal mode mein AI issue par suggestion comment karega. Low confidence ya input guard ke kaaran labels ya comment ruk sakte hain.
4. Automatic labels ke liye pehle **Actions → Jev issue triage → Run workflow → preview-labels** chalao. List review karne ke baad **create-labels** chalao.
5. **Settings → Secrets and variables → Actions → Variables** mein `JEV_TRIAGE_MODE` variable banao aur value `apply` rakho. Ab naya issue kholo. Sirf eligible existing labels apply honge. Wapas suggestions ke liye `comment` rakho. `dry-run` mein API calls hoti hain, changes nahi hote.
6. Categories ke liye `config/default.json` ka `areas` object edit karo. Workflow repo name khud set karta hai. Browser model alag hai. Uski categories badalne ke liye `tools/train_demo.py` edit aur rerun karo, phir `docs/model.js` commit karo.

## 5. Error aaye toh

- **Incorrect account** — PUBLISH se pehle cancel karo. `gh auth switch` ya `gh auth login --web --git-protocol https --scopes workflow` se intended account choose karo.
- **Workflow permission error** — `gh auth refresh -h github.com -s workflow` chalao. Sirf apne account ko authorize karo.
- **Push ruk gaya** — `git status` aur `git remote -v` check karo. Agar origin correct repo par hai aur commit ready hai toh `git push -u origin main` chalao. Agar remote add nahi hua aur GitHub pe nayi empty repo ban gayi hai toh pehle `git remote add origin https://github.com/YOUR-USERNAME/AI-GitHub-Issue-Classifier.git` chalao, apna username aur correct repo name daal kar. Agar remote repo bani hi nahi toh `gh repo create AI-GitHub-Issue-Classifier --public --source=. --remote=origin --push` use kar sakte ho. Force push mat karo.
- **Existing Git repo** — Fresh copy ko kisi doosri non-Git directory mein extract karo. Existing project ke andar publisher run mat karo.
- **No output** — Personal owner ne khud issue open ya reopen kiya hai ya nahi, Actions enabled hai ya nahi, aur default branch mein .github/workflows hai ya nahi, ye check karo.
- **Pages 404** — Confirm karo `main` branch par `docs/index.html` hai, Pages folder `/docs` hai aur deployment complete hua hai.

[GitHub CLI reference](https://cli.github.com/manual/gh_repo_create) · [GitHub Pages guide](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) · [Actions secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)
