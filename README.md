# X Bookmarks Manager

A comprehensive system to manage, categorize, and research your X (Twitter) bookmarks using AI.

## Features

- **X API Integration**: Fetch all your bookmarks with OAuth 2.0 authentication
- **AI Categorization**: Automatically categorize bookmarks using GPT-4
- **Deep Research**: Research URLs/products in bookmarks for company info, pricing, features
- **Full-Text Search**: Search across all bookmarks and research findings
- **Smart AI Search**: Natural language queries like "I need a marketing tool for email"
- **Clean Dashboard**: Browse by category, filter, and manage bookmarks
- **Manual Notes**: Add your own notes and recategorize as needed

## Quick Start

### 1. Install Dependencies

```bash
cd x-bookmarks-manager
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Get X API Credentials

1. Go to [X Developer Portal](https://developer.twitter.com/en/portal/dashboard)
2. Create a new Project and App (or use existing)
3. Set up OAuth 2.0:
   - Go to your App Settings → User authentication settings
   - Enable OAuth 2.0
   - Set App permissions to "Read"
   - Set Type of App to "Web App, Automated App or Bot"
   - Set Callback URL to: `http://localhost:8000/api/auth/callback`
   - Set Website URL to: `http://localhost:8000`
4. Copy your **Client ID** and **Client Secret**
5. Go to "Keys and Tokens" and generate a **Bearer Token**

### 3. Get OpenAI API Key

1. Go to [OpenAI Platform](https://platform.openai.com/api-keys)
2. Create a new API key
3. Copy the key (you'll only see it once!)

### 4. Set Up Environment

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

```env
X_CLIENT_ID=your_client_id
X_CLIENT_SECRET=your_client_secret
X_BEARER_TOKEN=your_bearer_token

OPENAI_API_KEY=your_openai_api_key
```

### 5. Run the Server

```bash
python run.py
```

Open http://localhost:8000 in your browser.

### 6. Connect Your X Account

1. Click "Connect X Account" in the sidebar
2. Authorize the app on X
3. Copy the tokens from the callback page to your `.env` file:
   ```env
   X_ACCESS_TOKEN=the_access_token
   X_REFRESH_TOKEN=the_refresh_token
   ```
4. Restart the server

### 7. Sync and Categorize

1. Click **"Sync Bookmarks"** to fetch your bookmarks from X
2. Click **"AI Categorize"** to auto-categorize with GPT-4
3. Click **"Research URLs"** to get info on products/tools in your bookmarks

## API Endpoints

### Authentication
- `GET /api/auth/login` - Start OAuth flow
- `GET /api/auth/callback` - OAuth callback
- `GET /api/auth/status` - Check authentication status
- `POST /api/auth/refresh` - Refresh access token

### Bookmarks
- `GET /api/bookmarks` - List bookmarks (with filters)
- `GET /api/bookmarks/{id}` - Get single bookmark
- `PATCH /api/bookmarks/{id}` - Update bookmark
- `GET /api/bookmarks/stats` - Get statistics
- `GET /api/bookmarks/search?q=query` - Full-text search
- `POST /api/bookmarks/smart-search` - AI-powered search
- `POST /api/bookmarks/sync` - Sync from X
- `POST /api/bookmarks/process` - AI categorization
- `POST /api/bookmarks/{id}/research` - Research specific bookmark
- `POST /api/bookmarks/research-all` - Research all with URLs

### Categories
- `GET /api/categories` - List categories with counts

## CLI Usage

```bash
# Sync bookmarks only
python sync.py --sync

# Sync and categorize
python sync.py --sync --process

# Full pipeline (sync, categorize, research)
python sync.py --full

# Process with custom limit
python sync.py --process --limit 50
```

## Automatic Syncing (Cron)

Add to your crontab for hourly syncing:

```bash
0 * * * * cd /path/to/x-bookmarks-manager && /path/to/venv/bin/python sync.py --full >> sync.log 2>&1
```

## Categories

Default categories (customizable in database):

| Category | Description |
|----------|-------------|
| marketing_tools | Marketing software, tools, growth hacks |
| business_insights | Business strategy, case studies |
| technical_resources | Programming tutorials, dev tools |
| industry_news | News, trends, announcements |
| ai_ml | AI tools, machine learning |
| productivity | Productivity tips and tools |
| design | UI/UX, graphic design |
| startup | Startup advice, fundraising |
| other | Miscellaneous |

## Database Schema

The SQLite database (`bookmarks.db`) contains:

- **bookmarks**: Tweet data, category, AI summary, notes
- **categories**: Category definitions with colors
- **tags**: Extracted tags
- **bookmark_tags**: Many-to-many relationship
- **research**: Deep research findings for URLs
- **bookmarks_fts**: Full-text search index

## Project Structure

```
x-bookmarks-manager/
├── app/
│   ├── __init__.py
│   ├── main.py           # FastAPI application
│   ├── database.py       # SQLite setup and queries
│   ├── x_api.py          # X API client
│   ├── ai_processor.py   # OpenAI integration
│   └── routes/
│       ├── auth.py       # OAuth routes
│       ├── bookmarks.py  # Bookmark API
│       └── categories.py # Category API
├── static/
│   ├── css/style.css     # Dashboard styles
│   └── js/app.js         # Frontend logic
├── templates/
│   └── index.html        # Dashboard template
├── .env.example          # Environment template
├── requirements.txt      # Python dependencies
├── run.py               # Server runner
├── sync.py              # CLI sync tool
└── README.md            # This file
```

## Troubleshooting

### "401 Unauthorized" when syncing
- Your access token may be expired. Visit `/api/auth/refresh` or re-authenticate.

### "Rate Limited" error
- X API has rate limits. Wait a few minutes and try again.
- The app includes retry logic with exponential backoff.

### Categories not showing
- Run AI categorization: Click "AI Categorize" or `python sync.py --process`

### No research results
- Make sure bookmarks have external URLs (not just twitter/x.com links)
- Check your OpenAI API key is valid and has credits

## Cost Considerations

- **X API**: Free tier includes bookmark access
- **OpenAI API**: ~$0.01-0.03 per bookmark for categorization, ~$0.05-0.10 per URL for research

## License

MIT License - Feel free to modify and use as needed.
