// Local, opt-in tagging endpoint. Uploaded image bytes are never written to disk.
require("dotenv").config();
const express = require("express");
const multer = require("multer");
const cors = require("cors");

const app = express();
const port = Number(process.env.PORT || 3001);
const allowedOrigins = new Set([
  "http://127.0.0.1:5500", "http://localhost:5500",
  "http://127.0.0.1:5501", "http://localhost:5501",
  process.env.CORS_ORIGIN
].filter(Boolean));
const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: 6 * 1024 * 1024, files: 1 },
  fileFilter: (request, file, callback) => {
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.mimetype)) {
      callback(new Error("Please send a JPEG, PNG or WebP image."));
      return;
    }
    callback(null, true);
  }
});

app.use(cors({
  origin(origin, callback) {
    if (!origin || allowedOrigins.has(origin)) callback(null, true);
    else callback(new Error("This website origin is not allowed to use the tagging service."));
  }
}));

// Receive one user-consented compressed photo and ask the configured vision model for tags.
app.post("/api/tag", upload.single("image"), async (request, response) => {
  if (!process.env.AI_API_KEY) {
    response.status(503).json({ error: "AI tagging is not configured. Enter tags manually." });
    return;
  }
  if (!request.file) {
    response.status(400).json({ error: "No image was received." });
    return;
  }
  const endpoint = process.env.AI_API_URL || "https://api.openai.com/v1/chat/completions";
  const model = process.env.AI_MODEL || "gpt-4o-mini";
  const encoded = request.file.buffer.toString("base64");
  const prompt = `Describe this single clothing or accessory photo. Return only valid JSON with these fields:
name, category (one of: top, bottom, dress, ethnic wear, outerwear, shoes, bag, jewellery, scarf/belt/other accessory),
subType, color, secondaryColor, pattern (solid, striped, floral, checked, printed), formality (integer 1-5),
season (summer, monsoon, winter, all), warmth (integer 1-5), fit (unknown, loose, regular, fitted),
coverage (unknown, standard, modest), styles (array from casual, classy, minimal, streetwear, ethnic/traditional, sporty, boho),
waterproof (boolean), metalTone (gold, silver, rose gold, none), notes, confidence (number 0-1).
Do not claim a fabric or waterproof quality that cannot be seen; use unknown and cautious confidence when unsure.`;
  try {
    const aiResponse = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${process.env.AI_API_KEY}` },
      body: JSON.stringify({
        model, temperature: 0.1,
        messages: [{ role: "user", content: [
          { type: "text", text: prompt },
          { type: "image_url", image_url: { url: `data:${request.file.mimetype};base64,${encoded}` } }
        ] }],
        response_format: { type: "json_object" }
      })
    });
    if (!aiResponse.ok) {
      console.error("Vision API request failed with status", aiResponse.status);
      response.status(502).json({ error: "The vision service could not tag this photo." });
      return;
    }
    const payload = await aiResponse.json();
    const text = payload.choices?.[0]?.message?.content;
    if (!text) throw new Error("The vision service returned no tag data.");
    response.json(JSON.parse(text));
  } catch (error) {
    console.error("Tagging request failed:", error.message);
    response.status(502).json({ error: "Tagging failed. Please enter the tags manually." });
  }
});

// Return clear errors for malformed files and unexpected server failures.
app.use((error, request, response, next) => {
  console.error("Tagging server request error:", error.message);
  response.status(error instanceof multer.MulterError ? 400 : 400)
    .json({ error: error.message || "The tagging request could not be handled." });
});

// Bind only to loopback so this development helper is not exposed to the network.
app.listen(port, "127.0.0.1", () => {
  console.log(`ClosetMuse tagging server listening at http://127.0.0.1:${port}`);
});
