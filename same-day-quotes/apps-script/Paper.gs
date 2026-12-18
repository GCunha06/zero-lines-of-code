// ── THE QUOTE ON PAPER (web app) ──────────────────────────────────────────────
// A page to print the quote while the client is still with you:
// name + quotes -> one PDF, made from the same templates (TEMPLATE_DOCS) and the
// same replacements (fillTemplate_) as the PDF that goes in the email.
// Open it with the address of the deployment + ?k=PAPER_KEY
// Every print is logged in the sheet tab "Printed".

// Change this to a long random string of your own. Anyone who has the link
// AND is allowed by the deployment can print, so deploy it for "Only myself".
var PAPER_KEY = "CHANGE-ME-to-a-long-random-string";
var PAPER_SHEET = "Printed";
// The quotes you give most often: these get the big buttons.
var PAPER_MAIN = ["Service A", "Service B"];

function doGet(e) {
  var p = (e && e.parameter) || {};
  if (PAPER_KEY.indexOf("CHANGE-ME") === 0) {
    return HtmlService.createHtmlOutput("<p style='font-family:sans-serif'>Set PAPER_KEY in Paper.gs first.</p>");
  }
  if (p.k !== PAPER_KEY) {
    return HtmlService.createHtmlOutput("<p style='font-family:sans-serif'>Invalid link.</p>");
  }
  var all = Object.keys(TEMPLATE_DOCS);
  var data = {
    key: PAPER_KEY,
    business: BUSINESS.name,
    preview: p.preview === "1",
    main: PAPER_MAIN.filter(function(o) { return TEMPLATE_DOCS[o]; }),
    others: all.filter(function(o) { return PAPER_MAIN.indexOf(o) < 0; }),
    today: paperToday_()
  };
  var t = HtmlService.createTemplateFromFile("PaperPage");
  t.data = JSON.stringify(data).replace(/</g, "\\x3c");
  return t.evaluate()
    .setTitle("Quote · " + BUSINESS.name)
    .addMetaTag("viewport", "width=device-width, initial-scale=1");
}

// Called by the page. Returns the PDFs in base64 (one per quote, in the order
// chosen); the page joins them into one and opens the print dialog.
function paperGenerate(key, name, quotes, log) {
  if (key !== PAPER_KEY) throw new Error("Invalid link.");
  name = String(name || "").replace(/\s+/g, " ").trim();
  if (!name) throw new Error("The client's name is missing.");
  if (!quotes || !quotes.length) throw new Error("Choose at least one quote.");
  quotes.forEach(function(q) {
    if (!TEMPLATE_DOCS[q]) throw new Error("No template for this quote: " + q);
  });

  var t0 = Date.now();
  var built = buildPdfs_(quotes, name, "TEMP_PAPER_");
  var pdfs = built.pdfs.map(function(pdf) { return Utilities.base64Encode(pdf.getBytes()); });
  if (log) paperLog_(name, quotes);
  return { pdfs: pdfs, ms: Date.now() - t0, today: paperToday_() };
}

function paperSheet_() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sh = ss.getSheetByName(PAPER_SHEET);
  if (!sh) {
    sh = ss.insertSheet(PAPER_SHEET, ss.getNumSheets());
    sh.appendRow(["Date", "Client", "Quotes"]);
    sh.setFrozenRows(1);
  }
  return sh;
}

function paperLog_(name, quotes) {
  paperSheet_().appendRow([new Date(), name, quotes.join(" + ")]);
}

// Today's prints, newest first, so the page can offer "Print again".
function paperToday_() {
  var sh = paperSheet_();
  var n = sh.getLastRow();
  if (n < 2) return [];
  var from = Math.max(2, n - 40);
  var tz = Session.getScriptTimeZone();
  var today = Utilities.formatDate(new Date(), tz, "yyyy-MM-dd");
  return sh.getRange(from, 1, n - from + 1, 3).getValues()
    .filter(function(r) {
      return r[0] instanceof Date && Utilities.formatDate(r[0], tz, "yyyy-MM-dd") === today;
    })
    .map(function(r) {
      return {
        time: Utilities.formatDate(r[0], tz, "HH:mm"),
        name: String(r[1]),
        quotes: String(r[2]).split(" + ")
      };
    })
    .reverse();
}
