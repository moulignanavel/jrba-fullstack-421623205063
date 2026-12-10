process.env.TZ = "Asia/Kolkata"; // the arena is in India - set this before any Date is used
const test = require("node:test");
const assert = require("node:assert");
const q = require("../static/quote.js");

test("slotLabel shows 12 PM for noon", () => {
  assert.strictEqual(q.slotLabel(12), "12 PM");
});

// AI-assisted (Gemini), checked by me
test("buildQuoteUrl sends start_hour parameter matching API contract (T1)", () => {
  assert.strictEqual(
    q.buildQuoteUrl(1, "2026-12-12", 18, 2),
    "/api/quote?court_id=1&date=2026-12-12&start_hour=18&hours=2"
  );
});

test("quoteSummary uses quote.total without returning NaN (T2)", () => {
  assert.strictEqual(
    q.quoteSummary({ subtotal: 3200, gst: 576, total: 3776, lines: [{}, {}] }),
    "2 hours: ₹3,200 + GST ₹576 = ₹3,776"
  );
  assert.strictEqual(
    q.quoteSummary({ subtotal: 375, gst: 68, total: 443, lines: [{}] }),
    "1 hour: ₹375 + GST ₹68 = ₹443"
  );
});

test("todayISO returns India IST date after midnight UTC boundary (T6)", () => {
  // 20:00 UTC on Dec 12 is 01:30 AM IST on Dec 13
  assert.strictEqual(q.todayISO(new Date("2026-12-12T20:00:00Z")), "2026-12-13");
  assert.strictEqual(q.todayISO(new Date("2026-12-12T18:29:59Z")), "2026-12-12");
});

test("formatRupees formats amounts with Indian grouping", () => {
  assert.strictEqual(q.formatRupees(3540), "₹3,540");
  assert.strictEqual(q.formatRupees(125000), "₹1,25,000");
});
