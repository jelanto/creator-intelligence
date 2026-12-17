# Creator Intelligence

Sentiment and engagement analysis of YouTube comments. Paste a video link and the app:

1. fetches the video's details, statistics and up to 1,000 public comments live from the **YouTube Data API v3**
2. cleans the comments (keeps emojis, capitals and `!!` because VADER uses them)
3. scores every comment with **TextBlob** and **VADER** and labels it positive / neutral / negative (±0.05)
4. reports the sentiment split, net sentiment score (NSS), hybrid score, and the agreement between the two
   analyzers (**Cohen's kappa**)
5. computes the **like-to-view (LVR)** and **comment-to-view (CVR)** ratios
6. shows charts (Matplotlib / Seaborn) and a word cloud, and saves the result to **Google Sheets**

Sign-in uses a one-time password emailed through the **Gmail API**. Only a hash of each code is stored; codes
expire after 5 minutes, work once, and lock after 5 wrong attempts.

## Project structure

```
creator-intelligence/
├── app.py               Flask app: routes for sign-in, dashboard, analyze, results, history, profile
├── config.py            Settings read from environment variables / .env
├── ci/
│   ├── youtube.py       Video ID extraction, videos.list, commentThreads.list, friendly API errors
│   ├── preprocess.py    Comment cleaning
│   ├── sentiment.py     TextBlob + VADER scoring and labelling
│   ├── metrics.py       Shares, NSS, Cohen's kappa, LVR/CVR, frequent words
│   ├── pipeline.py      Runs the whole analysis for one link
│   ├── charts.py        Donut, comparison bars, word cloud, trend line (base64 PNG)
│   ├── storage.py       Google Sheets storage (USERS, OTP_LOG, ANALYSIS_HISTORY) + local fallback
│   ├── auth.py          OTP generation, hashing and verification
│   └── mailer.py        OTP email via the Gmail API (prints the code in dev mode)
├── templates/           Jinja2 HTML pages
├── static/              CSS, JavaScript, logo
├── tests/               pytest unit and integration tests
├── requirements.txt
├── Procfile / render.yaml   Deployment on Render
└── .env.example
```

## Run it on your computer

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then put your YOUTUBE_API_KEY in .env
python app.py                 # open http://127.0.0.1:5000
```

With the `GMAIL_` values and `GOOGLE_SHEET_ID` left empty, the app runs in **development mode**: the OTP is printed
in the terminal and data is saved to `instance/local_db.json`. Only the YouTube API key is required.

Run the tests (they don't need any API keys):

```bash
python -m pytest -q
```

## Setting up the services

### 1. YouTube Data API key
1. Go to <https://console.cloud.google.com/>, create a project.
2. **APIs & Services → Library →** enable **YouTube Data API v3**.
3. **APIs & Services → Credentials → Create credentials → API key.** Put it in `YOUTUBE_API_KEY`.

The default quota is 10,000 units per day. One analysis of 1,000 comments uses about 11 units.

### 2. Gmail for OTP emails (Gmail API, works locally and on Render)
1. In the same Google Cloud project: **APIs & Services → Library →** enable **Gmail API**.
2. **Google Auth Platform → Branding:** fill in the app name and your email.
3. **Audience:** User type *External*, then click **Publish app** (in *Testing* mode Google
   expires the token after 7 days, which breaks sign-in).
4. **Clients → Create client → Desktop app.** Download the JSON (`client_secret_....json`) into
   this folder. It is in `.gitignore`; never commit it.
5. Run `py setup_gmail.py`. Sign in with the Gmail account that sends the codes. If Google says
   the app is not verified, click **Advanced → Go to …** (it is your own app) and allow sending email.
   The script sends a test email and saves the four `GMAIL_` values in `.env`.
6. Any time later, `py setup_gmail.py --test someone@example.com` checks that sending still works.

### 3. Google Sheets storage
1. In the same Google Cloud project, enable the **Google Sheets API**.
2. **Credentials → Create credentials → Service account**, then **Keys → Add key → JSON**. Save the file as
   `credentials.json` in the project folder (it is already in `.gitignore`).
3. Create an empty Google Sheet and **share it with the service account's email** as *Editor*.
4. Copy the sheet ID from its URL (`https://docs.google.com/spreadsheets/d/<THIS_PART>/edit`) into
   `GOOGLE_SHEET_ID`.

The app creates the `USERS`, `OTP_LOG` and `ANALYSIS_HISTORY` tabs with their headers on first start.

## Deploy on Render
1. Push the project to GitHub (without `.env` or `credentials.json`).
2. On <https://render.com> choose **New → Blueprint** and select the repository; `render.yaml` sets everything up.
3. Fill in the environment variables: `YOUTUBE_API_KEY`, the four `GMAIL_` lines from your `.env`,
   `GOOGLE_SHEET_ID`, and `GOOGLE_CREDENTIALS` (paste the whole service-account JSON as one line).
4. After deploying, the log shows `[MAIL] OTP emails will be sent with the Gmail API as ...`.
   If sending ever fails, the log line starting with `[MAIL ERROR]` says why and how to fix it.

The free instance sleeps when idle, so the first visit after a while takes up to a minute to load.

## Notes and limits
- Lexicon-based tools miss sarcasm and work best on English; Tamil/Tanglish comments often score as neutral.
- Accuracy can't be measured without hand-labelled comments; agreement (κ) between the two tools is shown instead.
- Statistics are a snapshot at the time of analysis.
