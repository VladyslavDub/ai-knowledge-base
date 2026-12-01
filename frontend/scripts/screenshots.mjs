// Takes the README screenshots from a running app with the demo data.
//
//   docker compose up -d && docker compose exec web python manage.py seed_demo
//   cd frontend && npx playwright install chromium && npm run screenshots
//
// Env: BASE_URL (default http://localhost:8000), DEMO_EMAIL, DEMO_PASSWORD.
// Asks one real question (one LLM call) and one off-topic question (declined without an LLM call).

import { mkdir } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { chromium } from "playwright";

const BASE_URL = process.env.BASE_URL ?? "http://localhost:8000";
const EMAIL = process.env.DEMO_EMAIL ?? "demo@example.com";
const PASSWORD = process.env.DEMO_PASSWORD ?? "knowledge-hub-demo";
const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../docs/screenshots");

const QUESTION = "How long do I have to return an item, and when will I get my money back?";
const OFF_TOPIC = "Do you sell gift cards?";

async function shot(page, name) {
  await page.waitForTimeout(400); // let entrance animations settle
  await page.screenshot({ path: path.join(OUT, name) });
  console.log(`saved docs/screenshots/${name}`);
}

async function ask(page, question) {
  const answers = page.locator(".msg--assistant:not(:has(.thinking))");
  const before = await answers.count();
  await page.getByLabel("Your question").fill(question);
  await page.getByRole("button", { name: "Send question" }).click();
  await page.waitForFunction(
    (count) =>
      document.querySelectorAll(".msg--assistant:not(:has(.thinking))").length > count ||
      document.querySelector(".chat__error"),
    before,
    { timeout: 90_000 },
  );
  if (await page.locator(".chat__error").count()) {
    throw new Error(`The question failed: ${await page.locator(".chat__error").innerText()}`);
  }
}

await mkdir(OUT, { recursive: true });
const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
const page = await context.newPage();

try {
  await page.goto(`${BASE_URL}/login`);
  await page.getByLabel("Email").waitFor();
  await shot(page, "01-sign-in.png");

  await page.getByLabel("Email").fill(EMAIL);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();
  await page.getByRole("link", { name: /Acme Support/ }).waitFor();
  await shot(page, "02-workspaces.png");

  await page.getByRole("link", { name: /Acme Support/ }).click();
  await page.getByText("ready to answer").waitFor();
  await ask(page, QUESTION);
  if (!(await page.locator("button.cite").count())) {
    throw new Error("The answer has no citations (declined or not found); pick a question the documents cover.");
  }
  await shot(page, "03-answer-with-sources.png");

  await page.locator("button.cite").first().click();
  await page.locator(".source").waitFor();
  await shot(page, "04-source-fragment.png");

  await page.getByRole("button", { name: "Close source" }).click();
  await ask(page, OFF_TOPIC);
  await page.locator(".msg--not-found").last().scrollIntoViewIfNeeded();
  await shot(page, "05-not-found.png");

  const conversationUrl = page.url();
  const mobile = await browser.newContext({
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 3,
    isMobile: true,
    hasTouch: true,
    storageState: await context.storageState(),
  });
  const phone = await mobile.newPage();
  await phone.goto(conversationUrl);
  await phone.locator(".answer-text").first().waitFor();
  await shot(phone, "06-mobile.png");
} finally {
  await browser.close();
}
