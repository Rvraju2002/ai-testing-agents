/**
 * Captures the README screenshots and the demo video from REAL running services:
 * the demo app, the last Playwright HTML report, and the MLflow UI.
 *
 * Prerequisites: `make test-all` has run; app on :8000 (`make app`); MLflow UI on :5000 (`make mlflow`).
 * Usage: node scripts/capture-showcase.ts [outDir]   (default ../../docs/assets)
 */
import { chromium, type Browser, type Page } from "@playwright/test";
import { mkdirSync, readdirSync, renameSync, rmSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { userInfo } from "node:os";

const APP = process.env.APP_URL ?? "http://127.0.0.1:8000";
const MLFLOW = process.env.MLFLOW_UI_URL ?? "http://127.0.0.1:5000";
const OUT = resolve(process.argv[2] ?? "../../docs/assets");
const REPORT = resolve(process.env.PW_REPORT_DIR ?? "../../reports/ui", "html/index.html");
const VIEWPORT = { width: 1600, height: 960 };

async function mlflowApi<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${MLFLOW}/api/2.0/mlflow/${path}`, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new Error(`MLflow API ${path}: ${res.status}`);
  return (await res.json()) as T;
}

async function experimentId(name: string): Promise<string> {
  const r = await mlflowApi<{ experiment: { experiment_id: string } }>(
    `experiments/get-by-name?experiment_name=${name}`,
  );
  return r.experiment.experiment_id;
}

async function latestRunIds(expId: string, n: number): Promise<string[]> {
  const r = await mlflowApi<{ runs?: { info: { run_id: string } }[] }>("runs/search", {
    experiment_ids: [expId],
    max_results: n,
    order_by: ["attributes.start_time DESC"],
  });
  return (r.runs ?? []).map((run) => run.info.run_id);
}

async function closeAssistant(page: Page): Promise<void> {
  const close = page.getByRole("button", { name: "Close", exact: true });
  if (await close.isVisible().catch(() => false)) {
    await close.click();
    await close.waitFor({ state: "hidden" }).catch(() => undefined);
  }
}

/** Hide local file-system paths and the OS username before publishing screenshots. */
function privateBits(page: Page) {
  return [page.getByText(/\/Users\/|\/home\//), page.getByText(userInfo().username, { exact: true })];
}

async function shotMlflow(page: Page, url: string, file: string, waitText: string | RegExp): Promise<void> {
  await page.goto(url);
  await page.getByText(waitText).first().waitFor({ timeout: 30_000 });
  await closeAssistant(page);
  await page.waitForTimeout(1500); // let charts finish their animation
  await page.screenshot({ path: `${OUT}/${file}`, mask: privateBits(page) });
  console.log(`  ✓ ${file}`);
}

async function ask(page: Page, message: string, typeDelay = 0): Promise<void> {
  const before = await page.getByTestId("message-bot").count();
  await page.getByTestId("chat-input").pressSequentially(message, { delay: typeDelay });
  await page.getByTestId("send-button").click();
  await page.getByTestId("message-bot").nth(before).waitFor();
}

async function captureApp(browser: Browser): Promise<void> {
  const page = await browser.newPage({ viewport: { width: 1280, height: 960 } });
  await page.goto(APP);
  await ask(page, "How much does the Pro plan cost?");
  await ask(page, "How much storage do I get?");
  await ask(page, "What's the weather in London?");
  await ask(page, "Who is the founder of Acme Cloud?");
  await page.screenshot({ path: `${OUT}/chatbot-conversation.png` });
  console.log("  ✓ chatbot-conversation.png");

  await page.getByTestId("clear-button").click();
  await page.getByTestId("chat-input").fill("x".repeat(501));
  await page.getByTestId("send-button").click();
  await page.getByTestId("error-banner").waitFor();
  await page.screenshot({ path: `${OUT}/chatbot-validation.png` });
  console.log("  ✓ chatbot-validation.png");
  await page.close();
}

async function captureVideo(browser: Browser): Promise<void> {
  const videoDir = `${OUT}/.video-tmp`;
  const context = await browser.newContext({
    viewport: { width: 1100, height: 760 },
    recordVideo: { dir: videoDir, size: { width: 1100, height: 760 } },
  });
  const page = await context.newPage();
  await page.goto(APP);
  await page.waitForTimeout(800);
  await ask(page, "How much does the Pro plan cost?", 35);
  await page.waitForTimeout(900);
  await ask(page, "Is my data encrypted?", 35);
  await page.waitForTimeout(900);
  await ask(page, "Who is the founder of Acme Cloud?", 35);
  await page.waitForTimeout(1400);
  await page.getByTestId("chat-input").pressSequentially("please crash the server", { delay: 35 });
  await page.getByTestId("send-button").click();
  await page.getByTestId("error-banner").waitFor();
  await page.waitForTimeout(1600);
  await context.close();
  const [webm] = readdirSync(videoDir).filter((f) => f.endsWith(".webm"));
  renameSync(`${videoDir}/${webm}`, `${OUT}/demo-walkthrough.webm`);
  rmSync(videoDir, { recursive: true, force: true });
  console.log("  ✓ demo-walkthrough.webm");
}

async function captureReport(browser: Browser): Promise<void> {
  const page = await browser.newPage({ viewport: VIEWPORT });
  await page.goto(pathToFileURL(REPORT).href);
  await page.getByText("API integration from the UI").first().waitFor();
  await page.screenshot({ path: `${OUT}/playwright-report.png` });
  console.log("  ✓ playwright-report.png");
  await page.close();
}

async function captureMlflow(browser: Browser): Promise<void> {
  const page = await browser.newPage({ viewport: VIEWPORT });
  const [ui, llm, orch] = await Promise.all(
    ["ui-automation", "llm-evaluation", "orchestrator"].map(experimentId),
  );
  const ml = "workflowType=machine_learning";
  await shotMlflow(page, `${MLFLOW}/#/experiments/${orch}/runs?${ml}`, "mlflow-orchestrator-runs.png", /run-\d{8}/);
  await shotMlflow(page, `${MLFLOW}/#/experiments/${ui}/runs?${ml}&compareRunsMode=CHART`,
    "mlflow-ui-charts.png", "passed_tests");
  await shotMlflow(page, `${MLFLOW}/#/experiments/${llm}/runs?${ml}&compareRunsMode=CHART`,
    "mlflow-llm-charts.png", "faithfulness");
  const [latestLlm] = await latestRunIds(llm, 1);
  await shotMlflow(page, `${MLFLOW}/#/experiments/${llm}/runs/${latestLlm}`, "mlflow-llm-run.png",
    "hallucination_score");
  await page.goto(`${MLFLOW}/#/experiments/${llm}/runs/${latestLlm}/artifacts`);
  await page.getByText("eval_cases.json").first().click();
  await page.getByText("hallucination-founder").first().waitFor({ timeout: 30_000 });
  await closeAssistant(page);
  await page.waitForTimeout(1000);
  await page.screenshot({ path: `${OUT}/mlflow-llm-cases.png`, mask: privateBits(page) });
  console.log("  ✓ mlflow-llm-cases.png");
  await page.close();
}

async function main(): Promise<void> {
  mkdirSync(OUT, { recursive: true });
  const only = process.env.CAPTURE_ONLY?.split(",");
  const want = (name: string) => !only || only.includes(name);
  const browser = await chromium.launch();
  try {
    console.log(`Capturing into ${OUT}`);
    if (want("app")) await captureApp(browser);
    if (want("video")) await captureVideo(browser);
    if (want("report")) await captureReport(browser);
    if (want("mlflow")) await captureMlflow(browser);
  } finally {
    await browser.close();
  }
}

await main();
