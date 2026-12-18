// ============================================================
// Same-day quotes: Google Form -> Gmail draft (with the quotes as PDFs)
// ------------------------------------------------------------
// >>> This script NEVER sends anything to a client. It only prepares drafts. <<<
// >>> The only emails it sends by itself are warnings to you, when it fails.  <<<
//
// SETUP (once):
// 1) Fill in BUSINESS and TEMPLATE_DOCS below.
// 2) Choose the function createTrigger and press Run. Accept the permissions.
// 3) Submit the form with a made-up client and YOUR OWN email address.
//    A draft should appear in your Gmail within a minute.
//
// IN THE GOOGLE FORM (the question titles must match FIELDS exactly):
//  - "Client name"        short answer
//  - "Client email"       short answer
//  - "Preview link"       short answer, NOT required (empty = quotes only)
//  - "Access code"        short answer, NOT required
//  - "Quotes to include"  checkboxes; one option per key of TEMPLATE_DOCS,
//                         spelled exactly the same, plus an option "None"
//
// IN EACH GOOGLE DOC TEMPLATE:
//  write {{CLIENT_NAME}} and {{DATE}} where the name and the date should go.
// ============================================================

// -- YOUR BUSINESS -------------------------------------------------------------
var BUSINESS = {
  name: "YOUR BUSINESS NAME",
  subjectSuffix: "Your Name | Your Business",
  logoUrl: "",                    // optional: public address of your logo image
  phone: "",                      // optional
  signatureName: "Your Name",
  signatureLine: "What you do"
};

// -- THE SHEET THAT RECEIVES THE FORM ANSWERS ------------------------------------
var RESPONSES_SHEET = "Form Responses 1";

// -- THE QUESTION TITLES OF YOUR FORM ----------------------------------------------
var FIELDS = {
  name: "Client name",
  email: "Client email",
  link: "Preview link",
  code: "Access code",
  quotes: "Quotes to include"
};

// -- ONE GOOGLE DOC PER STANDARD QUOTE ---------------------------------------------
// The key is the option exactly as written in the form. The value is the ID of
// the Google Doc (the long code in its address, between /d/ and /edit).
var TEMPLATE_DOCS = {
  "Service A": "PASTE_THE_GOOGLE_DOC_ID_HERE",
  "Service B": "PASTE_THE_GOOGLE_DOC_ID_HERE"
};

// -- HOW LONG A QUOTE STAYS VALID, IN MONTHS (shown in the email) -------------------
var VALID_MONTHS = 3;


// ── HELPERS ───────────────────────────────────────────────────────────────────
function formatDate(d) {
  var months = ["January", "February", "March", "April", "May", "June",
                "July", "August", "September", "October", "November", "December"];
  return d.getDate() + " " + months[d.getMonth()] + " " + d.getFullYear();
}

// 30 November + 3 months = 28/29 February, not 2 March
function validUntil_(d) {
  var v = new Date(d.getTime());
  var day = v.getDate();
  v.setMonth(v.getMonth() + VALID_MONTHS);
  if (v.getDate() < day) v.setDate(0);
  return v;
}

function greeting_() {
  var h = new Date().getHours();
  return h < 12 ? "Good morning" : (h < 18 ? "Good afternoon" : "Good evening");
}

