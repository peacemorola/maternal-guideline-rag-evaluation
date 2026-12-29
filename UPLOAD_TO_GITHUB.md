# Upload this project through the GitHub website

You do not need the ChatGPT/Codex GitHub connection for this method.

1. Extract `maternal-guideline-rag-evaluation_UPLOAD.zip` on your computer.
2. Open [github.com/new](https://github.com/new) and sign in to your own account.
3. Use the repository name **maternal-guideline-rag-evaluation**.
4. Suggested description: **Exploratory comparison of retrieval and abstention using a fixed WHO antenatal-care guideline. Human evaluation in progress.**
5. Choose **Public** if you want reviewers to open it without an invitation, or **Private** if you want to invite them individually.
6. Leave the options to add a README, license and .gitignore unchecked: these files are already included.
7. Click **Create repository**.
8. On the empty repository page, choose **uploading an existing file**. If that link is not visible, use **Add file → Upload files**.
9. Open the extracted project folder. Select **its contents**, including `README.md`, `src`, `docs`, `data`, `results`, `notebooks`, `.github`, `.gitignore` and the other included files, and drag them into the upload area. Do not upload the ZIP itself or an extra containing folder.
10. Use the commit message **Add reproducible maternal guideline research pilot**, then click **Commit changes**.

## Check the landing page

The repository root should show `README.md`, `src/`, `data/`, `results/` and the other project folders directly. GitHub should display the project overview below the file list. If everything sits inside a second nested `maternal-guideline-rag-evaluation/` folder, the outer folder was uploaded instead of its contents.

The **Actions** tab should run the offline artifact checks once the workflow file is present. A workflow file is prepared in this package, but its GitHub execution cannot be verified until upload. No GPU or model generation runs automatically in GitHub Actions.

Under the repository **About** settings, suggested topics are `rag`, `information-retrieval`, `llm-evaluation`, `maternal-health`, `research-prototype` and `reproducibility`. Add a link to the repository on your CV only after checking the public landing page and its status statements.

The full PDF, extracted full-text corpus, model weights, private application documents and local checkpoints are deliberately absent from the upload package. The README explains how to supply the fixed source locally. Do not add credentials to the repository or paste them into chat.
