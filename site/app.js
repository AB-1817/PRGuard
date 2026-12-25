"use strict";

// Everything is inserted with textContent: model output and code are never read as HTML.
function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function diffBlock(diff) {
  const block = element("pre");
  for (const line of diff.split("\n")) {
    const header = line.startsWith("+++") || line.startsWith("---");
    const kind = header ? "" : line.startsWith("+") ? "add" : line.startsWith("-") ? "remove" : "";
    block.append(element("span", line + "\n", kind));
  }
  return block;
}

const MEANING = {
  verified: "A test that failed before now passes, and nothing that passed broke.",
  tests_pass: "The tests pass, but they passed before too, so the fix is not proven.",
  failed: "The fix breaks a test or does not apply.",
  untested: "No test shows that this fix works.",
};

function finding(item) {
  const section = element("section");
  const heading = element("h3", "Reported: " + item.finding.bug_type.replaceAll("_", " ") + " ");
  heading.append(element("span", item.verification_status, "badge " + item.verification_status));
  section.append(heading, element("p", item.finding.explanation));
  if (item.finding.fixed_function) {
    section.append(element("strong", "Suggested function"),
                   element("pre", item.finding.fixed_function));
  }
  let meaning = MEANING[item.verification_status];
  if (item.verification_reason) meaning += " Detail: " + item.verification_reason + ".";
  if (item.repaired) meaning += " This is the second attempt.";
  section.append(element("p", meaning));
  return section;
}

function review(record) {
  const result = record.review;
  const article = element("article");
  article.append(element("h2", record.title), element("h3", "Change"), diffBlock(record.diff),
                 element("h3", "Test in the repository"), element("pre", record.test));

  const facts = element("dl");
  const add = (name, value) => facts.append(element("dt", name), element("dd", value));
  add("Detector", result.model_versions.detector + " score " +
      result.detector_scores.map((s) => s.score.toFixed(2)).join(", "));
  add("Time", result.runtime_seconds + " s, " + result.metrics.llm_calls + " model call(s)");
  article.append(facts);

  if (result.findings.length === 0) article.append(element("p", "No bug reported."));
  for (const item of result.findings) article.append(finding(item));
  for (const error of result.errors) article.append(element("p", "Problem: " + error));
  return article;
}

async function main() {
  const target = document.getElementById("reviews");
  try {
    const response = await fetch("data/reviews.json");
    if (!response.ok) throw new Error(response.status);
    const data = await response.json();
    const models = data.reviews.map((r) => r.review.model_versions);
    const note = document.getElementById("note");
    note.append(" Recorded on " + data.recorded + " on a laptop CPU, on small examples written " +
                "for this project. They are illustrations, not an evaluation.");
    if (models.some((m) => m.detector.startsWith("heuristic"))) {
      note.append(" The detector shown is a placeholder rule, not a trained model.");
    }
    if (models.some((m) => (m.llm || "").startsWith("Qwen/"))) {
      note.append(" The language model is the stock one, not fine-tuned.");
    }
    target.replaceChildren(...data.reviews.map(review));
  } catch (error) {
    target.replaceChildren(element("p", "Could not load the recorded results: " + error.message));
  }
}

main();
