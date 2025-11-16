const mongoose = require('mongoose');

const bugReportSchema = new mongoose.Schema({
  userId: { type: mongoose.Schema.Types.ObjectId, ref: 'User', required: true },
  fileName: { type: String, required: true },
  bugs: [{ type: Object }],
  repairs: [{ type: Object }],
  executionTime: { type: Number },
  createdAt: { type: Date, default: Date.now },
});

module.exports = mongoose.model('BugReport', bugReportSchema);
