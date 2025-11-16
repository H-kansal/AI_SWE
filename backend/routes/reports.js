const express = require('express');
const auth = require('../middleware/auth');
const BugReport = require('../models/BugReport');

const router = express.Router();

router.get('/reports', auth, async (req, res) => {
  try {
    const reports = await BugReport.find({ userId: req.user.id });
    res.json(reports);
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
});

router.get('/reports/:id', auth, async (req, res) => {
  try {
    const report = await BugReport.findOne({ _id: req.params.id, userId: req.user.id });
    if (!report) return res.status(404).json({ message: 'Report not found' });
    res.json(report);
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
});

module.exports = router;
