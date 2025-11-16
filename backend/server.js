// server.js
const express = require("express");
const multer = require("multer");
const cors = require("cors");
const { spawn } = require("child_process");
const path = require("path");
const fs = require("fs");

const app = express();
app.use(cors());
app.use(express.json());

const UPLOAD_DIR = path.join(__dirname, "uploads");
if (!fs.existsSync(UPLOAD_DIR)) fs.mkdirSync(UPLOAD_DIR);

// Multer storage - keep original filename
const storage = multer.diskStorage({
  destination: (req, file, cb) => cb(null, UPLOAD_DIR),
  filename: (req, file, cb) => {
    // sanitize filename if you want
    cb(null, Date.now() + "-" + file.originalname);
  },
});
const upload = multer({ storage });

// POST /api/run-repair
// Expects field name "file" (Streamlit example uses that)
app.post("/api/run-repair", upload.single("file"), (req, res) => {
  if (!req.file) return res.status(400).json({ error: "No file uploaded (field must be 'file')" });

  const uploadedPath = req.file.path;
  console.log("Uploaded:", uploadedPath);

  // Call the python wrapper with uploaded path
  // Use `python` or `python3` depending on your environment
  const py = spawn("python", ["../ai/run_pipeline_wrapper.py", uploadedPath], { cwd: __dirname });

  let stdout = "";
  let stderr = "";

  py.stdout.on("data", (data) => {
    stdout += data.toString();
  });

  py.stderr.on("data", (data) => {
    stderr += data.toString();
  });

  py.on("close", (code) => {
    if (code !== 0) {
      console.error("Python wrapper failed:", code, stderr);
      return res.status(500).json({ error: stderr || "python wrapper failed" });
    }

    // wrapper prints a JSON object as the last line; try parse
    try {
      // in case there are logs, find the last JSON-looking substring
      const trimmed = stdout.trim();
      // if stdout is exactly json
      let parsed;
      try {
        parsed = JSON.parse(trimmed);
      } catch (e) {
        // try to find last line that is JSON
        const lines = trimmed.split("\n").map(l => l.trim()).filter(Boolean);
        const last = lines.slice(-1)[0];
        parsed = JSON.parse(last);
      }

      // If patched code file produced, offer download link or include patched_code
      const response = { pipeline: parsed };
      if (parsed.patched_file && fs.existsSync(parsed.patched_file)) {
        // Return a safe relative URL for downloading later
        response.download = `/download/${path.basename(parsed.patched_file)}`;
      } else if (parsed.patched_code) {
        response.patched_code = parsed.patched_code;
      }
      console.log(response);
      return res.json(response);
    } catch (err) {
      console.error("Failed to parse python output:", err, stdout, stderr);
      return res.status(500).json({ error: "Failed to parse python output", stdout, stderr });
    }
  });
});

// download endpoint to get patched file (optional)
app.get("/download/:fname", (req, res) => {
  const fname = path.basename(req.params.fname);
  const fpath = path.join(UPLOAD_DIR, fname);
  if (!fs.existsSync(fpath)) return res.status(404).send("Not found");
  res.download(fpath);
});

const PORT = process.env.PORT || 5000;
app.listen(PORT, () => console.log(`Server running on http://localhost:${PORT}`));
