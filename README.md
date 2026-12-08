# closet-

# ClosetMuse

ClosetMuse helps you make outfits from the clothes you already own. It is a small, beginner-friendly website built with HTML, CSS and vanilla JavaScript modules. Closet photos, items, favorites and wear history stay in your browser's IndexedDB. No account is needed.

## Run the website

1. Open the `closetmuse` folder in VS Code.
2. Install the **Live Server** VS Code extension if needed.
3. Right-click `index.html` and choose **Open with Live Server**. The app uses browser modules and local JSON files, so do not open it directly as a `file://` URL.
4. Choose **My closet**, then load the sample closet or add a few clothing photos.
5. Open **Outfits**, allow location when prompted, or search for a city. Choose an occasion and generate looks.

Live Server starts on a local port, commonly `5500`. The optional image-tagging server uses localhost port `3001`. Weather uses Open-Meteo and needs an internet connection. If weather or location is unavailable, the closet still works and outfit suggestions use a clearly labelled mild-weather fallback.

## Optional AI photo tags

Manual tagging works without Node.js, an API key or an internet connection. AI tagging is optional and is never enabled unless the user checks the consent box before uploading.

1. Install Node.js 18 or newer.
2. Open a terminal in `closetmuse/server`.
3. Run `npm install`.
4. Copy `.env.example` to `.env` and add a key for your configured OpenAI-compatible vision endpoint. Keep `.env` private; never publish it.
5. Run `npm start`.
6. In My closet, check the consent box before uploading if you want to send compressed photos to the local tagging server. The server sends those bytes to the configured vision API for tags and does not save the image.

If the key is missing or the server cannot be reached, ClosetMuse explains that manual tags are needed. The image stays in the browser in that case.

## How to customise

### Change colours, fonts or spacing

Edit the variables at the top of [`css/variables.css`](css/variables.css). The optional dark-warm theme only overrides those same variables. Components and page layouts are in `css/components.css` and `css/pages.css`.

### Change categories or temperature bands

Edit `CATEGORIES`, `SUB_TYPES`, `COLORS`, and `TEMPERATURE_BANDS` in `js/config.js`. Update the same category options in the closet form if a new category needs a new accessory or outfit behavior.

### Change occasion rules and scoring

Edit `data/rules.json`. The `occasions` object maps an occasion to a formality range and a dress-code note. Add an occasion by adding a new key and display name to `OCCASIONS` in `js/config.js`. Tune the five weighted score values under `scoringWeights`; their relative proportions determine the score. Adjust thresholds and individual scoring bonuses or penalties under `weather`, `colors`, and `scoringModel`.

### Add a new occasion step by step

1. Add its exact display name to the `OCCASIONS` array in `js/config.js`.
2. Add the same lowercase key under `occasions` in `data/rules.json`, with a formality range from 1 to 5 and a short note.
3. Add a formality range to `occasionRanges` in `js/main.js` if you want this occasion in the closet occasion filter.
4. Use Live Server and check that it appears in the outfit selector and produces suggestions.

### Change the AI endpoint

Set `AI_API_URL`, `AI_MODEL`, and `AI_API_KEY` in the server's private `.env`. The optional server expects an OpenAI-compatible chat-completions interface that accepts image input and JSON response formatting.

## Privacy and data

- Compressed closet photos (max 800px wide, JPEG quality 0.8) and closet records are stored in this browser's IndexedDB.
- Small settings, such as preferred colors, city and theme, are stored in localStorage.
- Weather location is obtained through browser permission or a city you enter. Weather requests go to Open-Meteo.
- AI image tagging is optional and needs a clear checkbox consent per upload. The local server only forwards the uploaded image to the configured vision API when enabled.
- Use **Export my closet** to download item tags and embedded image data as JSON. Use **Delete all my data** in Style & settings to clear local items, images, favorites, history and preferences.
- Do not use optional AI tagging with photos you do not have permission to share with your chosen AI provider.

## Manual checks

1. At a 360px, 768px and 1280px browser width, check the responsive layouts and mobile tab bar.
2. Load sample items; verify the closet cards and each category, color, season and occasion filter.
3. Upload multiple images; check resizing progress, edit tags, mark an item as laundry and remove it.
4. Upload with AI consent unchecked and confirm no request is made to the tagging endpoint.
5. Upload with consent checked and no server running; confirm manual tagging remains available.
6. Generate outfits with a selected occasion and city; save, swap and mark a look as worn.
7. Check favorites, re-use a favorite, and confirm the worn look appears in the weekly planner.
8. Save preferences, switch units and theme, export data, then test deletion only after you no longer need the local data.
