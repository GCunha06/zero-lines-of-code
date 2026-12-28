// ============================================================
// Same-day quotes: Google Form -> Gmail draft (with the quotes as PDFs)
// ------------------------------------------------------------
// >>> This script NEVER sends anything to a client. It only prepares drafts. <<<
// >>> The only emails it sends are to you, when it could not make a draft.   <<<
//
// SETUP (once; the README has every step):
// 1) Fill in BUSINESS and TEMPLATE_DOCS below.
// 2) Choose the function createTrigger and press Run. Accept the permissions.
// 3) Submit the form with a made-up client and YOUR OWN email address.
//    A draft should appear in your Gmail within a minute. If something is
//    missing, you get an email that says what to fix instead.
//
// IN THE GOOGLE FORM (the question titles must match FIELDS exactly):
//  - "Client name"        short answer, required
//  - "Client email"       short answer, required
//  - "Quotes to include"  checkboxes; one option per line of TEMPLATE_DOCS,
//                         spelled exactly the same, plus an option "None"
//  - "Preview link"       short answer, NOT required (empty = quotes only)
//  - "Access code"        short answer, NOT required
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

// -- THE QUESTION TITLES OF YOUR FORM ----------------------------------------------
var FIELDS = {
  name: "Client name",
  email: "Client email",
  link: "Preview link",
  code: "Access code",
  quotes: "Quotes to include"
};

// -- ONE GOOGLE DOC PER STANDARD QUOTE ---------------------------------------------
// One line per quote. On the left, the option exactly as written in the form. On
// the right, the ID of its Google Doc: the long code in the address of the Doc,
// between /d/ and /edit.
var TEMPLATE_DOCS = {
  "Service A": "PASTE_THE_GOOGLE_DOC_ID_HERE",
  "Service B": "PASTE_THE_GOOGLE_DOC_ID_HERE"
};

// -- HOW LONG A QUOTE STAYS VALID, IN MONTHS (shown in the email) -------------------
var VALID_MONTHS = 3;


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


