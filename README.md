# DocuBuddy

A Streamlit web app for reading PDF documents and asking questions about them in a side-by-side chat interface.

> **Status:** Early development. The document viewer and chat interface are in place; AI-powered answers are not yet connected, so the assistant currently replies with a placeholder message.

## Features

- **PDF viewer** with page navigation and zoom (50–200%)
- **Chat panel** next to the document, with suggested starter questions
- **Quick actions** to explain or summarise the current page
- **Conversation history** grouped by Today / Yesterday / Earlier, with search and delete
- **Feedback** (thumbs up/down) on assistant replies

## Requirements

- Python 3.10 or later
- Packages listed in [requirements.txt](requirements.txt):
  - `streamlit` 1.66+
  - `pypdfium2` 4.0+

## Getting started

1. **Clone the repository**

   ```bash
   git clone https://github.com/sarahnwe/doc_buddy.git
   cd doc_buddy
   ```

2. **Create and activate a virtual environment**

   ```bash
   python -m venv .venv

   # Windows
   .venv\Scripts\activate

   # macOS / Linux
   source .venv/bin/activate
   ```

3. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

4. **Run the app**

   ```bash
   streamlit run app.py
   ```

   The app opens in your browser at `http://localhost:8501`.

## Usage

1. Click **New Conversation** (or use the empty one shown on launch).
2. Upload a PDF in the document panel.
3. Browse the document with the page and zoom controls.
4. Type a question in the chat box, pick a suggested question, or use **Explain page** / **Summarise page**.

Conversations are stored in the browser session only and are cleared when the page is refreshed.

## Project structure

```
.
├── app.py             # Streamlit app: layout, PDF rendering, chat and history
├── requirements.txt   # Python dependencies
└── README.md
```

## Roadmap

- [ ] Connect a language model to answer questions about the uploaded document
- [ ] Persist conversations between sessions