function escapeHtml_(s) {
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
                  .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

// The replacements made in a copy of the template before it becomes a PDF.
// The print page (Paper.gs) uses this same function, so paper and email match.
function fillTemplate_(doc, clientName) {
  var body = doc.getBody();
  body.replaceText("\\{\\{CLIENT_NAME\\}\\}", clientName);
  body.replaceText("\\{\\{DATE\\}\\}", formatDate(new Date()));
}

// Copies each template, fills it in, turns it into a PDF and bins the copy.
// Returns { pdfs: [blob, ...], done: ["Service A", ...] }.
function buildPdfs_(quotes, clientName, prefix) {
  var pdfs = [];
  var done = [];
  var tempIds = [];
  try {
    quotes.forEach(function(quote) {
      var docId = TEMPLATE_DOCS[quote];
      if (!docId) {
        Logger.log("WARNING: no template for this quote: " + quote);
        return;
      }
      var copy = DriveApp.getFileById(docId).makeCopy(prefix + quote + "_" + clientName);
      tempIds.push(copy.getId());

      var doc = DocumentApp.openById(copy.getId());
      fillTemplate_(doc, clientName);
      doc.saveAndClose();

      var pdf = DriveApp.getFileById(copy.getId()).getAs("application/pdf");
      pdf.setName(quote + ".pdf");
      pdfs.push(pdf);
      done.push(quote);
    });
  } finally {
    tempIds.forEach(function(id) {
      try { DriveApp.getFileById(id).setTrashed(true); } catch (ex) {}
    });
  }
  return { pdfs: pdfs, done: done };
}


// ── THE MAIN FUNCTION: runs every time the form is submitted ──────────────────
function processNewResponse(e) {
  var clientName = "";
  try {
    var sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(RESPONSES_SHEET);
    // The EXACT row the form has just written (e.range). In a manual run there
    // is no event, so it uses the last row.
    var formRow = (e && e.range) ? e.range.getRow() : sheet.getLastRow();
    var headers = sheet.getRange(1, 1, 1, sheet.getLastColumn()).getValues()[0];
    var data = sheet.getRange(formRow, 1, 1, sheet.getLastColumn()).getValues()[0];

    var row = {};
    headers.forEach(function(h, i) { row[h.toString().trim()] = data[i]; });

    clientName = (row[FIELDS.name] || "").toString().replace(/\s+/g, " ").trim();
    var clientEmail = (row[FIELDS.email] || "").toString().trim().toLowerCase();
    var link = (row[FIELDS.link] || "").toString().trim();
    var code = (row[FIELDS.code] || "").toString().trim();
    var quotesRaw = row[FIELDS.quotes] || "";

    if (!clientName || !clientEmail) {
      Logger.log("ERROR: name or email missing in row " + formRow);
      return;
    }

    var quotes = quotesRaw.toString().split(",")
      .map(function(s) { return s.trim(); })
      .filter(function(s) { return s.length > 0 && s.toLowerCase() !== "none"; });

    // ── Build the PDFs ───────────────────────────────────────────────────────
    var built = quotes.length ? buildPdfs_(quotes, clientName, "TEMP_") : { pdfs: [], done: [] };

    // ── What goes in this email? ─────────────────────────────────────────────
    var hasLink = link !== "";
    var hasQuotes = built.done.length > 0;
    var n = built.done.length;

    if (!hasLink && !hasQuotes) {
      Logger.log("WARNING: no preview link and no quotes. No draft created.");
      GmailApp.sendEmail(
        Session.getActiveUser().getEmail(),
        "Nothing prepared: " + clientName,
        "The form for " + clientName + " arrived with no preview link and no quotes, " +
        "so I did not create a draft.\n\nIf that was a mistake, submit the form again."
      );
      return;
    }

    // ── Subject ──────────────────────────────────────────────────────────────
    var firstName = clientName.split(" ")[0];
    var subject = firstName + ", " + (hasQuotes ? "your quote" : "your preview") +
                  " | " + BUSINESS.subjectSuffix;

    // ── Body: REWRITE THIS TEXT IN YOUR OWN WORDS ────────────────────────────
    var html = "";
    if (BUSINESS.logoUrl) {
      html += "<div style='margin-bottom:20px;'><img src='" + escapeHtml_(BUSINESS.logoUrl) +
              "' style='max-width:200px;' alt='" + escapeHtml_(BUSINESS.name) + "'/></div>";
    }
    html += "<p>" + greeting_() + ", " + escapeHtml_(clientName) + ",</p>";

    if (hasLink) {
      html += "<p>As we agreed, here is the preview of your case. " +
              "<a href='" + escapeHtml_(link) + "'>Click here to see it</a>" +
              (code ? " and enter this code:</p><p><strong>" + escapeHtml_(code) + "</strong></p>" : ".</p>");
    } else {
      html += "<p>As we agreed, here is the information about " +
              (n === 1 ? "the option" : "the options") + " we talked about.</p>";
    }

    if (hasQuotes) {
      html += "<p>Attached: " + built.done.map(escapeHtml_).join(", ") + ". " +
              (n === 1 ? "The price is" : "The prices are") + " valid until " +
              formatDate(validUntil_(new Date())) + ".</p>";
    }

    html += "<p>If you would like to go ahead, just <strong>reply to this email</strong> " +
            "and I will answer you personally with the next steps. " +
            "If you have any question before deciding, reply as well.</p>";

    if (BUSINESS.phone) {
      html += "<p><strong>" + escapeHtml_(BUSINESS.name) + ":</strong> " + escapeHtml_(BUSINESS.phone) + "</p>";
    }

    html += "<p>Best regards,</p>" +
            "<p style='font-size:13px;'><strong>" + escapeHtml_(BUSINESS.signatureName) + "</strong><br>" +
            escapeHtml_(BUSINESS.signatureLine) + "</p>";

    // ── Create the draft (a draft, never a sent email) ───────────────────────
    GmailApp.createDraft(clientEmail, subject, "", { htmlBody: html, attachments: built.pdfs });

    Logger.log("Draft created: " + clientName + " | " +
               (hasLink ? "preview" : "QUOTES ONLY") +
               (hasQuotes ? " + " + n + " quote(s)" : ""));

  } catch (err) {
    Logger.log("CRITICAL ERROR: " + err.message);
    try {
      GmailApp.sendEmail(
        Session.getActiveUser().getEmail(),
        "ERROR: same-day quotes" + (clientName ? " (" + clientName + ")" : ""),
        "The draft" + (clientName ? " for " + clientName : "") + " was NOT created.\n\n" +
        "Error: " + err.message + "\n\n" +
        "To try again: in Apps Script choose the function processLastResponse and press Run " +
        "(it only works if this was the last form submitted)."
      );
    } catch (e2) { Logger.log("I could not send the error warning either: " + e2.message); }
  }
}

// Processes the last submitted form again (use it if the automatic run failed)
function processLastResponse() {
  processNewResponse(null);
}

// ── SWITCH ON THE FORM TRIGGER (run it ONCE) ──────────────────────────────────
function createTrigger() {
  ScriptApp.getProjectTriggers().forEach(function(t) {
    if (t.getHandlerFunction() === "processNewResponse") ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger("processNewResponse")
    .forSpreadsheet(SpreadsheetApp.getActiveSpreadsheet())
    .onFormSubmit().create();
  Logger.log("Form trigger is on.");
}