// ── HELPERS ───────────────────────────────────────────────────────────────────
function formatDate_(d) {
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

function escapeHtml_(s) {
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
                  .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

// The replacements made in a copy of the template before it becomes a PDF.
// The print page (Paper.gs) uses this same function, so paper and email match.
function fillTemplate_(doc, clientName) {
  [doc.getHeader(), doc.getBody(), doc.getFooter()].forEach(function(part) {
    if (!part) return;
    part.replaceText("\\{\\{CLIENT_NAME\\}\\}", clientName);
    part.replaceText("\\{\\{DATE\\}\\}", formatDate_(new Date()));
  });
}

// Copies each template, fills it in, turns it into a PDF and bins the copy.
// Returns the PDFs, in the same order as the quotes.
function buildPdfs_(quotes, clientName, prefix) {
  var pdfs = [];
  var tempIds = [];
  try {
    quotes.forEach(function(quote) {
      var template;
      try {
        template = DriveApp.getFileById(TEMPLATE_DOCS[quote]);
      } catch (ex) {
        throw new Error('I could not open the Google Doc of "' + quote + '". Check its ID in TEMPLATE_DOCS.');
      }
      var copy = template.makeCopy(prefix + quote + "_" + clientName);
      tempIds.push(copy.getId());

      var doc = DocumentApp.openById(copy.getId());
      fillTemplate_(doc, clientName);
      doc.saveAndClose();

      var pdf = DriveApp.getFileById(copy.getId()).getAs("application/pdf");
      pdf.setName(quote + ".pdf");
      pdfs.push(pdf);
    });
  } finally {
    tempIds.forEach(function(id) {
      try { DriveApp.getFileById(id).setTrashed(true); } catch (ex) {}
    });
  }
  return pdfs;
}

// Google joins the ticked options with commas, and an option can have a comma in
// its own name ("Logo, one version"). So the names in TEMPLATE_DOCS are looked
// for whole, the longest first, before anything is cut at a comma.
function readQuotes_(answer) {
  var names = Object.keys(TEMPLATE_DOCS).concat("None")
    .sort(function(a, b) { return b.length - a.length; });
  var known = [], unknown = [];
  var rest = String(answer).trim();
  while (rest) {
    var name = names.filter(function(n) { return rest === n || rest.indexOf(n + ",") === 0; })[0];
    var piece = name || rest.split(",")[0];
    rest = rest.slice(piece.length).replace(/^[\s,]+/, "");
    if (piece && piece !== "None") (name ? known : unknown).push(piece);
  }
  return { known: known, unknown: unknown };
}

// The tab with the answers: the one the form has just written to or, in a manual
// run, the one that is linked to a form.
function answersTab_(e) {
  if (e && e.range) return e.range.getSheet();
  var tab = SpreadsheetApp.getActiveSpreadsheet().getSheets()
    .filter(function(s) { return s.getFormUrl(); })[0];
  if (!tab || tab.getLastRow() < 2) throw new Error("There are no form answers in this Sheet yet.");
  return tab;
}


// ── THE MAIN FUNCTION: runs every time the form is submitted ──────────────────
function processNewResponse(e) {
  var clientName = "";
  try {
    var sheet = answersTab_(e);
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
    var ticked = (row[FIELDS.quotes] || "").toString();
    var asked = readQuotes_(ticked);

    // ── Anything missing? Then there is no draft, and you get an email (below) ──
    [FIELDS.name, FIELDS.email, FIELDS.quotes].forEach(function(title) {
      if (!(title in row)) throw new Error('The form has no question called exactly "' + title + '".');
    });
    if (!clientName) throw new Error("The name of the client is empty.");
    if (!clientEmail) throw new Error("The email of the client is empty.");
    if (asked.unknown.length) {
      throw new Error("You ticked: " + ticked + '. But TEMPLATE_DOCS has no quote called "' +
                      asked.unknown.join('", "') + '". The names must be spelled exactly like in the form.');
    }
    if (!asked.known.length && !link) throw new Error("No quote was ticked and there is no preview link.");

    // ── Build the PDFs ───────────────────────────────────────────────────────
    var quotes = asked.known;
    var n = quotes.length;
    var hasQuotes = n > 0;
    var hasLink = link !== "";
    var pdfs = buildPdfs_(quotes, clientName, "TEMP_");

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
    // "Hello" and not "Good morning": the email may only leave hours later.
    html += "<p>Hello " + escapeHtml_(clientName) + ",</p>";

    if (hasLink) {
      html += "<p>As we agreed, here is the preview of your case. " +
              "<a href='" + escapeHtml_(link) + "'>Click here to see it</a>" +
              (code ? " and enter this code:</p><p><strong>" + escapeHtml_(code) + "</strong></p>" : ".</p>");
    } else {
      html += "<p>As we agreed, here is the information about " +
              (n === 1 ? "the option" : "the options") + " we talked about.</p>";
    }

    if (hasQuotes) {
      html += "<p>Attached: " + quotes.map(escapeHtml_).join("; ") + ". " +
              (n === 1 ? "The price is" : "The prices are") + " valid until " +
              formatDate_(validUntil_(new Date())) + ".</p>";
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
    GmailApp.createDraft(clientEmail, subject, "", { htmlBody: html, attachments: pdfs });

    Logger.log("Draft created: " + clientName + " | " +
               (hasLink ? "preview" : "QUOTES ONLY") +
               (hasQuotes ? " + " + n + " quote(s)" : ""));

  } catch (err) {
    // An email to yourself: there is no draft, and this is why.
    var who = clientName || "the last form";
    var text = "There is no draft for " + who + ".\n\n" + err.message + "\n\n" +
               "Fix it and submit the form again. If the form was right and the problem was in the code, " +
               "you can choose processLastResponse in Apps Script and press Run instead: it repeats the last form.";
    Logger.log(text);
    try {
      GmailApp.sendEmail(Session.getEffectiveUser().getEmail(), "No draft: " + who, text);
    } catch (e2) { Logger.log("I could not send you the warning either: " + e2.message); }
  }
}

// Repeats the last form (use it if the automatic run failed)
function processLastResponse() {
  processNewResponse(null);
}
