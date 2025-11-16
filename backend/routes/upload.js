// backend/routes/upload.js

const express = require('express');
const multer = require('multer');
const path = require('path');
const { spawn } = require('child_process');
const auth = require('../middleware/auth');
const BugReport = require('../models/BugReport');

const router = express.Router();

// Multer storage setup
const storage = multer.diskStorage({
  destination: (req, file, cb) => {
    cb(null, path.join(__dirname, '../../public/uploads'));
  },
  filename: (req, file, cb) => {
    cb(null, Date.now() + path.extname(file.originalname));
  },
});

const upload = multer({ storage });

// Upload endpoint (no compilation, safe JSON response)
router.post('/', auth, upload.single('code'), async (req, res) => {
  if (!req.file) {
    return res.status(400).json({ message: 'No file uploaded' });
  }

  const filePath = req.file.path;

  // Call Python symbolic execution pipeline (optional)
  const pythonPath = path.join(__dirname, '../../venv/bin/python3');
  const pipelinePath = path.join(__dirname, '../../symbolic_execution/pipeline.py');

  const pythonProcess = spawn(pythonPath, [pipelinePath, filePath], {
    cwd: path.join(__dirname, '../..'),
    env: { ...process.env }
  });

  let output = '';

  pythonProcess.stdout.on('data', (data) => {
    output += data.toString();
  });

  pythonProcess.stderr.on('data', (data) => {
    console.error(`Python stderr: ${data}`);
    // optionally include in output for debugging
    output += data.toString();
  });

  pythonProcess.on('close', async (code) => {
    try {
      // Attempt to parse output, but don't fail if invalid JSON
      let result = {};
      try {
        result = JSON.parse(output);
      } catch {
        result = { bugs: [], repairs: [], executionTime: 0 };
      }

      const report = new BugReport({
        userId: req.user.id,
        fileName: req.file.originalname,
        bugs: result.bugs || [],
        repairs: result.repairs || [],
        executionTime: result.executionTime || 0,
        rawOutput: output, // save Python output for debugging
      });

      await report.save();

      // Always return a JSON response
      res.status(200).json({ reportId: report._id });
    } catch (err) {
      // If DB save fails, still return a valid JSON
      res.status(500).json({ message: 'Error saving report', error: err.message });
    }
  });
});

module.exports = router;
