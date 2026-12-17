# IssueLens setup | Windows 11

Browser demo ke liye docs/index.html kholo. Example select karo, ya English mein issue likh kar **Classify issue** dabao. Local testing ke liye ZIP extract karke `docs/index.html` par double-click karo. Iske liye Python ya API key ki zarurat nahi hai.

**Quick test**

1. Title mein `Alex Smith` likho aur **Classify issue** dabao. **Needs more detail** aayega.
2. Ab `Login failed` likho. **Bug report** aur matching words dikhenge.
3. `Add dark mode` se **Feature request** aur `How do I enable dark mode?` se **Question** aana chahiye.

Pehle jo percentage dikhta tha woh ek model score tha. Real GitHub issues par accuracy measure nahi hui hai. Ab tumhe matching words aur review tips dikhenge. Example ka title edit karne par original sample description khud clear hoti hai. Apni likhi hui description clear karne ke liye **Clear** dabao.

## 1. GitHub upload

Existing repo mein README.md, START-HERE.md aur publish.py replace karo. Code tab par docs/index.html verify karo. Existing repo ke liye publish.py run karne ki zarurat nahi hai.

## 2. Deploy on Vercel

1. [Vercel](https://vercel.com/new) par GitHub se login karke AI-GitHub-Issue-Classifier import karo.
2. Root Directory mein docs select karo. Framework Preset Other rakho. Build Command override on karke blank chhodo. Output Directory default rakho.
3. Deploy karo. Production URL ko private window mein test karo.
4. GitHub About ke Website field mein production URL paste karo. README mein Demo walkthrough ke link ki jagah live URL lagao.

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
