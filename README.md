# BriefReady

Flask project-request management prototype with Hindi/Marathi/Hinglish-to-English translation.

## Setup (Windows)

1. Extract this ZIP to a new folder.
2. Open the `BriefReady` folder in VS Code.
3. Open the terminal in that folder and run:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

4. Copy `.env.example` to a new file named `.env` in the same folder as `app.py`.
5. Open `.env` and replace `paste_your_real_api_key_here` with your API key from https://platform.openai.com/api-keys. Do not share or upload `.env`.
6. Run `python app.py` and open http://127.0.0.1:5000.

Example `.env` contents:

```env
SECRET_KEY=replace_with_a_long_random_secret
OPENAI_API_KEY=your_real_api_key_here
OPENAI_MODEL=gpt-4o-mini
```

## Where to see the translation

Create a **new project** using Hindi, Marathi, or Hinglish. After clicking **Analyze my request**, the Project Details page shows an **Original request** section and an **English translation** section. Older projects are not automatically translated; create a new project to test this version.

If OpenAI translation fails, the page displays a status message and the terminal prints the error. Check that the API key is valid and that your OpenAI API account has API access/billing enabled. The original description is still saved if translation fails.

## Important

- Keep `.env` private. Never upload it to GitHub or share screenshots containing the API key.
- Do not overwrite your old project folder until you have backed it up.
- This version keeps the existing database model and workflow.
